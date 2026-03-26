import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    service_name: str = "rag_service"
    service_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    environment: str = os.getenv("RAG_ENV", "development")
    control_plane_validate_url: str = os.getenv(
        "CONTROL_PLANE_VALIDATE_URL",
        "http://127.0.0.1:8000/api/agents/validate-api-key/",
    )
    api_key_header: str = os.getenv("AGENT_API_KEY_HEADER", "X-Agent-Key")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    ollama_temperature: float = float(os.getenv("OLLAMA_TEMPERATURE", "0.2"))
    cors_allowed_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv(
            "RAG_CORS_ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )


def get_settings() -> Settings:
    return Settings()
