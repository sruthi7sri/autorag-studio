from rag_service.services.embeddings import QueryEmbeddingService
from rag_service.services.vector_store import ChromaRetrievalStore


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
                "similarity_metric": "cosine",
                "message": "No agent context was provided for semantic retrieval.",
            }

        query_embedding = self.embedding_service.embed_query(query)
        matches = self.vector_store.similarity_search(
            agent_id=agent_id,
            query_embedding=query_embedding,
            top_k=top_k,
        )

        return {
            "query": query,
            "agent_safety_level": agent_context.get("safety_level"),
            "agent_visibility": agent_context.get("visibility"),
            "embedding_model": self.embedding_service.model_name,
            "top_k": top_k,
            "similarity_metric": "cosine",
            "retrieval_count": len(matches),
            "retrieved_chunks": [match.to_dict() for match in matches],
            "message": (
                "Semantic retrieval completed. Cosine similarity over normalized embeddings "
                "returned the closest chunk matches."
            ),
        }
