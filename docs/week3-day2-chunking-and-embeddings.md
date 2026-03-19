# Week 3 Day 2: Chunking and Embedding Utilities

## What Changed
- Document ingestion now chunks normalized text into overlapping retrieval windows before embedding.
- Chunking targets roughly 500 tokens with about 100 tokens of overlap.
- Embeddings are generated with a local `SentenceTransformer` model and returned alongside chunk metadata.
- Document records now keep chunk and embedding metadata so operators can see whether a document is retrieval-ready.

## Chunking Strategy
- Preserve semantic boundaries first. The chunker prefers paragraphs, then sentences, and only falls back to token windows when a single sentence is too large.
- Target about 500 tokens per chunk. Smaller chunks can lose context, while larger chunks often dilute retrieval matches with unrelated material.
- Keep about 100 tokens of overlap. Overlap protects ideas that straddle chunk boundaries so the retriever does not miss context split across two windows.

## Why Chunk Size Impacts Retrieval Quality
- Chunks that are too small can miss the surrounding explanation that makes a passage useful.
- Chunks that are too large often mix multiple topics, which lowers similarity precision and makes ranking noisier.
- A consistent chunk size produces more stable embeddings, which makes nearest-neighbor retrieval behave more predictably.

## Why Chunk Overlap Matters
- Important facts often land near the edge of a chunk. Overlap reduces the chance that retrieval sees only half of the idea.
- Overlap gives downstream answer generation smoother context windows, especially for multi-sentence explanations.
- The tradeoff is extra storage and duplicate vectors, so overlap should stay deliberate rather than excessive.

## Local Embedding Model Workflow
- Default model: `sentence-transformers/all-MiniLM-L6-v2`
- Override with `DOCUMENT_EMBEDDING_MODEL`
- By default, the service expects the model to be present locally and loads it with `local_files_only=True`
- Set `DOCUMENT_EMBEDDING_LOCAL_ONLY=false` if you intentionally want Hugging Face downloads in a less restricted environment

## Process Response Shape
The document processing response now includes:
- chunk count
- chunk metadata (`chunk_index`, token count, overlap, source unit range)
- embedding count
- embedding model name and vector dimension
- embeddings with metadata for each chunk
