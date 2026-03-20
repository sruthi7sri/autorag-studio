from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re

from rag_service.services.exceptions import VectorStoreError


def _default_chroma_path() -> Path:
    configured = os.getenv("AUTORAG_CHROMA_PATH")
    if configured:
        return Path(configured).expanduser().resolve()

    return (Path(__file__).resolve().parents[3] / "chroma_data").resolve()


def collection_name_for_agent(agent_id: str) -> str:
    normalized = re.sub(r"[^a-z0-9-]+", "-", agent_id.lower())
    normalized = normalized.strip("-") or "unknown-agent"
    return f"agent-{normalized}"


@dataclass(frozen=True)
class RetrievedChunk:
    document_id: str
    chunk_index: int
    chunk_text: str
    score: float
    distance: float
    metadata: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return {
            "document_id": self.document_id,
            "chunk_index": self.chunk_index,
            "chunk_text": self.chunk_text,
            "score": self.score,
            "distance": self.distance,
            "metadata": self.metadata,
        }


class ChromaRetrievalStore:
    """Read semantic matches from a locally persisted ChromaDB collection."""

    def __init__(self, base_path: Path | None = None, client: object | None = None) -> None:
        self.base_path = base_path or _default_chroma_path()
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._client = client

    def similarity_search(
        self,
        agent_id: str,
        query_embedding: list[float],
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        try:
            collection = self._get_client().get_or_create_collection(
                name=collection_name_for_agent(agent_id),
                metadata={
                    "hnsw:space": "cosine",
                    "agent_id": agent_id,
                },
            )
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:  # pragma: no cover - dependency/runtime specific
            raise VectorStoreError(
                "Unable to query the local Chroma vector store. "
                "Verify AUTORAG_CHROMA_PATH and rebuild chroma_data if it was created by an incompatible Chroma version."
            ) from exc

        documents = self._first_result_list(results.get("documents"))
        metadatas = self._first_result_list(results.get("metadatas"))
        distances = self._first_result_list(results.get("distances"))

        matches: list[RetrievedChunk] = []
        for index, metadata in enumerate(metadatas):
            metadata = metadata or {}
            chunk_text = documents[index] if index < len(documents) else str(metadata.get("chunk_text", ""))
            distance = float(distances[index]) if index < len(distances) else 1.0
            score = max(0.0, 1.0 - distance)
            matches.append(
                RetrievedChunk(
                    document_id=str(metadata.get("document_id", "")),
                    chunk_index=int(metadata.get("chunk_index", index)),
                    chunk_text=chunk_text,
                    score=score,
                    distance=distance,
                    metadata=metadata,
                )
            )

        return matches

    def _first_result_list(self, payload):
        if not payload:
            return []
        return payload[0]

    def _get_client(self):
        if self._client is not None:
            return self._client

        try:
            import chromadb
        except Exception as exc:  # pragma: no cover - dependency is environment specific
            raise VectorStoreError(
                "chromadb is required for semantic retrieval."
            ) from exc

        self._client = chromadb.PersistentClient(path=str(self.base_path))
        return self._client
