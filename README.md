# AutoRAG Studio

AutoRAG Studio is an internal AI platform that helps teams build, operate, and scale multi‑agent RAG systems with strong governance and observability. It solves the gap between fast prototype demos and production‑ready AI: defining agents, managing data ingestion, and ensuring safe, traceable retrieval before model inference.

## What Problem It Solves
- **Operational chaos in AI systems:** teams struggle to manage many agents, tools, and data sources without a central control plane.
- **Unclear accountability:** without audit trails and consistent contracts, it is hard to debug failures or enforce policy.
- **Expensive iteration:** running everything in cloud environments from day one slows down learning and inflates costs.

AutoRAG Studio provides a structured control plane and an execution plane so teams can iterate safely, then scale when ready.

## Architecture (High Level)
- **Control Plane (Django + DRF)**  
  Manages agents, policies, document metadata, audit logs, and API contracts.
- **Execution Plane (FastAPI RAG Service)**  
  Handles retrieval, reranking, and LLM inference at runtime.
- **Data Plane**  
  - Vector DB: Chroma  
  - Object Storage: LocalStack S3 (mirrors AWS S3 patterns)
- **Automation**  
  n8n orchestrates ingestion, scheduled workflows, and internal triggers.
- **Frontend**  
  React dashboard for operators to create agents, monitor ingestion, and review system health.

## Tech Stack
- **Backend (Control Plane):** Django, Django REST Framework
- **Runtime (Execution Plane):** FastAPI
- **Frontend:** React (Vite), Tailwind, Axios
- **Vector Store:** Chroma
- **Automation:** n8n
- **Cloud Emulation:** LocalStack
- **LLM Runtime:** Local‑first (Ollama‑compatible)

## Why These Decisions
- **Django + DRF for Control Plane:** mature auth patterns, strong admin tools, and a clear data model for governance.
- **FastAPI for Execution Plane:** high throughput and low latency for inference paths.
- **LocalStack for Storage:** AWS‑like workflows without cloud cost; aligns local dev with production patterns.
- **Chroma for Vector Search:** simple, fast, and local‑first for early‑stage experimentation.
- **n8n for Automation:** visual orchestration and integration without custom glue code.
- **React + Tailwind:** rapid internal UI delivery with flexible, maintainable styling.

## Repo Structure
- `control-plane/`: Django backend (control plane)
- `rag-service/`: FastAPI RAG execution service
- `frontend/`: React UI
- `automation/`: n8n workflows
- `docs/`: architecture notes and decisions

## Status
Under active development.
