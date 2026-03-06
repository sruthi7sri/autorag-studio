from fastapi import APIRouter, Request
from pydantic import BaseModel

from rag_service.services.query_service import QueryService

router = APIRouter(tags=["query"])
service = QueryService()


class QueryRequest(BaseModel):
    query: str


@router.post("/query", summary="Agent Query Endpoint")
def query_agent(payload: QueryRequest, request: Request) -> dict:
    result = service.execute(payload.query)
    agent = getattr(request.state, "agent", {})

    return {
        "agent": {
            "id": agent.get("agent_id"),
            "name": agent.get("agent_name"),
        },
        "result": result,
    }
