# rag_service

FastAPI execution service for AutoRAG workloads.

## What Is Implemented
- FastAPI app package: `rag_service`
- Health endpoint: `GET /api/v1/health`
- Query endpoint: `POST /api/v1/query` (API-key protected)
- Folder structure for `routes`, `services`, `utils`
- Semantic retrieval pipeline using local embeddings + ChromaDB
- Query embedding generation with `sentence-transformers/all-MiniLM-L6-v2`
- Cosine similarity search over per-agent ChromaDB collections
- OpenAPI + Swagger UI enabled
- API-key middleware that validates agent keys against Django control-plane

## Run Locally
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   If your environment already has newer Hugging Face packages, force the compatible range:
   ```bash
   pip install --upgrade --force-reinstall "huggingface-hub>=0.34,<1.0"
   ```
2. Make sure control-plane ingestion and rag-service retrieval share the same Chroma path:
   ```bash
   export AUTORAG_CHROMA_PATH=../chroma_data
   ```
   On Windows PowerShell:
   ```powershell
   $env:AUTORAG_CHROMA_PATH = "..\\chroma_data"
   ```
3. Ensure the embedding model is available locally, or temporarily allow a first download:
   ```bash
   export DOCUMENT_EMBEDDING_LOCAL_ONLY=false
   ```
4. Start the server:
   ```bash
   uvicorn rag_service.main:app --reload --host 0.0.0.0 --port 8001
   ```
5. Open:
   - Swagger UI: `http://localhost:8001/docs`
   - OpenAPI JSON: `http://localhost:8001/openapi.json`
   - Health: `http://localhost:8001/api/v1/health`

## API-Key Middleware Configuration
- `CONTROL_PLANE_VALIDATE_URL` (default: `http://127.0.0.1:8000/api/agents/validate-api-key/`)
- `AGENT_API_KEY_HEADER` (default: `X-Agent-Key`)

## Query Auth Test
1. Generate an agent API key from Django control-plane (`/api/agents/{id}/generate-api-key/`).
2. Call the FastAPI query endpoint:
   ```bash
   curl -X POST http://127.0.0.1:8001/api/v1/query \
     -H "Content-Type: application/json" \
     -H "X-Agent-Key: <agent_api_key>" \
     -d '{"query":"hello", "top_k": 3}'
   ```
3. Invalid/missing key returns `401`.

## Why vector databases are required for semantic search
- Semantic retrieval compares dense vectors, not exact keywords, so a database optimized for nearest-neighbor search is required.
- ChromaDB stores embeddings efficiently and avoids scanning every chunk in Python for each query.
- Per-agent collections keep retrieval isolated and make reindexing or cleanup operationally simple.

## Why cosine similarity works for embedding search
- Sentence-transformer embeddings encode meaning as vector direction, so angle matters more than raw magnitude.
- Cosine similarity measures directional alignment, which makes it a strong default for semantic matching.
- ChromaDB can index with cosine distance directly, giving consistent ranking behavior between stored chunks and query vectors.

## Common local setup failures
- If query embedding fails with a Hugging Face import error, reinstall dependencies in the rag-service venv and pin `huggingface-hub` below `1.0`.
- If retrieval fails with a Chroma collection/configuration error, remove the local `chroma_data` folder and re-process documents with both services on the same Chroma version.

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
