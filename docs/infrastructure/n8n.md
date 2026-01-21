# n8n for AutoRAG Studio

## Why n8n is useful in AI systems
n8n is a workflow automation tool that makes it easy to connect AI services, APIs, and internal systems without writing glue code for every integration. In an AI system, that means you can:

- **Orchestrate multi-step pipelines** like document ingestion, embedding creation, and post-processing.
- **Integrate tools and services** (LLMs, vector stores, storage, notifications) in a visual, repeatable workflow.
- **Add human-in-the-loop steps** such as approvals, QA, or manual data fixes without rebuilding the application.

## How n8n differs from cron jobs
Cron jobs are time-based task schedulers. They are great for simple, single-step scripts but have limitations for complex automation. n8n differs because it:

- **Supports event-driven workflows** (webhooks, queues, API triggers), not just time-based schedules.
- **Manages multi-step logic** with branching, retries, and error handling out of the box.
- **Provides observability** via a UI for execution history, failures, and data passed between steps.
- **Connects services easily** through built-in nodes and credentials management.

## How n8n will later connect to Django and FastAPI
n8n will act as the automation layer between the control plane (Django) and the RAG execution service (FastAPI):

- **Django (control plane)** will trigger workflows through webhooks when users create agents, upload data, or schedule jobs.
- **FastAPI (RAG service)** will expose endpoints that n8n can call to run ingestion, embedding, and retrieval tasks.
- **Shared data** like job IDs or status updates can be posted back to Django from n8n once workflows complete.

## Docker Compose
Use the following `docker-compose.yml` at the repo root:

```yaml
version: "3.8"

services:
  n8n:
    image: n8nio/n8n:1.76.0
    container_name: autorag-n8n
    ports:
      - "5678:5678"
    environment:
      - N8N_HOST=localhost
      - N8N_PORT=5678
      - N8N_PROTOCOL=http
      - WEBHOOK_URL=http://localhost:5678/
      - GENERIC_TIMEZONE=UTC
    volumes:
      - "./n8n-data:/home/node/.n8n"
```

## Run n8n
1. Start n8n:
   ```bash
   docker compose up -d n8n
   ```

2. Open the UI at:
   ```
   http://localhost:5678
   ```
