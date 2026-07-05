import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import chromadb
import fitz
import ollama
from docx import Document as DocxDocument

from app.config import settings


class DocumentProcessor:
    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

    @staticmethod
    def extract_text(file_path: str) -> tuple[str, int, int]:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            return DocumentProcessor._extract_pdf(file_path)
        elif ext == ".docx":
            return DocumentProcessor._extract_docx(file_path)
        elif ext == ".txt":
            return DocumentProcessor._extract_txt(file_path)
        raise ValueError(f"Unsupported file type: {ext}")

    @staticmethod
    def _extract_pdf(path: str) -> tuple[str, int, int]:
        text_parts = []
        with fitz.open(path) as doc:
            total = len(doc)
            for i, page in enumerate(doc, 1):
                t = page.get_text().strip()
                if t:
                    text_parts.append(f"[Page {i}]\n{t}")
        return "\n\n".join(text_parts), total, os.path.getsize(path)

    @staticmethod
    def _extract_docx(path: str) -> tuple[str, int, int]:
        doc = DocxDocument(path)
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        return text, len(doc.paragraphs), os.path.getsize(path)

    @staticmethod
    def _extract_txt(path: str) -> tuple[str, int, int]:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        return text, text.count("\n") + 1, os.path.getsize(path)

    @staticmethod
    def chunk_text(text: str, chunk_size: Optional[int] = None, overlap: Optional[int] = None) -> list[str]:
        cs = chunk_size or settings.chunk_size
        ov = overlap or settings.chunk_overlap
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if not paragraphs:
            return []
        chunks = []
        current_chunk = []
        current_len = 0
        for para in paragraphs:
            para_words = len(para.split())
            if current_len + para_words <= cs:
                current_chunk.append(para)
                current_len += para_words
            else:
                if current_chunk:
                    chunks.append("\n\n".join(current_chunk))
                overlap_texts = []
                overlap_len = 0
                for p in reversed(current_chunk):
                    pw = len(p.split())
                    if overlap_len + pw <= ov:
                        overlap_texts.insert(0, p)
                        overlap_len += pw
                    else:
                        break
                current_chunk = overlap_texts + [para]
                current_len = overlap_len + para_words
        if current_chunk:
            chunks.append("\n\n".join(current_chunk))
        return chunks


class VectorStore:
    def __init__(self):
        os.makedirs(settings.chroma_path, exist_ok=True)
        self.client = chromadb.PersistentClient(path=settings.chroma_path)
        self.collection = self.client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(self, documents: list[dict], embeddings: list[list[float]]):
        ids = [str(uuid.uuid4()) for _ in documents]
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=[d["content"] for d in documents],
            metadatas=[{
                "filename": d["filename"],
                "doc_id": d["doc_id"],
                "page": d.get("page", 0),
                "chunk_id": d["chunk_id"],
            } for d in documents],
        )

    def search(self, query_embedding: list[float], top_k: int = 5, doc_filter: Optional[str] = None, include_embeddings: bool = False) -> list[dict]:
        where = {"filename": doc_filter} if doc_filter else None
        include = ["documents", "metadatas", "distances"]
        if include_embeddings:
            include.append("embeddings")
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=include,
        )
        output = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i] if results["metadatas"] else {}
                item = {
                    "content": doc,
                    "filename": meta.get("filename", ""),
                    "doc_id": meta.get("doc_id", ""),
                    "page": meta.get("page"),
                    "chunk_id": meta.get("chunk_id"),
                    "score": 1 - results["distances"][0][i] if results["distances"] else 0,
                }
                if include_embeddings and isinstance(results.get("embeddings"), list) and len(results["embeddings"]) > 0 and results["embeddings"][0] is not None:
                    item["embedding"] = results["embeddings"][0][i]
                output.append(item)
        return output

    def get_chunks(self, doc_id: str) -> list[dict]:
        results = self.collection.get(
            where={"doc_id": doc_id},
            include=["documents", "metadatas"],
        )
        output = []
        if results["documents"]:
            for i, doc in enumerate(results["documents"]):
                meta = results["metadatas"][i] if results["metadatas"] else {}
                output.append({
                    "id": results["ids"][i],
                    "content": doc,
                    "chunk_id": meta.get("chunk_id"),
                })
        return output

    def delete_by_doc_id(self, doc_id: str) -> int:
        results = self.collection.get(where={"doc_id": doc_id})
        count = len(results["ids"])
        if count > 0:
            self.collection.delete(ids=results["ids"])
        return count

    def count(self) -> int:
        return self.collection.count()


class DocumentTracker:
    def __init__(self, path: Optional[str] = None):
        self.path = Path(path or settings.chroma_path) / "documents.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._docs: dict[str, dict] = {}
        self._load()

    def _load(self):
        if self.path.exists():
            try:
                with open(self.path, "r") as f:
                    data = json.load(f)
                    self._docs = {d["id"]: d for d in data}
            except (json.JSONDecodeError, KeyError):
                self._docs = {}

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(list(self._docs.values()), f, indent=2)

    def add(self, doc_id: str, filename: str, pages: int, chunks: int, size_bytes: int):
        self._docs[doc_id] = {
            "id": doc_id,
            "filename": filename,
            "pages": pages,
            "chunks": chunks,
            "size_kb": round(size_bytes / 1024, 1),
            "date_added": datetime.now(timezone.utc).isoformat(),
        }
        self._save()

    def remove(self, doc_id: str):
        self._docs.pop(doc_id, None)
        self._save()

    def list(self) -> list[dict]:
        return list(self._docs.values())

    def get(self, doc_id: str) -> Optional[dict]:
        return self._docs.get(doc_id)

    def find_by_filename(self, filename: str) -> Optional[dict]:
        for doc in self._docs.values():
            if doc["filename"] == filename:
                return doc
        return None


class RAGEngine:
    def __init__(self):
        self.store = VectorStore()
        self.tracker = DocumentTracker()

    def _get_embedding(self, text: str) -> list[float]:
        resp = ollama.embeddings(model=settings.embedding_model, prompt=text)
        return resp["embedding"]

    def _get_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        return [self._get_embedding(t) for t in texts]

    def ingest(self, file_path: str, original_filename: Optional[str] = None) -> dict:
        text, pages, size_bytes = DocumentProcessor.extract_text(file_path)
        chunks = DocumentProcessor.chunk_text(text)
        filename = original_filename or os.path.basename(file_path)
        doc_id = str(uuid.uuid4())

        documents = [
            {
                "content": chunk,
                "filename": filename,
                "doc_id": doc_id,
                "page": 0,
                "chunk_id": i,
            }
            for i, chunk in enumerate(chunks)
        ]

        embeddings = self._get_embeddings_batch([d["content"] for d in documents])
        self.store.add_documents(documents, embeddings)
        self.tracker.add(doc_id, filename, pages, len(chunks), size_bytes)

        return {
            "id": doc_id,
            "filename": filename,
            "pages": pages,
            "chunks": len(chunks),
            "status": "indexed",
        }

    def list_documents(self) -> list[dict]:
        return self.tracker.list()

    def delete_document(self, doc_id: str) -> Optional[dict]:
        doc = self.tracker.get(doc_id)
        if not doc:
            return None
        removed = self.store.delete_by_doc_id(doc_id)
        self.tracker.remove(doc_id)
        return {"filename": doc["filename"], "chunks_removed": removed}

    def get_document_chunks(self, doc_id: str) -> Optional[dict]:
        doc = self.tracker.get(doc_id)
        if not doc:
            return None
        chunks = self.store.get_chunks(doc_id)
        return {
            "id": doc_id,
            "filename": doc["filename"],
            "total_chunks": len(chunks),
            "chunks": chunks,
        }

    @staticmethod
    def _mmr_rerank(query_emb: list[float], candidates: list[dict], top_k: int, lambda_param: float = 0.7) -> list[dict]:
        if len(candidates) <= top_k:
            return candidates
        import math
        q = [float(x) for x in query_emb]
        cand_embs = [[float(x) for x in c["embedding"]] for c in candidates]
        def cosine_sim(a, b):
            dot = sum(ai * bi for ai, bi in zip(a, b))
            na = math.sqrt(sum(ai * ai for ai in a))
            nb = math.sqrt(sum(bi * bi for bi in b))
            return dot / (na * nb + 1e-10)
        selected_indices = []
        remaining = list(range(len(candidates)))
        while len(selected_indices) < top_k and remaining:
            best_idx = -1
            best_score = -1e9
            for i in remaining:
                rel = cosine_sim(q, cand_embs[i])
                if selected_indices:
                    div = max(cosine_sim(cand_embs[i], cand_embs[j]) for j in selected_indices)
                else:
                    div = 0
                mmr = lambda_param * rel - (1 - lambda_param) * div
                if mmr > best_score:
                    best_score = mmr
                    best_idx = i
            if best_idx >= 0:
                selected_indices.append(best_idx)
                remaining.remove(best_idx)
        return [candidates[i] for i in selected_indices]

    def query(self, question: str, top_k: int = 5) -> tuple[str, list[dict], int]:
        query_emb = self._get_embedding(question)
        results = self.store.search(query_emb, top_k=top_k * 3, include_embeddings=True)
        results = self._mmr_rerank(query_emb, results, top_k)
        for r in results:
            r.pop("embedding", None)

        context = "\n\n".join(
            f"[Source: {r['filename']}]" + (f" [Page {r['page']}]" if r.get("page") else "")
            + f"\n{r['content']}"
            for r in results
        )

        prompt = f"""You are an AI assistant. Answer the question based strictly on the context below.
If the context doesn't have enough info, say so.
Cite source filenames.

IMPORTANT: Answer in the SAME LANGUAGE as the question.

Context:
{context}

Question: {question}

Answer:"""

        resp = ollama.chat(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0.3},
        )

        answer = resp["message"]["content"]
        tokens = (resp.get("prompt_eval_count", 0) or 0) + (resp.get("eval_count", 0) or 0)

        return answer, results, tokens

    def chat(self, message: str, history: list[dict], top_k: int = 5) -> tuple[str, list[dict]]:
        query_emb = self._get_embedding(message)
        results = self.store.search(query_emb, top_k=top_k * 3, include_embeddings=True)
        results = self._mmr_rerank(query_emb, results, top_k)
        for r in results:
            r.pop("embedding", None)

        context = "\n\n".join(
            f"[Source: {r['filename']}]" + (f" [Page {r['page']}]" if r.get("page") else "")
            + f"\n{r['content']}"
            for r in results
        )

        system = f"You are an AI assistant. Use this context to answer:\n{context}\n\nIMPORTANT: Answer in the SAME LANGUAGE as the user's message."
        messages = [{"role": "system", "content": system}]
        for h in history[-10:]:
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": message})

        resp = ollama.chat(
            model=settings.llm_model,
            messages=messages,
            options={"temperature": 0.3},
        )

        return resp["message"]["content"], results
