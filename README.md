# AutoRAG Studio

AutoRAG Studio is a local-first platform for building and operating multi-agent Retrieval-Augmented Generation (RAG) systems with clear security boundaries, reproducible workflows, and operational visibility.

It is designed for:
- Engineers building internal AI assistants that need strong data isolation and traceability.
- Technical recruiters evaluating applied backend/system design, AI infra integration, and production-minded architecture choices.

## Project Overview

AutoRAG Studio separates concerns into explicit planes:
- A **control plane** for identity, policy, agent lifecycle, ingestion orchestration, and audit records.
- An **execution plane** for low-latency retrieval and generation.
- A **data plane** for object storage and vector search.
- An **automation plane** for scheduled/event-driven operations.

This split allows teams to prototype locally while preserving architecture patterns that map to production.

## Architecture

```mermaid
flowchart LR
  subgraph Frontend
    UI[React + Vite Dashboard]
  end

  subgraph ControlPlane[Control Plane]
    DJ[Django + DRF]
    SQL[(SQLite metadata DB)]
  end

  subgraph ExecutionPlane[Execution Plane]
    FA[FastAPI RAG Service]
    CH[(ChromaDB)]
    OLL[Ollama / Local LLM]
  end

  subgraph DataPlane[Data Plane]
    S3[(LocalStack S3)]
  end

  subgraph AutomationPlane[Automation]
    N8N[n8n Workflows]
  end

  UI -->|JWT auth, agent/document ops| DJ
  DJ --> SQL
  DJ -->|server-side upload path + metadata| S3
  UI -->|X-Agent-Key query calls| FA
  FA -->|validate API key| DJ
  FA -->|semantic retrieval| CH
  FA -->|grounded generation| OLL
  N8N -->|webhooks/schedules| DJ
  N8N -->|runtime tasks| FA
```

## Tech Stack

- Frontend: React 19, Vite, Axios, React Router
- Control plane: Django 6, Django REST Framework, SimpleJWT
- Execution plane: FastAPI, Uvicorn
- Embeddings: `sentence-transformers/all-MiniLM-L6-v2`
- Vector store: ChromaDB (persistent local collections)
- LLM runtime: Ollama (default model `llama3.2`)
- Object storage: LocalStack S3
- Automation: n8n
- Containers: Docker Compose

## Why Django + FastAPI Split Exists

- **Different scaling profiles**: governance/auth APIs and query inference traffic scale differently.
- **Clear trust boundary**: FastAPI validates agent API keys via Django (`/api/agents/validate-api-key/`) before runtime execution.
- **Lower coupling**: admin/auth/policy logic does not block or bloat inference paths.
- **Operational clarity**: each service has a single purpose and can be evolved independently.

## Why Agent Isolation Exists

Agent isolation is a first-class security model:
- Per-agent API keys for runtime access (machine identity, easy rotation).
- Ownership-scoped CRUD in Django (users operate only on their own agents/documents).
- Per-agent vector collections in Chroma (`agent-<id>` naming).
- Per-agent storage boundaries in S3 (bucket-per-agent by default, prefix-mode optional).
- Query and rebuild audit logs for traceability.

This minimizes blast radius and prevents cross-agent data contamination.

## How RAG Works

1. User uploads document to Django (`/api/documents/`) with JWT auth.
2. Django validates ownership, stores file in LocalStack S3, records metadata, and queues processing.
3. Processor pipeline downloads file, extracts text (TXT/PDF), normalizes, chunks, and embeds.
4. Embeddings are written to agent-scoped Chroma collections.
5. Query request hits FastAPI (`/api/v1/query`) with `X-Agent-Key`.
6. FastAPI middleware validates key with Django and receives agent context.
7. FastAPI embeds the query, performs cosine similarity search in Chroma, builds a grounded prompt, and calls Ollama.
8. Response includes answer + retrieval context + latency details.

## How Automation Works

n8n handles repeatable operational jobs (especially embedding refresh and scheduled sync patterns):
- Trigger sources: schedules, webhooks, or control-plane events.
- n8n calls Django webhook endpoints (for example embedding rebuild webhook).
- Rebuild operations support idempotency keys and audit logs to prevent duplicate expensive work.
- n8n can call FastAPI runtime endpoints for execution tasks when needed.

Why this is modular:
- Workflow logic is externalized from app code.
- Retry, branching, and monitoring are handled in the automation plane.
- Control and execution services stay focused on their core contracts.

## Local Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- Docker + Docker Compose
- Ollama running locally (`http://127.0.0.1:11434`)

### 1) Start infrastructure

From repo root:

```bash
docker compose up -d localstack n8n
```

Optional checks:
- LocalStack: `http://localhost:4566/_localstack/health`
- n8n UI: `http://localhost:5678`

### 2) Start control plane (Django)

```bash
cd control-plane
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

### 3) Start RAG service (FastAPI)

Open a second terminal:

```bash
cd rag-service
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install --upgrade --force-reinstall "sentence-transformers>=3.0,<4.0" "huggingface-hub>=0.34,<1.0"
export AUTORAG_CHROMA_PATH=../chroma_data
export DOCUMENT_EMBEDDING_LOCAL_ONLY=false
uvicorn rag_service.main:app --reload --host 0.0.0.0 --port 8001
```

### 4) Start frontend (React)

Open a third terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend: `http://localhost:5173`

### Dependency troubleshooting (common)

If chat returns:
`Query embedding dependencies are unavailable...`

Run in `rag-service` virtualenv:

```bash
pip install --upgrade --force-reinstall "sentence-transformers>=3.0,<4.0" "huggingface-hub>=0.34,<1.0"
```

Then restart FastAPI.

## Demo Instructions

### Option A: Quick seeded demo (recommended)

1. Seed reproducible data:

```bash
cd control-plane
source .venv/bin/activate
python manage.py seed_demo_data --reset
```

This creates:
- `demo_operator` user (default password `DemoPass123!`)
- demo agents and documents
- embedded vectors and query history
- fresh agent API keys printed to terminal

2. Login in UI: `http://localhost:5173`
3. Open chat/query screens and run questions against a seeded agent.

### Option B: Manual end-to-end

1. Sign up/login from UI (or call `/api/auth/signup/`, `/api/auth/login/`).
2. Create an agent in the dashboard.
3. Generate agent API key (`POST /api/agents/{id}/generate-api-key/`).
4. Upload a TXT/PDF document to `/api/documents/`.
5. Wait for processing/embedding completion.
6. Query FastAPI:

```bash
curl -X POST http://127.0.0.1:8001/api/v1/query \
  -H "Content-Type: application/json" \
  -H "X-Agent-Key: <agent_api_key>" \
  -d '{"query":"What does this document say?", "top_k": 5}'
```

## Repository Structure

- `frontend/`: React dashboard
- `control-plane/`: Django APIs for auth, agent lifecycle, ingestion, audit, metrics
- `rag-service/`: FastAPI retrieval + generation service
- `automation/workflows/`: n8n workflow definitions
- `docs/`: architecture and infrastructure notes
- `docker-compose.yml`: LocalStack + n8n runtime

## What This Demonstrates

- Service decomposition between governance and inference planes.
- Secure, scoped runtime auth (`JWT` for users, `X-Agent-Key` for agents).
- End-to-end RAG lifecycle with local vector search and local LLM generation.
- Automation-ready operations with idempotent rebuild patterns.
- Practical production-minded design while remaining fully local for fast iteration.
