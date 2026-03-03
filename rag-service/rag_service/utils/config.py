import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    service_name: str = "rag_service"
    service_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    environment: str = os.getenv("RAG_ENV", "development")


def get_settings() -> Settings:
    return Settings()

