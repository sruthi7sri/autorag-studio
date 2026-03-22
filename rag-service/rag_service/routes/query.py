from fastapi import APIRouter, Request
from pydantic import BaseModel

from rag_service.services.query_service import QueryService

router = APIRouter(tags=["query"])
service = QueryService()


class RetrievalRequest(BaseModel):
    query: str


@router.post("/retrieve", summary="Retrieval Testing Endpoint (No LLM)")
def retrieve_chunks(payload: RetrievalRequest, request: Request) -> dict:
    agent = getattr(request.state, "agent", {})
    result = service.execute(payload.query, agent_context=agent)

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
    # Backward-compatible alias for retrieval-only query behavior.
    return retrieve_chunks(payload, request)
