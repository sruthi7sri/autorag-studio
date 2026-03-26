import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from rag_service.middleware.api_key_auth import AgentAPIKeyMiddleware
from rag_service.routes.health import router as health_router
from rag_service.routes.query import router as query_router
from rag_service.services.exceptions import RagServiceError
from rag_service.utils.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_allowed_origins) or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(AgentAPIKeyMiddleware)
app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(query_router, prefix=settings.api_prefix)


@app.exception_handler(RagServiceError)
async def handle_rag_service_error(request: Request, exc: RagServiceError) -> JSONResponse:
    logger.warning("RAG service error on %s: %s", request.url.path, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "code": exc.code,
        },
    )


@app.get("/", tags=["health"], summary="Service Root")
def root() -> dict[str, str]:
    return {
        "service": settings.service_name,
        "status": "ok",
        "docs": "/docs",
    }
