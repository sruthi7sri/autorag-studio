# Week 3 Day 2 - Embedding Storage Interface and Metadata Tracking

## Sruthi Task 1: Embedding Storage Interface

### Implemented
- Added a vector storage interface in `agents/services/vector_store.py`.
- Added `VectorStore` abstraction with `upsert_embeddings(agent_id, records)`.
- Added `LocalFileVectorStore` implementation that persists embeddings in per-agent indexes:
  - `BASE_DIR/vector_indexes/agent-<agent_id>/embeddings.jsonl`
- Each persisted record includes embedding vector + chunk metadata.

### Why vector storage must be agent-isolated
- Prevents cross-agent retrieval leakage and accidental data mixing.
- Mirrors enterprise multi-tenant isolation boundaries.
- Keeps index maintenance, deletion, and audits scoped by agent identity.

## Sruthi Task 2: Metadata Tracking

### Implemented
- Added `ChunkEmbeddingRecord` schema with required fields:
  - `agent_id`
  - `document_id`
  - `chunk_text`
  - `chunk_index`
- Also stores retrieval-debug metadata:
  - `token_count`, `overlap_tokens`, source span, model name, embedding dimension.
- Wired metadata persistence into `DocumentProcessor.process` after embedding generation.

### Why metadata enables explainable AI responses
- Makes it possible to trace which document/chunk supported an answer.
- Supports source attribution in UI and API responses.
- Improves debugging when retrieval quality is poor.
- Provides auditable evidence for compliance and incident analysis.

## End-of-day check mapping
- Documents become chunk embeddings: `DocumentProcessor` now chunks, embeds, and persists vectors.
- Metadata stored with embeddings: per-chunk agent/document/text/index metadata is persisted in vector index records.

