import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from app.config import settings
from app.models import ChatRequest, ChatResponse, DocumentResponse, QueryRequest, QueryResponse
from app.rag import DocumentProcessor, RAGEngine

rag = RAGEngine()

app = FastAPI(
    title="RAG Demo — Ollama + ChromaDB",
    description="Local RAG with Ollama LLM + ChromaDB vector search",
    version="1.0.0",
)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "llm": settings.llm_model,
        "embedding": settings.embedding_model,
        "documents": rag.store.count(),
    }


@app.post("/ingest", response_model=DocumentResponse)
async def ingest_document(file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in DocumentProcessor.SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported format: {ext}. Use PDF, DOCX, or TXT.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        if len(content) > settings.max_document_size_mb * 1024 * 1024:
            os.unlink(tmp.name)
            raise HTTPException(400, f"File too large. Max {settings.max_document_size_mb}MB.")
        tmp.write(content)
        tmp_path = tmp.name

    try:
        result = rag.ingest(tmp_path)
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


@app.get("/", response_class=HTMLResponse)
async def root():
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>RAG Demo — Ollama + ChromaDB</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    :root { --bg: #0d1117; --surface: #161b22; --surface2: #21262d; --border: #30363d; --text: #c9d1d9; --muted: #8b949e; --blue: #58a6ff; --green: #3fb950; --red: #f85149; }
    body { color: var(--text); font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: var(--bg); min-height: 100vh; }
    nav { display: flex; align-items: center; justify-content: space-between; padding: 16px 32px; border-bottom: 1px solid var(--border); background: var(--surface); position: sticky; top: 0; z-index: 100; }
    .logo { font-size: 20px; font-weight: 700; color: var(--blue); text-decoration: none; display: flex; align-items: center; gap: 10px; }
    .nav-links a { color: var(--muted); text-decoration: none; font-size: 14px; margin-left: 24px; }
    .nav-links a:hover { color: var(--text); }
    .badge { background: var(--surface2); border: 1px solid var(--border); padding: 3px 10px; border-radius: 20px; font-size: 12px; color: var(--muted); }
    .container { max-width: 960px; margin: 0 auto; padding: 32px 24px; }
    .hero { text-align: center; padding: 48px 0 32px; }
    .hero h1 { font-size: 36px; font-weight: 800; color: #f0f6fc; }
    .hero h1 span { color: var(--blue); }
    .hero p { color: var(--muted); font-size: 16px; max-width: 500px; margin: 12px auto 24px; }
    .status-bar { display: flex; justify-content: center; gap: 24px; flex-wrap: wrap; margin-bottom: 40px; }
    .status-item { display: flex; align-items: center; gap: 6px; font-size: 13px; padding: 6px 14px; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; }
    .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
    .dot-on { background: var(--green); } .dot-off { background: var(--red); }
    .card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; margin-bottom: 24px; }
    .card-header { background: var(--surface2); padding: 14px 20px; font-size: 14px; font-weight: 600; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 8px; }
    .card-body { padding: 20px; }
    .drop-zone { border: 2px dashed var(--border); border-radius: 10px; padding: 40px; text-align: center; cursor: pointer; transition: border-color .3s; }
    .drop-zone:hover, .drop-zone.dragover { border-color: var(--blue); background: rgba(88,166,255,.05); }
    .drop-zone-icon { font-size: 40px; margin-bottom: 12px; }
    .drop-zone-text { color: var(--muted); font-size: 14px; }
    .input-group { display: flex; gap: 10px; }
    .input-group input { flex: 1; background: var(--bg); border: 1px solid var(--border); color: var(--text); padding: 10px 14px; border-radius: 8px; font-size: 14px; outline: none; }
    .input-group input:focus { border-color: var(--blue); }
    .btn { background: var(--blue); color: #0d1117; padding: 10px 22px; border-radius: 8px; border: none; font-size: 14px; font-weight: 700; cursor: pointer; transition: opacity .2s; }
    .btn:hover { opacity: .85; }
    .btn:disabled { opacity: .5; cursor: not-allowed; }
    .result-box { display: none; margin-top: 16px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 16px; max-height: 400px; overflow-y: auto; }
    .result-box.visible { display: block; }
    .chat-box { height: 400px; overflow-y: auto; padding: 16px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 12px; display: flex; flex-direction: column; gap: 12px; }
    .chat-msg { max-width: 80%; padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.5; }
    .chat-msg.user { align-self: flex-end; background: var(--blue); color: #0d1117; }
    .chat-msg.assistant { align-self: flex-start; background: var(--surface2); color: var(--text); }
    .chat-msg .sources { font-size: 11px; color: var(--muted); margin-top: 6px; }
    .toast { position: fixed; bottom: 24px; right: 24px; background: var(--green); color: #0d1117; padding: 12px 20px; border-radius: 8px; font-weight: 600; font-size: 14px; display: none; z-index: 999; }
    .spinner { display: inline-block; width: 14px; height: 14px; border: 2px solid #0d1117; border-top-color: transparent; border-radius: 50%; animation: spin .7s linear infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
    .file-list { margin-top: 12px; }
    .file-item { display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; background: var(--surface2); border-radius: 6px; margin-bottom: 6px; font-size: 13px; }
    .file-item .status { color: var(--green); font-size: 12px; }
    @media (max-width: 600px) { nav { padding: 12px 16px; } .nav-links a { margin-left: 12px; } .hero h1 { font-size: 26px; } }
  </style>
</head>
<body>
  <nav>
    <a class="logo" href="/">RAG Demo</a>
    <div class="nav-links">
      <a href="/docs">API Docs</a>
      <a href="https://ollama.com" target="_blank">Ollama</a>
    </div>
    <span class="badge">v1.0.0</span>
  </nav>

  <div class="container">
    <div class="hero">
      <h1>Local <span>RAG</span> Demo</h1>
      <p>Upload documents, ask questions. Powered by Ollama + ChromaDB — 100% local, no cloud needed.</p>
      <div class="status-bar" id="statusBar">
        <div class="status-item"><span class="dot" id="dotLLM"></span> <span id="llmName">Ollama</span></div>
        <div class="status-item"><span id="docCount">0</span> documents indexed</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">Upload Document</div>
      <div class="card-body">
        <div class="drop-zone" id="dropZone">
          <div class="drop-zone-icon">+</div>
          <div class="drop-zone-text">Drop a PDF, DOCX, or TXT file here</div>
          <div class="drop-zone-hint" style="color:var(--muted);font-size:12px;margin-top:8px;">or click to browse (max 10MB)</div>
        </div>
        <input type="file" id="fileInput" accept=".pdf,.docx,.txt" style="display:none">
        <div class="file-list" id="fileList"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">Chat with Documents</div>
      <div class="card-body">
        <div class="chat-box" id="chatBox">
          <div class="chat-msg assistant">Upload a document first, then ask me anything about it!</div>
        </div>
        <div class="input-group">
          <input type="text" id="chatInput" placeholder="Ask a question about your documents..." />
          <button class="btn" id="chatBtn" onclick="sendMessage()">Send</button>
        </div>
      </div>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    const dropZone = document.getElementById('dropZone');
    const fileInput = document.getElementById('fileInput');
    const fileList = document.getElementById('fileList');
    const chatBox = document.getElementById('chatBox');
    const chatInput = document.getElementById('chatInput');
    const chatBtn = document.getElementById('chatBtn');
    let indexedFiles = [];

    dropZone.addEventListener('click', () => fileInput.click());
    dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
    dropZone.addEventListener('drop', e => { e.preventDefault(); dropZone.classList.remove('dragover'); handleFiles(e.dataTransfer.files); });
    fileInput.addEventListener('change', () => handleFiles(fileInput.files));
    chatInput.addEventListener('keydown', e => { if (e.key === 'Enter') sendMessage(); });

    async function handleFiles(files) {
      for (const file of files) await uploadFile(file);
    }

    async function uploadFile(file) {
      if (!['.pdf', '.docx', '.txt'].some(ext => file.name.toLowerCase().endsWith(ext))) {
        showToast('Unsupported file type: ' + file.name);
        return;
      }
      const item = document.createElement('div');
      item.className = 'file-item';
      item.innerHTML = '<span>' + file.name + '</span><span class="status">uploading...</span>';
      fileList.prepend(item);

      const form = new FormData();
      form.append('file', file);

      try {
        const res = await fetch('/ingest', { method: 'POST', body: form });
        const data = await res.json();
        if (res.ok) {
          item.innerHTML = '<span>' + file.name + '</span><span class="status">' + data.chunks + ' chunks indexed</span>';
          indexedFiles.push(file.name);
          document.getElementById('docCount').textContent = indexedFiles.length;
          showToast(file.name + ' indexed successfully');
        } else {
          item.innerHTML = '<span>' + file.name + '</span><span class="status" style="color:var(--red)">Error: ' + (data.detail || 'unknown') + '</span>';
        }
      } catch(e) {
        item.innerHTML = '<span>' + file.name + '</span><span class="status" style="color:var(--red)">' + e.message + '</span>';
      }
    }

    async function sendMessage() {
      const msg = chatInput.value.trim();
      if (!msg) return;
      chatInput.value = '';
      chatBtn.disabled = true;
      chatBtn.textContent = '...';

      addMessage(msg, 'user');
      addMessage('...', 'assistant', true);

      try {
        const res = await fetch('/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: msg, history: [] }),
        });
        const data = await res.json();
        removeLoading();
        if (res.ok) {
          addMessage(data.answer + formatSources(data.sources), 'assistant');
        } else {
          addMessage('Error: ' + (data.detail || 'unknown'), 'assistant');
        }
      } catch(e) {
        removeLoading();
        addMessage('Request failed: ' + e.message, 'assistant');
      }
      chatBtn.disabled = false;
      chatBtn.textContent = 'Send';
    }

    function addMessage(text, role, loading) {
      const div = document.createElement('div');
      div.className = 'chat-msg ' + role;
      if (loading) div.id = 'loadingMsg';
      div.innerHTML = text.replace(/\n/g, '<br>');
      chatBox.appendChild(div);
      chatBox.scrollTop = chatBox.scrollHeight;
    }

    function removeLoading() {
      const el = document.getElementById('loadingMsg');
      if (el) el.remove();
    }

    function formatSources(sources) {
      if (!sources || sources.length === 0) return '';
      const unique = [...new Set(sources.map(s => s.filename))];
      return '<div class="sources">Sources: ' + unique.join(', ') + '</div>';
    }

    function showToast(msg) {
      const t = document.getElementById('toast');
      t.innerHTML = msg;
      t.style.display = 'block';
      setTimeout(() => t.style.display = 'none', 3000);
    }

    fetch('/health').then(r => r.json()).then(d => {
      document.getElementById('dotLLM').className = 'dot dot-on';
      document.getElementById('llmName').textContent = 'Ollama: ' + d.llm;
      document.getElementById('docCount').textContent = d.documents;
    }).catch(() => document.getElementById('dotLLM').className = 'dot dot-off');
  </script>
</body>
</html>"""
    return HTMLResponse(content=html)
