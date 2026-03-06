from fastapi import FastAPI

from rag_service.middleware.api_key_auth import AgentAPIKeyMiddleware
from rag_service.routes.health import router as health_router
from rag_service.routes.query import router as query_router
from rag_service.utils.config import get_settings

settings = get_settings()

app = FastAPI(
    title="AutoRAG Execution Service",
    version="0.1.0",
    description=(
        "Async execution service for RAG workloads. "
        "Current scope provides service health and API contract only."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    openapi_tags=[
        {
            "name": "health",
            "description": "Service liveness and readiness endpoints.",
        },
        {
            "name": "query",
            "description": "Agent query endpoints protected by API key middleware.",
        },
    ],
)

app.add_middleware(AgentAPIKeyMiddleware)
app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(query_router, prefix=settings.api_prefix)


@app.get("/", tags=["health"], summary="Service Root")
def root() -> dict[str, str]:
    return {
        "service": settings.service_name,
        "status": "ok",
        "docs": "/docs",
    }
