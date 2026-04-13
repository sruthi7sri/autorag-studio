from __future__ import annotations

import os

from rag_service.services.exceptions import EmbeddingDependencyError, EmbeddingModelError


DEFAULT_EMBEDDING_MODEL = os.getenv(
    "DOCUMENT_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2",
)
DEFAULT_LOCAL_FILES_ONLY = os.getenv("DOCUMENT_EMBEDDING_LOCAL_ONLY", "true").lower() not in {
    "0",
    "false",
    "no",
}


class QueryEmbeddingService:
    """Embed user queries into the same vector space as stored document chunks."""

    def __init__(
        self,
        model_name: str | None = None,
        local_files_only: bool = DEFAULT_LOCAL_FILES_ONLY,
        model: object | None = None,
    ) -> None:
        self.model_name = model_name or DEFAULT_EMBEDDING_MODEL
        self.local_files_only = local_files_only
        self._model = model

    def embed_query(self, text: str) -> list[float]:
        model = self._load_model()
        raw_vector = model.encode(
            text,
            convert_to_numpy=False,
            show_progress_bar=False,
        )
        vector = raw_vector.tolist() if hasattr(raw_vector, "tolist") else list(raw_vector)
        return [float(value) for value in vector]

    def _load_model(self):
        if self._model is not None:
            return self._model

        try:
            from sentence_transformers import SentenceTransformer
        except Exception as exc:  # pragma: no cover - dependency is environment specific
            raise EmbeddingDependencyError(
                "Query embedding dependencies are unavailable. "
                "Install compatible packages with: "
                "pip install --upgrade --force-reinstall "
                "'sentence-transformers>=3.0,<4.0' 'huggingface-hub>=0.34,<1.0'."
            ) from exc

        try:
            try:
                self._model = SentenceTransformer(
                    self.model_name,
                    local_files_only=self.local_files_only,
                )
            except TypeError as exc:
                # Compatibility fallback for sentence-transformers versions
                # where local_files_only is not accepted in __init__.
                if "local_files_only" not in str(exc):
                    raise
                self._model = SentenceTransformer(self.model_name)
        except Exception as exc:  # pragma: no cover - dependency is environment specific
            raise EmbeddingModelError(
                f"Unable to load embedding model '{self.model_name}': {exc}"
            ) from exc

        return self._model
