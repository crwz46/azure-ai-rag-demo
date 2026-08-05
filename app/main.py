import json
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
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
    title="RAG Demo â€” Ollama + ChromaDB",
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


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")


