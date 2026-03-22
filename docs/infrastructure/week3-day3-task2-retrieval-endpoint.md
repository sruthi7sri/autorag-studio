# Week 3 Day 3 - Task 2: Retrieval Testing Endpoint (No LLM)

## Task summary
Add a FastAPI endpoint that:
- accepts a query
- returns top retrieved document chunks
- does NOT call an LLM yet

## What was implemented

### 1) Retrieval-only endpoint
- Added `POST /api/v1/retrieve` in `rag-service/rag_service/routes/query.py`.
- Request payload:
  - `query: str`
  - `top_k: int` (1..20)
- Response shape includes:
  - `mode: "retrieval_only"`
  - `llm_called: false`
  - `agent` context (`id`, `name`)
  - `result` with retrieval metadata and retrieved chunks

### 2) Backward compatibility
- Kept `POST /api/v1/query` and mapped it to same retrieval-only behavior.
- This avoids breaking existing clients while we are still pre-LLM.

### 3) Middleware protection
- Updated API-key middleware to protect both:
  - `/api/v1/query`
  - `/api/v1/retrieve`
- Ensures retrieval endpoint enforces the same agent API-key boundary.

### 4) Embedding loader compatibility fix
- Updated query embedding model loader with a compatibility fallback for SentenceTransformer versions that do not accept `local_files_only` in constructor.
- Prevents runtime failure across different local `sentence-transformers` versions.

### 5) Tests
- Added endpoint-level retrieval-only test in:
  - `rag-service/rag_service/tests/test_query_service.py`
- Validates:
  - status 200
  - `mode == retrieval_only`
  - `llm_called == false`
  - retrieved chunk payload shape
- Current rag-service tests pass.

## Why retrieval should be tested independently before generation
- **Isolation of failure domains:** if answer quality is poor, we can first verify retrieval correctness before involving prompt/model behavior.
- **Deterministic debugging:** retrieval outputs are inspectable chunk data; generation adds stochastic variation.
- **Faster iteration loop:** retrieval tuning (chunking, embeddings, top-k, similarity) can be improved without paying LLM latency/cost.
- **Safer rollout:** we confirm data access boundaries and tenant isolation before enabling text generation.
- **Trust and observability:** returning retrieved sources early gives transparent evidence of what context the system uses.

## Manual validation checklist (completed)
1. Login and obtain JWT from control-plane.
2. Generate agent API key.
3. Upload a fresh test document.
4. Process document to embeddings/vector store.
5. Call `POST /api/v1/retrieve` with valid API key.
6. Verify response contains:
   - `mode: retrieval_only`
   - `llm_called: false`
   - non-empty `retrieved_chunks`
7. Negative checks:
   - missing key -> 401
   - invalid key -> 401
   - invalid `top_k` -> 422

## Problems encountered and solutions

### Problem 1: Syntax error in control-plane (`<<<<<<< HEAD`)
- **Cause:** unfinished cherry-pick left merge markers.
- **Fix:** aborted incomplete cherry-pick and restored valid files.

### Problem 2: Login/token endpoint mismatch
- **Cause:** used `/api/token/`.
- **Fix:** project uses `/api/auth/login/` and `/api/auth/refresh/`.

### Problem 3: Token invalid/expired during manual tests
- **Cause:** short-lived access token.
- **Fix:** refresh/login and immediately run protected calls.

### Problem 4: S3 processing failures (connect/404)
- **Cause:** LocalStack stopped or stale document object key.
- **Fix:** start LocalStack and upload fresh test file, then process new doc id.

### Problem 5: Embedding dependency errors
- **Cause:** missing libs in control-plane venv.
- **Fix:** installed `sentence-transformers` and restarted Django process.

### Problem 6: Chroma dependency errors
- **Cause:** missing `chromadb` in control-plane venv.
- **Fix:** installed `chromadb` and restarted services.

### Problem 7: Chroma retrieval compatibility/path error
- **Cause:** local Chroma storage mismatch across services/runtime.
- **Fix:** set shared `AUTORAG_CHROMA_PATH`, aligned runtime, rebuilt local data, re-uploaded/reprocessed doc.

### Problem 8: Retrieval endpoint initially not receiving agent context
- **Cause:** middleware was only matching `/query` path.
- **Fix:** expanded middleware protected prefixes to include `/retrieve`.

## Final result
Week 3 Day 3 Task 2 is complete:
- retrieval-only API endpoint implemented
- authenticated and validated
- manual and automated tests passing for endpoint behavior
- no LLM invocation in retrieval stage
