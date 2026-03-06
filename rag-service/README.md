# rag_service

FastAPI execution service for AutoRAG workloads.

## What Is Implemented
- FastAPI app package: `rag_service`
- Health endpoint: `GET /api/v1/health`
- Query endpoint: `POST /api/v1/query` (API-key protected)
- Folder structure for `routes`, `services`, `utils`
- Placeholder service layer only (no AI/RAG logic yet)
- OpenAPI + Swagger UI enabled
- API-key middleware that validates agent keys against Django control-plane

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

## API-Key Middleware Configuration
- `CONTROL_PLANE_VALIDATE_URL` (default: `http://127.0.0.1:8001/api/agents/validate-api-key/`)
- `AGENT_API_KEY_HEADER` (default: `X-Agent-Key`)

## Query Auth Test
1. Generate an agent API key from Django control-plane (`/api/agents/{id}/generate-api-key/`).
2. Call the FastAPI query endpoint:
   ```bash
   curl -X POST http://127.0.0.1:8001/api/v1/query \
     -H "Content-Type: application/json" \
     -H "X-Agent-Key: <agent_api_key>" \
     -d '{"query":"hello"}'
   ```
3. Invalid/missing key returns `401`.

## Why FastAPI Over Django For RAG Workloads
- RAG execution is I/O heavy and async by nature (LLM calls, vector DB calls, retrieval fan-out). FastAPI's async-first model fits this directly.
- RAG services are usually stateless compute APIs; FastAPI gives a lean request pipeline with less framework overhead.
- Decoupling execution from Django control-plane auth/admin avoids coupling scaling profiles (auth/admin traffic should not scale with embeddings/query execution).

## Why Execution Services Must Not Trust User JWTs
- User JWTs represent human identity and control-plane privileges, not machine runtime permissions.
- Execution planes need narrow, revocable credentials tied to one agent to reduce blast radius.
- API keys let you isolate runtime access per agent, rotate compromised credentials quickly, and prevent leaked user tokens from being used for backend inference traffic.

## How OpenAPI Helps Frontend-Backend Coordination
- Swagger UI gives frontend and QA a live, testable contract without waiting for hand-written docs.
- The OpenAPI schema is machine-readable, so teams can generate typed clients and catch contract drift early.
- Request/response models are explicit, reducing integration ambiguity and shortening debug cycles.
