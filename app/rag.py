import os
import uuid
from typing import Optional

import chromadb
import fitz
import ollama
from docx import Document as DocxDocument

from app.config import settings


class DocumentProcessor:
    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

    @staticmethod
    def extract_text(file_path: str) -> tuple[str, int]:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            return DocumentProcessor._extract_pdf(file_path)
        elif ext == ".docx":
            return DocumentProcessor._extract_docx(file_path)
        elif ext == ".txt":
            return DocumentProcessor._extract_txt(file_path)
        raise ValueError(f"Unsupported file type: {ext}")

    @staticmethod
    def _extract_pdf(path: str) -> tuple[str, int]:
        text_parts = []
        with fitz.open(path) as doc:
            total = len(doc)
            for i, page in enumerate(doc, 1):
                t = page.get_text().strip()
                if t:
                    text_parts.append(f"[Page {i}]\n{t}")
        return "\n\n".join(text_parts), total

    @staticmethod
    def _extract_docx(path: str) -> tuple[str, int]:
        doc = DocxDocument(path)
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        return text, len(doc.paragraphs)

    @staticmethod
    def _extract_txt(path: str) -> tuple[str, int]:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        return text, text.count("\n") + 1

    @staticmethod
    def chunk_text(text: str, chunk_size: Optional[int] = None, overlap: Optional[int] = None) -> list[str]:
        cs = chunk_size or settings.chunk_size
        ov = overlap or settings.chunk_overlap
        words = text.split()
        chunks = []
        start = 0
        while start < len(words):
            end = min(start + cs, len(words))
            chunks.append(" ".join(words[start:end]))
            start += cs - ov
            if start >= len(words):
                break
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
            metadatas=[{"filename": d["filename"], "page": d.get("page", 0), "chunk_id": d["chunk_id"]} for d in documents],
        )

    def search(self, query_embedding: list[float], top_k: int = 5) -> list[dict]:
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )
        output = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i] if results["metadatas"] else {}
                output.append({
                    "content": doc,
                    "filename": meta.get("filename", ""),
                    "page": meta.get("page"),
                    "score": 1 - results["distances"][0][i] if results["distances"] else 0,
                })
        return output

    def count(self) -> int:
        return self.collection.count()


class RAGEngine:
    def __init__(self):
        self.store = VectorStore()

    def _get_embedding(self, text: str) -> list[float]:
        resp = ollama.embeddings(model=settings.embedding_model, prompt=text)
        return resp["embedding"]

    def _get_embeddings_batch(self, texts: list[str]) -> list[list[float]]:
        return [self._get_embedding(t) for t in texts]

    def ingest(self, file_path: str) -> dict:
        text, pages = DocumentProcessor.extract_text(file_path)
        chunks = DocumentProcessor.chunk_text(text)
        filename = os.path.basename(file_path)

        documents = [
            {
                "content": chunk,
                "filename": filename,
                "page": 0,
                "chunk_id": i,
            }
            for i, chunk in enumerate(chunks)
        ]

        embeddings = self._get_embeddings_batch([d["content"] for d in documents])
        self.store.add_documents(documents, embeddings)

        return {
            "filename": filename,
            "pages": pages,
            "chunks": len(chunks),
            "status": "indexed",
        }

    def query(self, question: str, top_k: int = 5) -> tuple[str, list[dict], int]:
        query_emb = self._get_embedding(question)
        results = self.store.search(query_emb, top_k)

        context = "\n\n".join(
            f"[Source: {r['filename']}]" + (f" [Page {r['page']}]" if r.get("page") else "")
            + f"\n{r['content']}"
            for r in results
        )

        prompt = f"""You are an AI assistant. Answer the question based strictly on the context below.
If the context doesn't have enough info, say so.
Cite source filenames.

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
        results = self.store.search(query_emb, top_k)

        context = "\n\n".join(
            f"[Source: {r['filename']}]" + (f" [Page {r['page']}]" if r.get("page") else "")
            + f"\n{r['content']}"
            for r in results
        )

        system = f"You are an AI assistant. Use this context to answer:\n{context}"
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
