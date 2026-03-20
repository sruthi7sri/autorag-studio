# Week 3 Day 3: Vector Database Integration and Retrieval

## What Changed
- Replaced the temporary JSONL embedding sink with a ChromaDB-backed vector store for document ingestion.
- Embeddings are persisted locally under a shared Chroma path so both Django ingestion and FastAPI retrieval can access the same vectors.
- Each agent now gets its own Chroma collection, which keeps retrieval isolated by agent boundary.
- FastAPI query execution now embeds user queries, performs similarity search, and returns matching chunk text with metadata.

## ChromaDB Integration
- Collection per agent: `agent-<agent_id>`
- Inserted per-chunk embeddings with metadata:
  - `agent_id`
  - `document_id`
  - `chunk_index`
  - `chunk_text`
  - token and source-span metadata for debugging
- Persistence is local via Chroma's persistent client so the index survives service restarts.

## Why vector databases are required for semantic search
- Semantic search finds nearby meanings in embedding space, which is a nearest-neighbor problem rather than a simple SQL equality lookup.
- Vector databases index high-dimensional embeddings efficiently, so retrieval stays fast as chunk counts grow.
- They also preserve document metadata alongside vectors, which makes source attribution and filtering practical.

## Retrieval Function
- Convert the user query into an embedding with the same sentence-transformer model used for document chunks.
- Search the authenticated agent's collection for the top-k closest chunks.
- Return chunk text plus metadata such as document ID, chunk index, score, and raw distance.

## Why cosine similarity works for embedding search
- Embedding models primarily encode meaning in vector direction, not absolute vector size.
- Cosine similarity compares angle between vectors, which is a strong signal for semantic relatedness.
- Using cosine distance in Chroma keeps ranking intuitive: lower distance means the query and chunk point in more similar semantic directions.
