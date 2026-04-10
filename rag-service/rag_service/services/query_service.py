import json
import logging
import time

from rag_service.services.embeddings import QueryEmbeddingService
from rag_service.services.vector_store import ChromaRetrievalStore

logger = logging.getLogger(__name__)


class QueryService:
    """Embed a query, search the agent's ChromaDB collection, and return matching chunks."""

    def __init__(
        self,
        embedding_service: QueryEmbeddingService | None = None,
        vector_store: ChromaRetrievalStore | None = None,
    ) -> None:
        self.embedding_service = embedding_service or QueryEmbeddingService()
        self.vector_store = vector_store or ChromaRetrievalStore()

    def execute(
        self,
        query: str,
        agent_context: dict | None = None,
        top_k: int = 5,
    ) -> dict[str, object]:
        started_at = time.perf_counter()
        agent_context = agent_context or {}
        agent_id = agent_context.get("agent_id")
        if not agent_id:
            return {
                "query": query,
                "agent_safety_level": agent_context.get("safety_level"),
                "agent_visibility": agent_context.get("visibility"),
                "top_k": top_k,
                "retrieved_chunks": [],
                "retrieval_count": 0,
                "retrieval_latency_ms": 0,
                "retrieval_debug": {
                    "query": query,
                    "top_k": top_k,
                    "retrieval_count": 0,
                    "chunks": [],
                    "explanation": (
                        "Retrieval transparency is critical for debugging RAG systems because it shows whether "
                        "the problem comes from chunk selection or from generation. When you can inspect the "
                        "retrieved evidence, you can verify grounding, tune chunking and ranking, and catch "
                        "missing or irrelevant context before blaming the model."
                    ),
                },
                "similarity_metric": "cosine",
                "message": "No agent context was provided for semantic retrieval.",
            }

        query_embedding = self.embedding_service.embed_query(query)
        matches = self.vector_store.similarity_search(
            agent_id=agent_id,
            query_embedding=query_embedding,
            top_k=top_k,
        )
        retrieval_latency_ms = max(0, int((time.perf_counter() - started_at) * 1000))
        retrieval_debug_chunks = [
            {
                "document_id": match.document_id,
                "chunk_index": match.chunk_index,
                "score": round(match.score, 4),
                "distance": round(match.distance, 4),
                "preview": match.chunk_text[:220],
                "metadata": match.metadata,
            }
            for match in matches
        ]
        retrieval_debug = {
            "query": query,
            "top_k": top_k,
            "retrieval_count": len(matches),
            "chunks": retrieval_debug_chunks,
            "explanation": (
                "Retrieval transparency is critical for debugging RAG systems because it shows exactly which "
                "chunks grounded the answer. That makes it easier to distinguish retrieval errors from model "
                "errors, tune ranking quality, and validate whether the system had enough context to answer."
            ),
        }
        logger.info(
            "retrieval_debug agent_id=%s query=%s chunks=%s",
            agent_id,
            query,
            json.dumps(retrieval_debug_chunks, ensure_ascii=True),
        )
        empty_retrieval = len(matches) == 0

        return {
            "query": query,
            "agent_safety_level": agent_context.get("safety_level"),
            "agent_visibility": agent_context.get("visibility"),
            "embedding_model": self.embedding_service.model_name,
            "top_k": top_k,
            "similarity_metric": "cosine",
            "retrieval_count": len(matches),
            "retrieval_latency_ms": retrieval_latency_ms,
            "retrieval_debug": retrieval_debug,
            "retrieved_chunks": [match.to_dict() for match in matches],
            "empty_retrieval": empty_retrieval,
            "message": (
                "Semantic retrieval completed, but no indexed chunks matched this query strongly enough to ground an answer."
                if empty_retrieval
                else "Semantic retrieval completed. Cosine similarity over normalized embeddings returned the closest chunk matches."
            ),
        }
