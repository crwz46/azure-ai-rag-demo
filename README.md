# RAG Studio — Ollama + ChromaDB

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)](https://fastapi.tiangolo.com)
[![Ollama](https://img.shields.io/badge/Ollama-Local_LLM-5B5BD6)](https://ollama.com)
[![tests](https://img.shields.io/badge/tests-7%2F7-brightgreen)]()

**Local RAG (Retrieval-Augmented Generation)** — 100% offline, no cloud API keys needed. Upload PDF/DOCX/TXT, ask questions, get streaming AI answers with source citations.

![Dashboard](screenshots/dashboard-chat.jpg)
*Ask questions and get streaming answers with source citations.*

## Features

- **Streaming responses** — See AI answers token-by-token as they're generated
- **Document management** — Upload, list, view chunks, delete documents
- **Real-time chat UI** — ChatGPT-like interface with markdown & code highlighting
- **Full API** — REST endpoints for everything (ingest, query, chat, manage)
- **100% local** — No cloud APIs, no data leaves your machine
- **Multi-format** — PDF, DOCX, and TXT support

## Architecture

```
User -> FastAPI -> Ollama (embeddings) -> ChromaDB (vector search)
                  |
            Ollama (LLM) <- retrieved context (streaming)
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

| Page | URL |
|------|-----|
| **RAG Studio** | http://localhost:8000 |
| **API Docs** | http://localhost:8000/docs |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health + document count |
| POST | `/ingest` | Upload and index a document |
| GET | `/documents` | List all indexed documents |
| GET | `/documents/{id}/chunks` | View chunks for a document |
| DELETE | `/documents/{id}` | Delete a document and its chunks |
| POST | `/query` | Ask a question (stateless) |
| POST | `/chat` | Ask with conversation history |
| POST | `/chat/stream` | Ask with SSE streaming response |

## Demo

![Empty Dashboard](screenshots/dashboard-empty.jpg)
*Clean dashboard — upload zone + document sidebar + chat area.*

![With Document](screenshots/dashboard-with-doc.jpg)
*Document indexed — shows in the sidebar with chunk count.*

## Why Ollama + ChromaDB?

| Feature | Local (this project) | Cloud (Azure/GCP) |
|---------|---------------------|-------------------|
| Cost | Free | Pay per token |
| Privacy | Data stays local | Data sent to cloud |
| Setup | pip install | API keys, auth, quotas |
| Offline | Yes | No |
| Latency | Variable (CPU) | Fast |

## Project Structure

```
.
├── app/
│   ├── main.py          # FastAPI app + HTML dashboard (v2.0)
│   ├── rag.py           # RAG pipeline (ChromaDB + Ollama)
│   ├── config.py        # Settings
│   └── models.py        # Pydantic models
├── tests/
│   └── test_health.py   # 7 API tests
├── screenshots/         # Dashboard screenshots
├── Dockerfile
├── docker-compose.yml   # Includes Ollama service
├── requirements.txt
└── README.md
```
