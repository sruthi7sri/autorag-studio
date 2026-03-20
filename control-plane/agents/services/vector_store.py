from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import uuid

from django.conf import settings
from rest_framework.exceptions import ValidationError


@dataclass(frozen=True)
class ChunkEmbeddingRecord:
    agent_id: str
    document_id: str
    chunk_index: int
    chunk_text: str
    embedding: list[float]
    token_count: int
    overlap_tokens: int
    source_unit_start: int
    source_unit_end: int
    model_name: str
    embedding_dimension: int


class VectorStore(ABC):
    """Storage interface for chunk embeddings with per-agent isolation."""

    @abstractmethod
    def upsert_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        raise NotImplementedError


class LocalFileVectorStore(VectorStore):
    """
    Local development vector storage contract.
    Stores per-agent chunk embeddings in JSONL files under BASE_DIR/vector_indexes.
    """

    def __init__(self, base_path: Path | None = None) -> None:
        root = base_path or Path(settings.BASE_DIR) / "vector_indexes"
        self.base_path = root
        self.base_path.mkdir(parents=True, exist_ok=True)

    def upsert_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        agent_dir = self.base_path / f"agent-{agent_id}"
        agent_dir.mkdir(parents=True, exist_ok=True)

        index_file = agent_dir / "embeddings.jsonl"
        with index_file.open("a", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(asdict(record), ensure_ascii=True))
                handle.write("\n")

        return {
            "index_type": "local_file_jsonl",
            "index_path": str(index_file),
            "record_count": len(records),
            "agent_id": agent_id,
        }


class ChromaVectorStore(VectorStore):
    """Chroma-backed vector store with one collection per agent."""

    def __init__(self, persist_path: Path | None = None, client: object | None = None) -> None:
        self.persist_path = persist_path or Path(settings.BASE_DIR) / "vector_indexes" / "chroma"
        self.persist_path.mkdir(parents=True, exist_ok=True)
        self._client = client

    def upsert_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        if not records:
            collection = self._get_or_create_collection(agent_id)
            return {
                "index_type": "chromadb",
                "collection_name": collection.name,
                "record_count": 0,
                "agent_id": agent_id,
                "persist_path": str(self.persist_path),
            }

        collection = self._get_or_create_collection(agent_id)
        collection.upsert(
            ids=[self._record_id(record) for record in records],
            documents=[record.chunk_text for record in records],
            embeddings=[record.embedding for record in records],
            metadatas=[self._metadata(record) for record in records],
        )

        return {
            "index_type": "chromadb",
            "collection_name": collection.name,
            "record_count": len(records),
            "agent_id": agent_id,
            "persist_path": str(self.persist_path),
        }

    def _get_or_create_collection(self, agent_id: str):
        client = self._load_client()
        collection_name = self._collection_name(agent_id)
        return client.get_or_create_collection(name=collection_name)

    def _load_client(self):
        if self._client is not None:
            return self._client

        try:
            import chromadb
        except Exception as exc:
            raise ValidationError(
                "chromadb is required for VECTOR_STORE_BACKEND=chromadb. "
                "Install chromadb in the control-plane environment."
            ) from exc

        self._client = chromadb.PersistentClient(path=str(self.persist_path))
        return self._client

    def _collection_name(self, agent_id: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9_-]", "-", str(agent_id)).strip("-").lower()
        if not slug:
            slug = "unknown-agent"
        return f"agent_{slug}"

    def _record_id(self, record: ChunkEmbeddingRecord) -> str:
        return f"{record.document_id}:{record.chunk_index}:{uuid.uuid4().hex[:8]}"

    def _metadata(self, record: ChunkEmbeddingRecord) -> dict[str, object]:
        return {
            "agent_id": record.agent_id,
            "document_id": record.document_id,
            "chunk_index": record.chunk_index,
            "token_count": record.token_count,
            "overlap_tokens": record.overlap_tokens,
            "source_unit_start": record.source_unit_start,
            "source_unit_end": record.source_unit_end,
            "model_name": record.model_name,
            "embedding_dimension": record.embedding_dimension,
        }


def build_default_vector_store() -> VectorStore:
    backend = os.getenv("VECTOR_STORE_BACKEND", "local_file").strip().lower()
    if backend == "chromadb":
        return ChromaVectorStore()
    return LocalFileVectorStore()
