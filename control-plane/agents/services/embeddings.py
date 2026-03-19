from __future__ import annotations

from dataclasses import dataclass
import os

from rest_framework.exceptions import ValidationError

from .chunking import TextChunk

try:
    from sentence_transformers import SentenceTransformer
except Exception:  # pragma: no cover - dependency is optional in tests
    SentenceTransformer = None


DEFAULT_EMBEDDING_MODEL = os.getenv(
    "DOCUMENT_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2",
)
DEFAULT_LOCAL_FILES_ONLY = os.getenv("DOCUMENT_EMBEDDING_LOCAL_ONLY", "true").lower() not in {
    "0",
    "false",
    "no",
}


@dataclass(frozen=True)
class EmbeddingRecord:
    chunk_index: int
    text: str
    token_count: int
    overlap_tokens: int
    source_unit_start: int
    source_unit_end: int
    embedding: list[float]
    model_name: str
    dimension: int

    def to_dict(self, include_text: bool = True) -> dict[str, object]:
        payload = {
            "chunk_index": self.chunk_index,
            "token_count": self.token_count,
            "overlap_tokens": self.overlap_tokens,
            "source_unit_start": self.source_unit_start,
            "source_unit_end": self.source_unit_end,
            "embedding": self.embedding,
            "embedding_dimension": self.dimension,
            "model_name": self.model_name,
        }
        if include_text:
            payload["text"] = self.text
        return payload


class EmbeddingService:
    """Generate local embeddings for chunks using SentenceTransformers."""

    def __init__(
        self,
        model_name: str | None = None,
        local_files_only: bool = DEFAULT_LOCAL_FILES_ONLY,
        model: object | None = None,
    ) -> None:
        self.model_name = model_name or DEFAULT_EMBEDDING_MODEL
        self.local_files_only = local_files_only
        self._model = model

    def embed_chunks(self, chunks: list[TextChunk]) -> list[EmbeddingRecord]:
        if not chunks:
            return []

        model = self._load_model()
        raw_vectors = model.encode(
            [chunk.text for chunk in chunks],
            convert_to_numpy=False,
            show_progress_bar=False,
        )

        records: list[EmbeddingRecord] = []
        for chunk, raw_vector in zip(chunks, raw_vectors):
            vector = raw_vector.tolist() if hasattr(raw_vector, "tolist") else list(raw_vector)
            vector = [float(value) for value in vector]
            records.append(
                EmbeddingRecord(
                    chunk_index=chunk.index,
                    text=chunk.text,
                    token_count=chunk.token_count,
                    overlap_tokens=chunk.overlap_tokens,
                    source_unit_start=chunk.source_unit_start,
                    source_unit_end=chunk.source_unit_end,
                    embedding=vector,
                    model_name=self.model_name,
                    dimension=len(vector),
                )
            )

        return records

    def _load_model(self):
        if self._model is not None:
            return self._model

        if SentenceTransformer is None:
            raise ValidationError(
                "sentence-transformers is required for embedding generation. "
                "Install it and ensure the local model is available."
            )

        try:
            self._model = SentenceTransformer(
                self.model_name,
                local_files_only=self.local_files_only,
            )
        except Exception as exc:
            raise ValidationError(
                f"Unable to load local embedding model '{self.model_name}': {exc}"
            ) from exc

        return self._model
