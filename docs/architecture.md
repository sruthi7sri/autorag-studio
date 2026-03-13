# AutoRAG Studio Architecture

## System Diagram (Mermaid)
```mermaid
flowchart LR
    subgraph CP[Control Plane]
      UI[React Dashboard]
      DJ[Django + DRF]
      DB[(PostgreSQL/SQLite Metadata)]
      UI -->|JWT login, agent CRUD, docs| DJ
      DJ --> DB
    end

    subgraph EP[Execution Plane]
      FA[FastAPI RAG Service]
      VS[(Vector Store)]
      LLM[LLM Runtime]
    end

    subgraph DP[Data Plane]
      S3[(S3 / LocalStack)]
    end

    subgraph AP[Automation Plane]
      N8N[n8n Workflows]
    end

    DJ -->|validate X-Agent-Key| FA
    FA -->|retrieve context| VS
    FA -->|inference| LLM
    DJ -->|secure uploads| S3
    N8N -->|trigger ingestion/jobs| DJ
    N8N -->|call execution tasks| FA
```

## Control Plane vs Execution Plane
- Control Plane (`Django`) handles identity, policy, ownership, lifecycle, and audit.
- Execution Plane (`FastAPI`) handles query execution and model runtime calls.
- Separation avoids coupling slow governance logic with low-latency inference paths.

## Data Flow
1. Operator logs in via JWT and creates an agent in Django.
2. Operator uploads documents; Django verifies ownership and stores files in S3/LocalStack.
3. Query requests to FastAPI require `X-Agent-Key`.
4. FastAPI validates key with Django and receives agent metadata.
5. FastAPI executes retrieval/inference and returns response.

## Automation Flow
1. n8n receives triggers (upload complete, schedule, webhook).
2. n8n calls control-plane endpoints to orchestrate jobs and state transitions.
3. n8n calls execution-plane tasks when processing or reindex is needed.
4. Results/status flow back to control-plane logs and UI.

## Why This Architecture Scales
- Independent scaling of governance APIs vs inference APIs.
- Clear trust boundary: execution trusts control-plane validation.
- Agent-level isolation of keys, storage, and logs.
- Replaceable components (vector DB, LLM provider, storage backend) without rewriting the entire platform.

