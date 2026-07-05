import json
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from starlette.responses import JSONResponse

from app.config import settings
from app.models import (
    ChatRequest,
    ChatResponse,
    ChunksResponse,
    DeleteResponse,
    DocumentResponse,
    QueryRequest,
    QueryResponse,
    SessionResponse,
)
import ollama

from app.rag import DocumentProcessor, RAGEngine

rag = RAGEngine()

sessions: dict[str, list[dict]] = {}

app = FastAPI(
    title="RAG Demo — Ollama + ChromaDB",
    description="Local RAG with Ollama LLM + ChromaDB vector search",
    version="2.0.0",
)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "llm": settings.llm_model,
        "embedding": settings.embedding_model,
        "documents": rag.store.count(),
        "sessions": len(sessions),
    }


@app.post("/ingest", response_model=DocumentResponse)
async def ingest_document(file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in DocumentProcessor.SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported: {ext}. Use PDF, DOCX, or TXT.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        if len(content) > settings.max_document_size_mb * 1024 * 1024:
            os.unlink(tmp.name)
            raise HTTPException(400, f"File too large. Max {settings.max_document_size_mb}MB.")
        tmp.write(content)
        tmp_path = tmp.name

    try:
        result = rag.ingest(tmp_path, original_filename=file.filename)
        return DocumentResponse(**result)
    except Exception as e:
        raise HTTPException(500, f"Ingestion failed: {str(e)}")
    finally:
        os.unlink(tmp_path)


@app.post("/query", response_model=QueryResponse)
async def query_documents(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(400, "Question cannot be empty")
    try:
        answer, sources, tokens = rag.query(req.question, req.top_k)
        return QueryResponse(answer=answer, sources=sources, tokens_used=tokens)
    except Exception as e:
        raise HTTPException(500, f"Query failed: {str(e)}")


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(400, "Message cannot be empty")
    try:
        history_dicts = [{"role": h.role, "content": h.content} for h in req.history]
        answer, sources = rag.chat(req.message, history_dicts, req.top_k)
        return ChatResponse(answer=answer, sources=sources)
    except Exception as e:
        raise HTTPException(500, f"Chat failed: {str(e)}")


@app.get("/documents")
async def list_documents():
    docs = rag.list_documents()
    count = rag.store.count()
    return {"count": count, "documents": docs}


@app.get("/documents/{doc_id}/chunks")
async def get_document_chunks(doc_id: str):
    result = rag.get_document_chunks(doc_id)
    if not result:
        raise HTTPException(404, "Document not found")
    return ChunksResponse(**result)


@app.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    result = rag.delete_document(doc_id)
    if not result:
        raise HTTPException(404, "Document not found")
    return DeleteResponse(status="deleted", **result)


@app.post("/session/new", response_model=SessionResponse)
async def create_session():
    session_id = str(uuid.uuid4())[:8]
    sessions[session_id] = []
    return SessionResponse(session_id=session_id, created_at="now")


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(400, "Message cannot be empty")

    history_dicts = [{"role": h.role, "content": h.content} for h in req.history]

    async def generate():
        try:
            query_emb = rag._get_embedding(req.message)
            results = rag.store.search(query_emb, top_k=req.top_k * 3, include_embeddings=True)
            results = rag._mmr_rerank(query_emb, results, req.top_k)

            context = "\n\n".join(
                f"[Source: {r['filename']}]" + (f" [Page {r['page']}]" if r.get("page") else "")
                + f"\n{r['content']}"
                for r in results
            )

            sources_data = []
            for r in results:
                r.pop("embedding", None)
                sources_data.append({"filename": r["filename"], "score": round(r["score"], 3)})
            yield f"data: {json.dumps({'type': 'sources', 'sources': sources_data})}\n\n"

            system = f"You are an AI assistant. Use this context to answer:\n{context}\n\nIMPORTANT: Answer in the SAME LANGUAGE as the user's message."
            messages = [{"role": "system", "content": system}]
            for h in history_dicts[-10:]:
                messages.append({"role": h["role"], "content": h["content"]})
            messages.append({"role": "user", "content": req.message})

            stream = ollama.chat(
                model=settings.llm_model,
                messages=messages,
                options={"temperature": 0.3},
                stream=True,
            )
            full = ""
            for chunk in stream:
                content = chunk["message"]["content"]
                full += content
                yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"

            yield f"data: {json.dumps({'type': 'done', 'full': full})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/", response_class=HTMLResponse)
async def root():
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>RAG Studio — Ollama + ChromaDB</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github-dark.min.css">
  <script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/marked/15.0.4/marked.min.js"></script>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    :root {
      --bg: #0d1117; --surface: #161b22; --surface2: #21262d;
      --border: #30363d; --text: #e6edf3; --muted: #8b949e;
      --blue: #58a6ff; --green: #3fb950; --red: #f85149; --orange: #d29922;
      --sidebar-w: 340px; --radius: 8px;
    }
    html, body { height: 100%; }
    body {
      color: var(--text); font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      background: var(--bg); display: flex; overflow: hidden;
    }

    /* Layout */
    .sidebar {
      width: var(--sidebar-w); min-width: var(--sidebar-w);
      background: var(--surface); border-right: 1px solid var(--border);
      display: flex; flex-direction: column; height: 100vh; overflow: hidden;
    }
    .main {
      flex: 1; display: flex; flex-direction: column; height: 100vh; overflow: hidden;
    }

    /* Sidebar */
    .sidebar-header {
      padding: 18px 20px; border-bottom: 1px solid var(--border);
      display: flex; align-items: center; gap: 10px;
    }
    .sidebar-header .logo { font-size: 18px; font-weight: 800; color: var(--blue); }
    .sidebar-header .badge {
      background: var(--surface2); border: 1px solid var(--border);
      padding: 2px 8px; border-radius: 12px; font-size: 10px; color: var(--muted);
    }
    .sidebar-status {
      display: flex; gap: 12px; padding: 12px 20px; border-bottom: 1px solid var(--border);
      font-size: 12px; color: var(--muted);
    }
    .sidebar-status .dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; margin-right: 4px; }
    .dot-on { background: var(--green); box-shadow: 0 0 6px var(--green); }
    .dot-off { background: var(--red); }
    .sidebar-content { flex: 1; overflow-y: auto; padding: 16px 20px; }

    .drop-zone {
      border: 2px dashed var(--border); border-radius: var(--radius);
      padding: 24px; text-align: center; cursor: pointer;
      transition: all .25s; margin-bottom: 16px;
    }
    .drop-zone:hover, .drop-zone.dragover {
      border-color: var(--blue); background: rgba(88,166,255,.06);
    }
    .drop-zone-icon { font-size: 28px; color: var(--muted); margin-bottom: 6px; }
    .drop-zone-text { color: var(--muted); font-size: 13px; }
    .drop-zone-hint { color: var(--muted); font-size: 11px; margin-top: 4px; }

    .doc-list-title {
      font-size: 12px; text-transform: uppercase; letter-spacing: .8px;
      color: var(--muted); margin-bottom: 10px; display: flex; justify-content: space-between;
    }
    .doc-item {
      display: flex; align-items: center; justify-content: space-between;
      padding: 10px 12px; background: var(--surface2); border: 1px solid var(--border);
      border-radius: var(--radius); margin-bottom: 6px; cursor: pointer;
      transition: background .2s;
    }
    .doc-item:hover { background: #2a2f38; }
    .doc-item .name { font-size: 13px; font-weight: 500; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .doc-item .meta { font-size: 11px; color: var(--muted); margin-top: 2px; }
    .doc-item .del-btn {
      background: none; border: none; color: var(--muted); cursor: pointer;
      font-size: 16px; padding: 2px 6px; border-radius: 4px; opacity: 0;
      transition: all .2s;
    }
    .doc-item:hover .del-btn { opacity: 1; }
    .doc-item .del-btn:hover { color: var(--red); background: rgba(248,81,73,.15); }
    .doc-item.active { border-color: var(--blue); background: rgba(88,166,255,.08); }
    .empty-state { text-align: center; padding: 32px 0; color: var(--muted); font-size: 13px; }

    /* Modal */
    .modal-overlay {
      position: fixed; inset: 0; background: rgba(0,0,0,.7); z-index: 1000;
      display: none; align-items: center; justify-content: center;
      backdrop-filter: blur(4px);
    }
    .modal-overlay.open { display: flex; }
    .modal {
      background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
      width: 700px; max-width: 90vw; max-height: 80vh; display: flex;
      flex-direction: column; box-shadow: 0 20px 60px rgba(0,0,0,.5);
    }
    .modal-header {
      display: flex; align-items: center; justify-content: space-between;
      padding: 16px 20px; border-bottom: 1px solid var(--border);
    }
    .modal-header h3 { font-size: 15px; font-weight: 600; }
    .modal-header .close-btn {
      background: none; border: none; color: var(--muted); font-size: 20px;
      cursor: pointer; padding: 4px 8px; border-radius: 4px; line-height: 1;
    }
    .modal-header .close-btn:hover { color: var(--text); background: var(--surface2); }
    .modal-body { overflow-y: auto; padding: 16px 20px; }
    .modal-body .chunk-card {
      background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
      padding: 14px; margin-bottom: 10px;
    }
    .modal-body .chunk-card .chunk-label {
      font-size: 11px; text-transform: uppercase; letter-spacing: .6px;
      color: var(--blue); margin-bottom: 6px;
    }
    .modal-body .chunk-card .chunk-content {
      font-size: 13px; line-height: 1.6; color: var(--text);
      white-space: pre-wrap; max-height: 180px; overflow-y: auto;
    }
    .modal-footer {
      padding: 12px 20px; border-top: 1px solid var(--border);
      font-size: 12px; color: var(--muted); text-align: right;
    }

    /* Main chat */
    .chat-header {
      padding: 14px 24px; border-bottom: 1px solid var(--border);
      background: var(--surface); display: flex; align-items: center; justify-content: space-between;
    }
    .chat-header h2 { font-size: 16px; font-weight: 600; }
    .chat-header .actions { display: flex; gap: 8px; }
    .chat-header .actions button {
      background: var(--surface2); border: 1px solid var(--border);
      color: var(--muted); padding: 6px 12px; border-radius: 6px;
      font-size: 12px; cursor: pointer; transition: all .2s;
    }
    .chat-header .actions button:hover { color: var(--text); border-color: var(--muted); }

    .chat-messages {
      flex: 1; overflow-y: auto; padding: 24px;
      display: flex; flex-direction: column; gap: 16px;
    }
    .msg { display: flex; gap: 12px; max-width: 800px; }
    .msg.user { align-self: flex-end; flex-direction: row-reverse; }
    .msg .avatar {
      width: 30px; height: 30px; border-radius: 8px; display: flex;
      align-items: center; justify-content: center; font-size: 13px;
      flex-shrink: 0; margin-top: 2px;
    }
    .msg.user .avatar { background: var(--blue); color: #0d1117; }
    .msg.assistant .avatar { background: var(--surface2); color: var(--muted); border: 1px solid var(--border); }
    .msg .bubble {
      padding: 12px 16px; border-radius: 12px; font-size: 14px; line-height: 1.6;
      min-width: 0; word-wrap: break-word;
    }
    .msg.user .bubble {
      background: var(--blue); color: #0d1117;
      border-bottom-right-radius: 4px;
    }
    .msg.assistant .bubble {
      background: var(--surface2); border: 1px solid var(--border);
      border-bottom-left-radius: 4px;
    }
    .msg .bubble p { margin-bottom: 8px; }
    .msg .bubble p:last-child { margin-bottom: 0; }
    .msg .bubble code {
      background: rgba(0,0,0,.3); padding: 2px 6px; border-radius: 4px;
      font-size: 13px; font-family: 'JetBrains Mono', 'Fira Code', monospace;
    }
    .msg .bubble pre {
      background: #0d1117; border: 1px solid var(--border); border-radius: 6px;
      padding: 12px; overflow-x: auto; margin: 8px 0;
    }
    .msg .bubble pre code { background: none; padding: 0; }
    .msg .bubble ul, .msg .bubble ol { padding-left: 20px; margin-bottom: 8px; }
    .msg .bubble a { color: var(--blue); text-decoration: none; }
    .msg .bubble a:hover { text-decoration: underline; }
    .msg .sources {
      margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--border);
      font-size: 12px; color: var(--muted);
    }
    .msg .sources span { display: inline-block; margin-right: 8px; margin-bottom: 4px; }
    .sources-badge {
      display: inline-block; background: rgba(88,166,255,.12); color: var(--blue);
      padding: 2px 8px; border-radius: 10px; font-size: 11px;
    }

    .thinking-dots { display: flex; gap: 4px; padding: 4px 0; }
    .thinking-dots span {
      width: 6px; height: 6px; border-radius: 50%; background: var(--muted);
      animation: bounce 1.2s infinite;
    }
    .thinking-dots span:nth-child(2) { animation-delay: .2s; }
    .thinking-dots span:nth-child(3) { animation-delay: .4s; }
    @keyframes bounce { 0%,60%,100% { transform: translateY(0); } 30% { transform: translateY(-6px); } }

    .chat-input-area {
      padding: 16px 24px; border-top: 1px solid var(--border);
      background: var(--surface);
    }
    .chat-input-row {
      display: flex; gap: 10px; align-items: center;
      background: var(--bg); border: 1px solid var(--border);
      border-radius: 10px; padding: 4px 4px 4px 16px;
      transition: border-color .2s;
    }
    .chat-input-row:focus-within { border-color: var(--blue); }
    .chat-input-row input {
      flex: 1; background: none; border: none; color: var(--text);
      font-size: 14px; outline: none; padding: 10px 0;
    }
    .chat-input-row input::placeholder { color: var(--muted); }
    .chat-input-row button {
      background: var(--blue); color: #0d1117; border: none;
      width: 36px; height: 36px; border-radius: 8px; font-size: 18px;
      cursor: pointer; transition: opacity .2s; display: flex;
      align-items: center; justify-content: center;
    }
    .chat-input-row button:hover { opacity: .85; }
    .chat-input-row button:disabled { opacity: .4; cursor: not-allowed; }

    .toast {
      position: fixed; bottom: 24px; right: 24px;
      background: var(--surface2); border: 1px solid var(--border);
      color: var(--text); padding: 12px 20px; border-radius: var(--radius);
      font-size: 13px; display: none; z-index: 999;
      box-shadow: 0 4px 20px rgba(0,0,0,.4);
    }

    /* Scrollbar */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--surface2); border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--border); }

    @media (max-width: 768px) {
      .sidebar { display: none; }
    }
  </style>
</head>
<body>

<div class="sidebar" id="sidebar">
  <div class="sidebar-header">
    <span class="logo">RAG Studio</span>
    <span class="badge">v2.0</span>
  </div>
  <div class="sidebar-status">
    <span><span class="dot dot-on" id="dotLLM"></span> <span id="llmName">Ollama</span></span>
    <span id="docCount">0 docs</span>
    <span id="chunkCount">0 chunks</span>
  </div>
  <div class="sidebar-content">
    <div class="drop-zone" id="dropZone">
      <div class="drop-zone-icon">+</div>
      <div class="drop-zone-text">Upload PDF, DOCX, or TXT</div>
      <div class="drop-zone-hint">Click or drop files here (max 10MB)</div>
    </div>
    <input type="file" id="fileInput" accept=".pdf,.docx,.txt" style="display:none" multiple>

    <div class="doc-list-title">
      <span>Documents</span>
      <span id="docListCount">0</span>
    </div>
    <div id="docList"></div>
  </div>
</div>

<div class="main">
  <div class="chat-header">
    <h2>Chat</h2>
    <div class="actions">
      <button onclick="clearChat()">Clear</button>
    </div>
  </div>
  <div class="chat-messages" id="chatMessages">
    <div class="msg assistant">
      <div class="avatar">AI</div>
      <div class="bubble">
        <p>Upload a document to get started, then ask me anything about it.</p>
        <p style="color:var(--muted);font-size:13px;">Supports PDF, DOCX, and TXT files.</p>
      </div>
    </div>
  </div>
  <div class="chat-input-area">
    <div class="chat-input-row">
      <input type="text" id="chatInput" placeholder="Ask anything about your documents..." autofocus>
      <button id="sendBtn" onclick="sendMessage()">→</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<div class="modal-overlay" id="modalOverlay">
  <div class="modal">
    <div class="modal-header">
      <h3 id="modalTitle">Document Chunks</h3>
      <button class="close-btn" onclick="closeModal()">&times;</button>
    </div>
    <div class="modal-body" id="modalBody">
      <div style="text-align:center;padding:40px;color:var(--muted);">Loading...</div>
    </div>
    <div class="modal-footer" id="modalFooter"></div>
  </div>
</div>

<script>
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const docList = document.getElementById('docList');
const chatMessages = document.getElementById('chatMessages');
const chatInput = document.getElementById('chatInput');
const sendBtn = document.getElementById('sendBtn');
let sessionHistory = [];
let isStreaming = false;

// Drag & drop
dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', e => { e.preventDefault(); dropZone.classList.remove('dragover'); uploadFiles(e.dataTransfer.files); });
fileInput.addEventListener('change', () => uploadFiles(fileInput.files));
chatInput.addEventListener('keydown', e => { if (e.key === 'Enter' && !isStreaming) sendMessage(); });

// Upload
async function uploadFiles(files) {
  for (const file of files) await uploadFile(file);
  refreshDocList();
}

async function uploadFile(file) {
  const ext = '.' + file.name.split('.').pop().toLowerCase();
  if (!['.pdf', '.docx', '.txt'].includes(ext)) {
    showToast('Unsupported: ' + file.name, 'error');
    return;
  }
  const item = document.createElement('div');
  item.className = 'doc-item';
  item.innerHTML = '<div style="flex:1"><div class="name">' + file.name + '</div><div class="meta">uploading...</div></div>';
  docList.prepend(item);

  const form = new FormData();
  form.append('file', file);
  try {
    const res = await fetch('/ingest', { method: 'POST', body: form });
    const data = await res.json();
    if (res.ok) {
      item.innerHTML = '<div style="flex:1"><div class="name">' + file.name + '</div><div class="meta">' + data.chunks + ' chunks</div></div><button class="del-btn" onclick="deleteDoc(\'' + data.id + '\', this)" title="Delete">×</button>';
      showToast('Indexed: ' + file.name);
      addDocMessage('Document indexed: **' + file.name + '** (' + data.chunks + ' chunks)');
    } else {
      item.innerHTML = '<div style="flex:1"><div class="name">' + file.name + '</div><div class="meta" style="color:var(--red)">Error: ' + (data.detail || 'failed') + '</div></div>';
    }
  } catch(e) {
    item.innerHTML = '<div style="flex:1"><div class="name">' + file.name + '</div><div class="meta" style="color:var(--red)">' + e.message + '</div></div>';
  }
}

// Document list
async function refreshDocList() {
  try {
    const res = await fetch('/documents');
    const data = await res.json();
    docList.innerHTML = '';
    document.getElementById('docListCount').textContent = data.documents.length;
    document.getElementById('docCount').textContent = data.documents.length + ' docs';
    document.getElementById('chunkCount').textContent = data.count + ' chunks';
    if (data.documents.length === 0) {
      docList.innerHTML = '<div class="empty-state">No documents yet.<br>Drop a file to start.</div>';
      return;
    }
    data.documents.forEach(doc => {
      const item = document.createElement('div');
      item.className = 'doc-item';
      item.innerHTML = '<div style="flex:1;cursor:pointer" onclick="previewDoc(\'' + doc.id + '\', \'' + doc.filename.replace(/'/g, "\\'") + '\')"><div class="name">' + doc.filename + '</div><div class="meta">' + doc.chunks + ' chunks · ' + doc.size_kb + ' KB</div></div><button class="del-btn" onclick="event.stopPropagation();deleteDoc(\'' + doc.id + '\', this)" title="Delete">×</button>';
      docList.appendChild(item);
    });
  } catch(e) { /* ignore */ }
}

async function deleteDoc(docId, btn) {
  if (!confirm('Delete this document?')) return;
  btn.textContent = '...';
  try {
    const res = await fetch('/documents/' + docId, { method: 'DELETE' });
    const data = await res.json();
    if (res.ok) {
      showToast('Deleted: ' + data.filename);
      refreshDocList();
      addDocMessage('Document deleted: **' + data.filename + '**');
    }
  } catch(e) {
    showToast('Delete failed', 'error');
  }
}

// Chat - streaming SSE
async function sendMessage() {
  const msg = chatInput.value.trim();
  if (!msg || isStreaming) return;
  chatInput.value = '';
  isStreaming = true;
  sendBtn.textContent = '•';
  sendBtn.disabled = true;

  addMessage(msg, 'user');
  const msgDiv = addMessage('', 'assistant', true);

  try {
    const res = await fetch('/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg, history: sessionHistory, top_k: 5 }),
    });
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let fullText = '';
    let sourcesHtml = '';
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const jsonStr = line.slice(6).trim();
        if (!jsonStr) continue;
        try {
          const data = JSON.parse(jsonStr);
          if (data.type === 'token') {
            fullText += data.content;
            msgDiv.innerHTML = marked.parse(fullText) + sourcesHtml;
            msgDiv.querySelectorAll('pre code').forEach(b => hljs.highlightElement(b));
            chatMessages.scrollTop = chatMessages.scrollHeight;
          } else if (data.type === 'sources') {
            sourcesHtml = '<div class="sources">' + data.sources.map(s =>
              '<span class="sources-badge">' + s.filename + ' (' + s.score + ')</span>'
            ).join('') + '</div>';
          } else if (data.type === 'done') {
            fullText = data.full;
            msgDiv.innerHTML = marked.parse(fullText) + sourcesHtml;
            msgDiv.querySelectorAll('pre code').forEach(b => hljs.highlightElement(b));
            sessionHistory.push({ role: 'user', content: msg });
            sessionHistory.push({ role: 'assistant', content: fullText });
          } else if (data.type === 'error') {
            msgDiv.innerHTML = '<p style="color:var(--red)">Error: ' + data.content + '</p>';
          }
        } catch(e) { /* skip parse errors */ }
      }
    }
    msgDiv.classList.remove('loading');
  } catch(e) {
    msgDiv.innerHTML = '<p style="color:var(--red)">Connection error: ' + e.message + '</p>';
  }
  isStreaming = false;
  sendBtn.textContent = '→';
  sendBtn.disabled = false;
  chatInput.focus();
}

function addMessage(text, role, loading) {
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  if (loading) div.classList.add('loading');
  const avatar = role === 'user' ? 'U' : 'AI';
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  if (loading) {
    bubble.innerHTML = '<div class="thinking-dots"><span></span><span></span><span></span></div>';
  } else if (text) {
    bubble.innerHTML = marked.parse(text);
    bubble.querySelectorAll('pre code').forEach(b => hljs.highlightElement(b));
  }
  div.innerHTML = '<div class="avatar">' + avatar + '</div>';
  div.appendChild(bubble);
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return bubble;
}

function addDocMessage(text) {
  const div = document.createElement('div');
  div.className = 'msg assistant';
  div.innerHTML = '<div class="avatar">AI</div><div class="bubble">' + marked.parse(text) + '</div>';
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function clearChat() {
  chatMessages.innerHTML = '';
  sessionHistory = [];
  addDocMessage('Chat cleared. Ask me anything about your documents.');
}

// Document preview modal
async function previewDoc(docId, filename) {
  document.getElementById('modalTitle').textContent = filename;
  document.getElementById('modalBody').innerHTML = '<div style="text-align:center;padding:40px;color:var(--muted)">Loading chunks...</div>';
  document.getElementById('modalOverlay').classList.add('open');
  try {
    const res = await fetch('/documents/' + docId + '/chunks');
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail);
    let html = '';
    data.chunks.forEach((chunk, i) => {
      html += '<div class="chunk-card">' +
        '<div class="chunk-label">Chunk ' + (i + 1) + ' of ' + data.total_chunks + '</div>' +
        '<div class="chunk-content">' + escapeHtml(chunk.content) + '</div>' +
        '</div>';
    });
    document.getElementById('modalBody').innerHTML = html;
    document.getElementById('modalFooter').textContent = data.total_chunks + ' chunks total';
  } catch(e) {
    document.getElementById('modalBody').innerHTML = '<div style="text-align:center;padding:40px;color:var(--red)">Error: ' + e.message + '</div>';
  }
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('open');
}

function escapeHtml(text) {
  const d = document.createElement('div');
  d.textContent = text;
  return d.innerHTML;
}

// Close modal on overlay click
document.getElementById('modalOverlay').addEventListener('click', function(e) {
  if (e.target === this) closeModal();
});
// Close on Escape
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

function showToast(msg, type) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.borderColor = type === 'error' ? 'var(--red)' : 'var(--green)';
  t.style.display = 'block';
  setTimeout(() => t.style.display = 'none', 3000);
}

// Init
marked.setOptions({ breaks: true, gfm: true });
refreshDocList();
fetch('/health').then(r => r.json()).then(d => {
  document.getElementById('dotLLM').className = 'dot dot-on';
  document.getElementById('llmName').textContent = d.llm;
}).catch(() => document.getElementById('dotLLM').className = 'dot dot-off');
</script>
</body>
</html>"""
    return HTMLResponse(content=html)
