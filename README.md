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

## Security Model (Recruiter-Focused)
This platform separates identities, data paths, and runtime permissions so security scales with the system.

### Authentication layers
- **JWT for users (control plane):** human operators authenticate to Django APIs for agent lifecycle actions (create/update/list/upload).
- **API keys for agents (execution plane):** machine-to-machine query traffic uses per-agent API keys instead of user JWTs.
- **Boundary enforcement:** FastAPI validates API keys with Django before any execution step, so runtime trust comes from one policy source.

### Agent isolation
- **Ownership scoped APIs:** users can only view/modify agents they own.
- **Per-agent credentials:** each agent has an independently rotatable API key.
- **Scoped runtime context:** query execution receives validated agent metadata (visibility/safety scope) from control plane.

### Storage security
- **Per-agent isolation pattern:** documents are stored under agent-specific storage boundaries (bucket/prefix strategy).
- **Server-side ownership checks:** upload endpoints verify the authenticated user owns the target agent.
- **No cross-agent document access:** read paths are filtered to owner and agent scope.

### Auditability
- **Query logs:** each query records agent, query text, timestamp, latency, and trace ID.
- **Operational transparency:** frontend query history shows recent runs and statuses.
- **Defensible posture:** the system can explain who did what, on which agent, and when.

## Self-Assessment (Week 2 Day 5)
- **Why JWT for users?** JWTs are stateless and scalable for API-first user authentication across frontend and control-plane services.
- **Why API keys for agents?** Agents are machine identities, not human sessions; per-agent keys enable tighter runtime scope and fast rotation.
- **Why isolate storage?** Storage isolation prevents cross-tenant/agent data leaks, which are the highest-impact failure mode in internal AI systems.
- **Why log every query?** Query logs provide traceability, incident response evidence, debugging context, and legal/compliance audit trails.

## Repo Structure
- `control-plane/`: Django backend (control plane)
- `rag-service/`: FastAPI RAG execution service
- `frontend/`: React UI
- `automation/`: n8n workflows
- `docs/`: architecture notes and decisions

## Status
Under active development.
