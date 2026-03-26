# Week 3 Day 3 - Task 1: Agent-Level ChromaDB Isolation

## What was implemented
- Added a ChromaDB-backed vector store implementation in:
  - `control-plane/agents/services/vector_store.py`
- Added `ChromaVectorStore` with one collection per agent:
  - Collection name format: `agent_<agent_id_slug>`
- Updated document processing to use a configurable vector store backend:
  - `VECTOR_STORE_BACKEND=chromadb` uses ChromaDB
  - default remains local file storage for non-Chroma local runs

## Isolation rule
- Every agent writes to its own ChromaDB collection.
- No collection is shared across agents.
- Embeddings, metadata, and retrieval scope stay partitioned by agent identity.

## Why vector isolation prevents data leakage
- Retrieval only searches within the requesting agent's collection.
- This blocks accidental cross-agent chunk matches.
- Sensitive text from one agent cannot be returned to another agent through similarity search.

## How this mirrors enterprise multi-tenant design
- Multi-tenant systems isolate each tenant's data plane resources.
- Per-agent collections are the vector equivalent of per-tenant DB schemas or S3 prefixes.
- Operations become safer and clearer:
  - tenant-scoped backup/reindex/delete
  - tenant-scoped incident response
  - tenant-scoped compliance audits

## Verification
- Added a unit test that asserts different agents map to different Chroma collection names.
