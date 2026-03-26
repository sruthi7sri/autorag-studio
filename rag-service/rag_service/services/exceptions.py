from __future__ import annotations


class RagServiceError(Exception):
    """Base class for errors that should return structured API responses."""

    def __init__(self, message: str, *, status_code: int = 500, code: str = "rag_service_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class EmbeddingDependencyError(RagServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            status_code=503,
            code="embedding_dependency_error",
        )


class EmbeddingModelError(RagServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            status_code=503,
            code="embedding_model_error",
        )


class VectorStoreError(RagServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            status_code=503,
            code="vector_store_error",
        )


class LocalLLMConnectionError(RagServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            status_code=503,
            code="local_llm_connection_error",
        )


class LocalLLMResponseError(RagServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            status_code=502,
            code="local_llm_response_error",
        )
