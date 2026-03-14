# Week 3 Day 1: Document Ingestion

## What Changed
- Documents now move through `uploaded`, `processing`, `embedded`, and `failed` states.
- Upload only persists the file to LocalStack S3 and records metadata in Django.
- A new processing step downloads the object from S3, extracts text from `txt` and `pdf`, and normalizes whitespace before later chunking and embedding.

## API Flow
1. `POST /api/documents/`
   Stores metadata and S3 location with status `uploaded`.
2. `POST /api/documents/{document_id}/process/`
   Downloads the file from S3, extracts text, normalizes it, stores the cleaned text, and moves the document into `processing`.

## Why Clean Text Extraction Matters Before Chunking
- Chunking bad text creates bad embeddings. If headers, page breaks, or broken OCR artifacts remain in the text, retrieval quality drops immediately.
- Normalized whitespace makes chunk boundaries more stable, which helps semantic search return cleaner context windows.
- LLM grounding depends on readable source text. If extraction is noisy, the model gets noisy context and produces weaker answers.

## Common Parsing Problems In RAG Systems
- PDF text can be out of reading order, especially in multi-column layouts.
- Headers, footers, and page numbers often repeat and pollute retrieval results.
- OCR'd documents can contain merged words, random line breaks, or invisible characters.
- Mixed encodings in text files can silently drop or corrupt content unless decoding is handled defensively.

## Why Ingestion Pipelines Must Track Document States
- State transitions make failures visible. Without explicit statuses, operators cannot tell whether a document is waiting, processing, retrievable, or broken.
- Ingestion is multi-step by nature. Upload, extraction, chunking, embedding, and indexing rarely fail in the same way, so one boolean is not enough.
- Retry behavior depends on state. A failed extraction should be retried differently from a document that is uploaded but not yet embedded.
