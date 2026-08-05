# RAG Studio — Ollama + ChromaDB

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6)](https://typescriptlang.org)
[![AWS](https://img.shields.io/badge/AWS-ECS_%2B_Fargate-FF9900)](https://aws.amazon.com)

**Local RAG (Retrieval-Augmented Generation)** — upload PDF/DOCX/TXT, ask questions, get streaming AI answers with source citations. 100% offline capable, deployable to AWS.

## Features

- **Streaming responses** — AI answers rendered token-by-token via SSE
- **Modern frontend** — React 19 + TypeScript + Vite (replaced the old monolithic HTML/JS)
- **Document management** — upload, list, view chunks, delete documents
- **Markdown + code highlighting** — answers render rich text with syntax highlighting & copy buttons
- **Full REST API** — ingest, query, chat, manage
- **Multi-format** — PDF, DOCX, and TXT support

## Architecture

```
┌──────────────┐   SSE/JSON    ┌────────────┐    HTTP     ┌──────────┐
│  React + TS  │ ────────────▶ │  FastAPI   │ ──────────▶ │  Ollama  │
│  (frontend/) │ ◀──────────── │ (app/)     │  embeddings │(LLM+emb) │
└──────────────┘   streaming   └─────┬──────┘             └──────────┘
                                     │ vector search
                                     ▼
                                ┌──────────┐
                                │ ChromaDB │
                                └──────────┘
```

In production the Vite build (`frontend/dist`) is served directly by FastAPI via a static mount — one container, one origin, no CORS.

## Project Structure

```
.
├── app/                  # FastAPI backend
│   ├── main.py           # REST + SSE streaming API, serves frontend/dist
│   ├── rag.py            # RAG pipeline (ChromaDB + Ollama)
│   ├── config.py         # Settings
│   └── models.py         # Pydantic models
├── frontend/             # React 19 + TypeScript + Vite UI
│   ├── src/
│   │   ├── api/          # typed API client + stream parser
│   │   ├── components/   # Sidebar, Chat, UploadZone, ChunksModal, ...
│   │   └── App.tsx
│   └── vite.config.ts    # dev proxy → http://localhost:8000
├── .aws/                 # AWS IaC + scripts (CloudFormation, ECS task def, bootstrap/destroy)
├── .github/workflows/    # CI/CD: ECR + ECS deploy on push to main
├── tests/                # API tests
├── Dockerfile            # multi-stage: builds React, packages Python
└── docker-compose.yml
```

## Quick Start (local dev)

### Prerequisites

- Python 3.12+
- Node.js 20+
- Ollama with models: `ollama pull llama3.2 && ollama pull nomic-embed-text`

### 1. Backend

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows  |  source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (dev server with hot reload)

```bash
cd frontend
npm install
npm run dev                  # http://localhost:5173, proxies /chat /documents /ingest ... → :8000
```

### 3. Production build (served by FastAPI)

```bash
cd frontend
npm run build
cd ..
uvicorn app.main:app --port 8000    # http://localhost:8000 serves the React app + API
```

Or with Docker:

```bash
docker-compose up --build
```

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

## Deploy to AWS (ECS Fargate + ECR)

The repo ships with production-grade IaC and CI/CD. One command provisions the whole stack
(VPC, ALB, ECS, ECR, EFS, CloudWatch, GitHub OIDC role) and wires up GitHub Actions secrets.
After that, push to `main` → GitHub Actions builds the image → pushes to ECR → deploys to ECS.

### One-time setup

```powershell
# 1. Install AWS CLI and log in (aws configure / sso): https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html
# 2. Login to GitHub (gh auth login) if you have not yet.
# 3. From the repo root:
powershell -ExecutionPolicy Bypass -File .aws/bootstrap.ps1 -Region ap-southeast-1
```

The script creates the stack (~5–8 min), then sets 4 repo secrets:

| Secret | Value |
|--------|-------|
| `AWS_ROLE_ARN` | ARN of the OIDC deploy role |
| `AWS_ACCOUNT_ID` | Your AWS account ID |
| `OLLAMA_HOST` | IP/DNS of the Ollama server reachable from ECS |
| `EFS_ID` | EFS filesystem ID (persistent ChromaDB data) |

> **OLLAMA_HOST is required** — the API container needs a reachable Ollama instance
> (LLM + embeddings). Use a GPU EC2 instance (`g4dn.xlarge`), a separate ECS service,
> or an external host. ECS tasks reach it via `http://OLLAMA_HOST:11434`.

### After setup

1. Push to `main` (or run the workflow manually) → first deploy takes a few minutes.
2. Open the ALB URL printed by the script, or `http://<alb-dns>/health` for the health check.
3. Upgrade infra later: `aws cloudformation deploy` again with the same stack name — it is
   idempotent and updates only changed resources.

Full guide, architecture diagram, costs, troubleshooting and teardown: **`.aws/README.md`**.

## Why Local RAG (Ollama + ChromaDB)?

| Feature | Local (this project) | Cloud managed (Bedrock/Azure) |
|---------|---------------------|-------------------------------|
| Cost | Free (own hardware) | Pay per token |
| Privacy | Data stays on your infra | Data sent to provider |
| Offline | Yes | No |
| Latency | Variable (CPU/GPU) | Fast, managed |

## Tests

```bash
pip install pytest
pytest tests -q        # requires Ollama running for the ingest test
```
