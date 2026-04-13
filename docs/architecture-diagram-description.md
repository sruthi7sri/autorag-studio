# AutoRAG Studio Architecture Diagram Description

## Components

- **React frontend (Vite)**: Operator UI for signup/login, agent management, uploads, chat/query, history, and metrics.
- **Django control plane (DRF)**: Source of truth for users, agents, API-key issuance/validation, document metadata, ownership checks, query logs, feedback, and rebuild audit logs.
- **FastAPI RAG service**: Runtime query engine that performs retrieval and LLM generation under agent-scoped credentials.
- **LocalStack S3**: Local object-storage layer for uploaded documents, using server-derived bucket/key paths.
- **ChromaDB**: Persistent vector store holding per-agent chunk embeddings.
- **Ollama / local LLM**: Local generation runtime used after retrieval to produce grounded responses.
- **n8n automation**: Workflow orchestrator for scheduled/event-driven operations such as embedding rebuilds and refresh jobs.

## Data Flow

1. **User auth and control actions**
   - React sends JWT auth requests to Django (`/api/auth/signup`, `/api/auth/login`).
   - Django issues tokens and enforces ownership for all control-plane endpoints.

2. **Agent and key lifecycle**
   - User creates/manages agents through Django.
   - Django generates per-agent API keys for runtime usage.

3. **Document ingestion path**
   - React uploads documents to Django (`/api/documents/`) with JWT.
   - Django validates `agent_id` ownership and computes metadata/hash.
   - Django writes files to LocalStack S3 using server-derived storage paths.
   - Django processes content (extract text, chunk, embed) and writes vectors to agent-specific Chroma collections.

4. **Runtime query path**
   - React (or client) calls FastAPI query endpoint with `X-Agent-Key`.
   - FastAPI middleware validates the key against Django (`/api/agents/validate-api-key/`).
   - FastAPI embeds the query, retrieves top-k chunks from Chroma, builds a grounded prompt, and calls Ollama.
   - FastAPI returns answer + retrieval metadata/latency; Django can also log query outcomes through control-plane paths.

5. **Automation path**
   - n8n triggers workflows from schedules/webhooks/events.
   - n8n calls Django automation endpoints (for example rebuild webhooks) with signature/key-based controls.
   - Django runs idempotent embedding rebuild operations and updates audit logs.
   - n8n can call FastAPI execution endpoints for runtime automation steps.

## Why This Architecture Is Modular

- **Separation of concerns**: UI, governance, runtime inference, storage, vector retrieval, and orchestration are isolated.
- **Independent scaling**: control-plane APIs and query execution can scale based on different traffic patterns.
- **Replaceable infrastructure**: LocalStack S3 can be swapped for AWS S3; Ollama can be swapped for another model backend; Chroma can be replaced with another vector DB with minimal contract changes.
- **Security boundaries**: user JWTs stay in control plane, while runtime calls use narrow per-agent API keys.
- **Operational resilience**: automation logic in n8n prevents hardcoding workflow behavior in app services and supports retries/idempotency patterns.
