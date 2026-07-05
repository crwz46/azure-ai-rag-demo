# RAG Demo — Ollama + ChromaDB

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)](https://fastapi.tiangolo.com)
[![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-5B5BD6)](https://ollama.com)
[![License](https://img.shields.io/badge/license-MIT-brightgreen)](LICENSE)

**Local RAG (Retrieval-Augmented Generation)** — 100% offline, no cloud API keys needed.

![Dashboard](screenshots/dashboard.jpg) Upload PDF/DOCX/TXT, ask questions, get AI answers with source citations.

## Architecture

```
User -> FastAPI -> Ollama (embeddings) -> ChromaDB (vector search)
                  |
            Ollama (LLM) <- retrieved context
                  |
            Answer with citations
```

## Quick Start

### 1. Install Ollama

```bash
# Linux / macOS
curl -fsSL https://ollama.com/install.sh | sh

# Windows
# Download from https://ollama.com/download
```

### 2. Pull models

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
```

### 3. Run the app

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Or with Docker:

```bash
docker-compose up --build
```

### 4. Open

- **Dashboard** → http://localhost:8000
- **API Docs** → http://localhost:8000/docs

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health + document count |
| POST | `/ingest` | Upload and index a document |
| POST | `/query` | Ask a question (stateless) |
| POST | `/chat` | Ask with conversation history |

## Project Structure

```
.
├── app/
│   ├── main.py          # FastAPI app + HTML dashboard
│   ├── rag.py           # RAG pipeline (ChromaDB + Ollama)
│   ├── config.py        # Settings
│   └── models.py        # Pydantic models
├── tests/
│   └── test_health.py   # API tests
├── Dockerfile
├── docker-compose.yml   # Includes Ollama service
├── requirements.txt
└── README.md
```
