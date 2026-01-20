# AutoRAG Studio

AutoRAG Studio is a zero-cost, multi-agent RAG platform that allows teams to create, manage, and automate AI agents using local-first infrastructure.

## Architecture Overview
- Control Plane: Django + DRF
- RAG Execution: FastAPI
- Vector Store: ChromaDB
- LLM: Local (Ollama)
- Automation: n8n
- Cloud Training: LocalStack

## Repo Structure
- control-plane/: Django backend
- rag-service/: FastAPI RAG service
- frontend/: React UI
- automation/: n8n workflows
- docs/: Architecture & decisions

## Status
🚧 Under active development
