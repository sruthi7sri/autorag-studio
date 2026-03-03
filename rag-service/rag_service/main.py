from fastapi import FastAPI

from rag_service.routes.health import router as health_router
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
        }
    ],
)

app.include_router(health_router, prefix=settings.api_prefix)


@app.get("/", tags=["health"], summary="Service Root")
def root() -> dict[str, str]:
    return {
        "service": settings.service_name,
        "status": "ok",
        "docs": "/docs",
    }

