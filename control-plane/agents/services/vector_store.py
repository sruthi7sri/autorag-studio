from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from django.conf import settings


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

