from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re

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

    def replace_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        return self.upsert_embeddings(agent_id, records)


def _default_chroma_path() -> Path:
    configured = os.getenv("AUTORAG_CHROMA_PATH")
    if configured:
        return Path(configured).expanduser().resolve()

    return (Path(settings.BASE_DIR).parent / "chroma_data").resolve()


def _collection_name(agent_id: str) -> str:
    normalized = re.sub(r"[^a-z0-9-]+", "-", agent_id.lower())
    normalized = normalized.strip("-") or "unknown-agent"
    return f"agent-{normalized}"


class ChromaVectorStore(VectorStore):
    """Persist embeddings in local ChromaDB collections isolated per agent."""

    def __init__(self, base_path: Path | None = None, client: object | None = None) -> None:
        self.base_path = base_path or _default_chroma_path()
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._client = client

    def upsert_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        if not records:
            return {
                "index_type": "chromadb",
                "persist_path": str(self.base_path),
                "collection_name": _collection_name(agent_id),
                "record_count": 0,
                "agent_id": agent_id,
                "metric": "cosine",
            }

        collection = self._get_client().get_or_create_collection(
            name=_collection_name(agent_id),
            metadata={
                "hnsw:space": "cosine",
                "agent_id": agent_id,
            },
        )
        collection.upsert(
            ids=[f"{record.document_id}:chunk:{record.chunk_index}" for record in records],
            embeddings=[record.embedding for record in records],
            documents=[record.chunk_text for record in records],
            metadatas=[
                {
                    "agent_id": record.agent_id,
                    "document_id": record.document_id,
                    "chunk_index": record.chunk_index,
                    "chunk_text": record.chunk_text,
                    "token_count": record.token_count,
                    "overlap_tokens": record.overlap_tokens,
                    "source_unit_start": record.source_unit_start,
                    "source_unit_end": record.source_unit_end,
                    "model_name": record.model_name,
                    "embedding_dimension": record.embedding_dimension,
                }
                for record in records
            ],
        )

        return {
            "index_type": "chromadb",
            "persist_path": str(self.base_path),
            "collection_name": _collection_name(agent_id),
            "record_count": len(records),
            "agent_id": agent_id,
            "metric": "cosine",
        }

    def replace_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        client = self._get_client()
        collection_name = _collection_name(agent_id)
        delete_collection = getattr(client, "delete_collection", None)
        if delete_collection is not None:
            try:
                delete_collection(name=collection_name)
            except Exception:
                pass

        if not records:
            client.get_or_create_collection(
                name=collection_name,
                metadata={
                    "hnsw:space": "cosine",
                    "agent_id": agent_id,
                },
            )
            return {
                "index_type": "chromadb",
                "persist_path": str(self.base_path),
                "collection_name": collection_name,
                "record_count": 0,
                "agent_id": agent_id,
                "metric": "cosine",
                "operation": "replace",
            }

        result = self.upsert_embeddings(agent_id, records)
        result["operation"] = "replace"
        return result

    def _get_client(self):
        if self._client is not None:
            return self._client

        try:
            import chromadb
        except Exception as exc:  # pragma: no cover - environment dependent
            raise ValidationError(
                "chromadb is required for vector persistence. Install chromadb in the control-plane environment."
            ) from exc

        self._client = chromadb.PersistentClient(path=str(self.base_path))
        return self._client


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

    def replace_embeddings(self, agent_id: str, records: list[ChunkEmbeddingRecord]) -> dict[str, object]:
        agent_dir = self.base_path / f"agent-{agent_id}"
        agent_dir.mkdir(parents=True, exist_ok=True)

        index_file = agent_dir / "embeddings.jsonl"
        with index_file.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(asdict(record), ensure_ascii=True))
                handle.write("\n")

        return {
            "index_type": "local_file_jsonl",
            "index_path": str(index_file),
            "record_count": len(records),
            "agent_id": agent_id,
            "operation": "replace",
        }


def build_default_vector_store() -> VectorStore:
    backend = os.getenv("VECTOR_STORE_BACKEND", "chromadb").strip().lower()
    if backend == "local_file":
        return LocalFileVectorStore()
    return ChromaVectorStore()
