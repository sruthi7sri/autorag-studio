# rag_service

FastAPI execution service for AutoRAG workloads.

## What Is Implemented
- FastAPI app package: `rag_service`
- Health endpoint: `GET /api/v1/health`
- Folder structure for `routes`, `services`, `utils`
- Placeholder service layer only (no AI/RAG logic yet)
- OpenAPI + Swagger UI enabled

## Run Locally
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the server:
   ```bash
   uvicorn rag_service.main:app --reload --host 0.0.0.0 --port 8001
   ```
3. Open:
   - Swagger UI: `http://localhost:8001/docs`
   - OpenAPI JSON: `http://localhost:8001/openapi.json`
   - Health: `http://localhost:8001/api/v1/health`

## Why FastAPI Over Django For RAG Workloads
- RAG execution is I/O heavy and async by nature (LLM calls, vector DB calls, retrieval fan-out). FastAPI's async-first model fits this directly.
- RAG services are usually stateless compute APIs; FastAPI gives a lean request pipeline with less framework overhead.
- Decoupling execution from Django control-plane auth/admin avoids coupling scaling profiles (auth/admin traffic should not scale with embeddings/query execution).

## How OpenAPI Helps Frontend-Backend Coordination
- Swagger UI gives frontend and QA a live, testable contract without waiting for hand-written docs.
- The OpenAPI schema is machine-readable, so teams can generate typed clients and catch contract drift early.
- Request/response models are explicit, reducing integration ambiguity and shortening debug cycles.

