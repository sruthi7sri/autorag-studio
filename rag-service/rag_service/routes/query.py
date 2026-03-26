from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from rag_service.services.rag_pipeline import RAGQueryService
from rag_service.services.query_service import QueryService

router = APIRouter(tags=["query"])
retrieval_service = QueryService()
rag_query_service = RAGQueryService(retrieval_service=retrieval_service)


class RetrievalRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)
    model: str | None = None


@router.post("/retrieve", summary="Retrieval Testing Endpoint (No LLM)")
def retrieve_chunks(payload: RetrievalRequest, request: Request) -> dict:
    agent = getattr(request.state, "agent", {})
    result = retrieval_service.execute(payload.query, agent_context=agent, top_k=payload.top_k)

    return {
        "mode": "retrieval_only",
        "llm_called": False,
        "agent": {
            "id": agent.get("agent_id"),
            "name": agent.get("agent_name"),
        },
        "result": result,
    }


@router.post("/query", summary="Agent Query Endpoint")
def query_agent(payload: RetrievalRequest, request: Request) -> dict:
    agent = getattr(request.state, "agent", {})
    result = rag_query_service.execute(
        query=payload.query,
        agent_context=agent,
        top_k=payload.top_k,
        model_name=payload.model,
    )

    return {
        "mode": "rag_generation",
        "llm_called": True,
        "agent": {
            "id": agent.get("agent_id"),
            "name": agent.get("agent_name"),
        },
        "result": result,
    }
