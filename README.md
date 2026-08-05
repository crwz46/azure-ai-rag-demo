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
├── .aws/                 # ECS task definition (Fargate)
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

The repo ships with a production-grade CI/CD pipeline. Push to `main` → GitHub Actions builds the image → pushes to ECR → deploys to ECS.

### Prerequisites (one-time setup)

1. **ECR repository** (name: `rag-studio`)
2. **ECS cluster** (name: `rag-studio`, Fargate launch type)
3. **ECS service** (name: `rag-studio`) using the rendered task definition + an Application Load Balancer on port 8000
4. **EFS filesystem** for persistent ChromaDB data (so documents survive task restarts)
5. **IAM OIDC provider** in AWS for GitHub Actions + a role with ECR/ECS/EFS permissions
6. **CloudWatch log group** `/ecs/rag-studio`
7. **Ollama reachable** from the API container — either a GPU-backed EC2 instance/ECS service running Ollama, or point `OLLAMA_HOST` at an external endpoint

### GitHub secrets

| Secret | Value |
|--------|-------|
| `AWS_ROLE_ARN` | ARN of the OIDC deploy role |
| `AWS_ACCOUNT_ID` | Your AWS account ID |
| `OLLAMA_HOST` | IP/DNS of the Ollama server reachable from ECS |
| `EFS_ID` | EFS filesystem ID (e.g. `fs-12345678`) |

Then update the placeholders in `.aws/task-definition.json` (`ACCOUNT_ID`, `AWS_REGION_PLACEHOLDER`) or let the workflow sed them.

### One-time infrastructure notes

- The ALB target group must use port `8000` with a health check on `/health`.
- ECS tasks need `awsvpc` networking, a public subnet + security group allowing port 8000 from the ALB.
- For GPU-accelerated Ollama on AWS, use a `g4dn.xlarge` EC2 instance or an ECS task with GPU resources.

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
