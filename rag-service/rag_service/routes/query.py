from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from rag_service.services.query_service import QueryService

router = APIRouter(tags=["query"])
service = QueryService()


class QueryRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)


@router.post("/query", summary="Agent Query Endpoint")
def query_agent(payload: QueryRequest, request: Request) -> dict:
    agent = getattr(request.state, "agent", {})
    result = service.execute(payload.query, agent_context=agent, top_k=payload.top_k)

    return {
        "agent": {
            "id": agent.get("agent_id"),
            "name": agent.get("agent_name"),
        },
        "result": result,
    }
