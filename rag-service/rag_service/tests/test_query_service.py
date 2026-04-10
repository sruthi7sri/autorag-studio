from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from rag_service.main import app
from rag_service.services.exceptions import EmbeddingDependencyError, LocalLLMConnectionError
from rag_service.services.prompt_builder import RagPromptBuilder
from rag_service.services.query_service import QueryService
from rag_service.services.rag_pipeline import RAGQueryService
from rag_service.services.vector_store import ChromaRetrievalStore, RetrievedChunk


class ChromaRetrievalStoreTests(unittest.TestCase):
    def test_similarity_search_returns_ranked_chunks(self):
        class FakeCollection:
            def __init__(self):
                self.query_payload = None

            def query(self, **kwargs):
                self.query_payload = kwargs
                return {
                    "documents": [["alpha chunk", "beta chunk"]],
                    "metadatas": [[
                        {"document_id": "doc-1", "chunk_index": 0, "agent_id": "agent-123"},
                        {"document_id": "doc-2", "chunk_index": 1, "agent_id": "agent-123"},
                    ]],
                    "distances": [[0.08, 0.24]],
                }

        class FakeClient:
            def __init__(self):
                self.calls = []
                self.collection = FakeCollection()

            def get_or_create_collection(self, name, metadata):
                self.calls.append({"name": name, "metadata": metadata})
                return self.collection

        fake_client = FakeClient()
        store = ChromaRetrievalStore(base_path=Path("."), client=fake_client)

        matches = store.similarity_search("agent-123", [0.1, 0.2, 0.3], top_k=2)

        self.assertEqual(len(matches), 2)
        self.assertEqual(matches[0].document_id, "doc-1")
        self.assertEqual(matches[0].chunk_text, "alpha chunk")
        self.assertAlmostEqual(matches[0].score, 0.92, places=6)
        self.assertEqual(fake_client.calls[0]["name"], "agent-agent-123")
        self.assertEqual(fake_client.calls[0]["metadata"]["hnsw:space"], "cosine")
        self.assertEqual(fake_client.collection.query_payload["n_results"], 2)


class QueryServiceTests(unittest.TestCase):
    def test_execute_embeds_query_and_returns_metadata(self):
        class FakeEmbeddingService:
            model_name = "local-test-model"

            def embed_query(self, text):
                return [0.1, 0.2]

        class FakeVectorStore:
            def similarity_search(self, agent_id, query_embedding, top_k):
                self.agent_id = agent_id
                self.query_embedding = query_embedding
                self.top_k = top_k
                return [
                    RetrievedChunk(
                        document_id="doc-1",
                        chunk_index=0,
                        chunk_text="alpha chunk",
                        score=0.88,
                        distance=0.12,
                        metadata={"agent_id": agent_id, "document_id": "doc-1", "chunk_index": 0},
                    )
                ]

        vector_store = FakeVectorStore()
        service = QueryService(
            embedding_service=FakeEmbeddingService(),
            vector_store=vector_store,
        )

        result = service.execute(
            "what is autorag",
            agent_context={"agent_id": "agent-xyz", "visibility": "private", "safety_level": "med"},
            top_k=3,
        )

        self.assertEqual(result["retrieval_count"], 1)
        self.assertEqual(result["embedding_model"], "local-test-model")
        self.assertEqual(result["similarity_metric"], "cosine")
        self.assertGreaterEqual(result["retrieval_latency_ms"], 0)
        self.assertEqual(result["retrieval_debug"]["retrieval_count"], 1)
        self.assertIn("debugging RAG systems", result["retrieval_debug"]["explanation"])
        self.assertEqual(result["retrieved_chunks"][0]["document_id"], "doc-1")
        self.assertEqual(vector_store.agent_id, "agent-xyz")
        self.assertEqual(vector_store.query_embedding, [0.1, 0.2])
        self.assertEqual(vector_store.top_k, 3)


class MultiAgentIsolationTests(unittest.TestCase):
    def test_query_service_does_not_leak_chunks_across_agents(self):
        class FakeEmbeddingService:
            model_name = "local-test-model"

            def embed_query(self, text):
                return [0.1, 0.2]

        class FakeVectorStore:
            def __init__(self):
                self.agent_chunks = {
                    "agent-a": [
                        RetrievedChunk(
                            document_id="doc-agent-a-1",
                            chunk_index=0,
                            chunk_text="Alpha agent private chunk",
                            score=0.9,
                            distance=0.1,
                            metadata={"agent_id": "agent-a", "document_id": "doc-agent-a-1", "chunk_index": 0},
                        )
                    ],
                    "agent-b": [
                        RetrievedChunk(
                            document_id="doc-agent-b-1",
                            chunk_index=0,
                            chunk_text="Bravo agent private chunk",
                            score=0.9,
                            distance=0.1,
                            metadata={"agent_id": "agent-b", "document_id": "doc-agent-b-1", "chunk_index": 0},
                        )
                    ],
                }

            def similarity_search(self, agent_id, query_embedding, top_k):
                return self.agent_chunks.get(agent_id, [])

        service = QueryService(
            embedding_service=FakeEmbeddingService(),
            vector_store=FakeVectorStore(),
        )

        result_a = service.execute(
            "agent a query",
            agent_context={"agent_id": "agent-a", "visibility": "private", "safety_level": "med"},
            top_k=3,
        )
        result_b = service.execute(
            "agent b query",
            agent_context={"agent_id": "agent-b", "visibility": "private", "safety_level": "med"},
            top_k=3,
        )

        self.assertEqual(result_a["retrieval_count"], 1)
        self.assertEqual(result_b["retrieval_count"], 1)
        self.assertEqual(result_a["retrieved_chunks"][0]["metadata"]["agent_id"], "agent-a")
        self.assertEqual(result_b["retrieved_chunks"][0]["metadata"]["agent_id"], "agent-b")
        self.assertNotEqual(
            result_a["retrieved_chunks"][0]["document_id"],
            result_b["retrieved_chunks"][0]["document_id"],
        )
        self.assertNotIn("doc-agent-b-1", [chunk["document_id"] for chunk in result_a["retrieved_chunks"]])
        self.assertNotIn("doc-agent-a-1", [chunk["document_id"] for chunk in result_b["retrieved_chunks"]])


class PromptBuilderTests(unittest.TestCase):
    def test_builder_creates_grounded_prompt_and_explanation(self):
        builder = RagPromptBuilder()

        result = builder.build(
            query="What does the handbook say about retention?",
            retrieved_chunks=[
                {
                    "document_id": "doc-1",
                    "chunk_index": 2,
                    "chunk_text": "Retention period is 30 days for drafts.",
                    "score": 0.91,
                }
            ],
        )

        self.assertIn("Answer only with facts supported by the retrieved context", result.system_instructions)
        self.assertIn("Retention period is 30 days for drafts.", result.user_message)
        self.assertIn("factual accuracy", result.explanation)
        self.assertEqual(result.sources[0].source_label, "S1")


class RagQueryServiceTests(unittest.TestCase):
    def test_execute_combines_retrieval_prompting_and_generation(self):
        class FakeRetrievalService:
            def execute(self, query, agent_context=None, top_k=5):
                return {
                    "query": query,
                    "top_k": top_k,
                    "retrieval_latency_ms": 12,
                    "retrieval_debug": {
                        "query": query,
                        "top_k": top_k,
                        "retrieval_count": 1,
                        "chunks": [],
                        "explanation": "debug info",
                    },
                    "retrieval_count": 1,
                    "retrieved_chunks": [
                        {
                            "document_id": "doc-1",
                            "chunk_index": 0,
                            "chunk_text": "Alpha evidence",
                            "score": 0.95,
                            "distance": 0.05,
                            "metadata": {},
                        }
                    ],
                }

        class FakeLlmService:
            def generate(self, *, system_prompt, user_prompt, model_name=None):
                self.system_prompt = system_prompt
                self.user_prompt = user_prompt
                self.model_name = model_name
                return {
                    "text": "Answer grounded in Alpha evidence [S1].",
                    "model": model_name or "fake-ollama",
                    "done": True,
                }

        llm_service = FakeLlmService()
        service = RAGQueryService(
            retrieval_service=FakeRetrievalService(),
            prompt_builder=RagPromptBuilder(),
            llm_service=llm_service,
        )

        result = service.execute(
            query="What is the answer?",
            agent_context={"agent_id": "agent-1"},
            top_k=2,
            model_name="llama3.2",
        )

        self.assertEqual(result["answer"], "Answer grounded in Alpha evidence [S1].")
        self.assertEqual(result["generation"]["model"], "llama3.2")
        self.assertEqual(result["llm_provider"], "ollama")
        self.assertEqual(result["latency"]["retrieval_ms"], 12)
        self.assertIn("user experience", result["latency"]["explanation"])
        self.assertIn("Alpha evidence", result["prompt"]["user_message"])
        self.assertEqual(llm_service.model_name, "llama3.2")

    def test_execute_returns_graceful_no_context_without_calling_llm(self):
        class FakeRetrievalService:
            def execute(self, query, agent_context=None, top_k=5):
                return {
                    "query": query,
                    "top_k": top_k,
                    "retrieval_latency_ms": 8,
                    "retrieval_debug": {
                        "query": query,
                        "top_k": top_k,
                        "retrieval_count": 0,
                        "chunks": [],
                        "explanation": "debug info",
                    },
                    "retrieval_count": 0,
                    "retrieved_chunks": [],
                    "empty_retrieval": True,
                }

        class FakeLlmService:
            default_model = "llama3.2"

            def generate(self, *, system_prompt, user_prompt, model_name=None):
                raise AssertionError("LLM should be skipped when retrieval returns no chunks.")

        service = RAGQueryService(
            retrieval_service=FakeRetrievalService(),
            prompt_builder=RagPromptBuilder(),
            llm_service=FakeLlmService(),
        )

        result = service.execute(query="What is the answer?", agent_context={"agent_id": "agent-1"}, top_k=2)

        self.assertEqual(result["status"], "no_context")
        self.assertEqual(result["llm_provider"], "skipped")
        self.assertEqual(result["error"]["code"], "empty_retrieval")
        self.assertEqual(result["generation"]["done_reason"], "no_retrieval_context")

    def test_execute_returns_degraded_payload_when_llm_unavailable(self):
        class FakeRetrievalService:
            def execute(self, query, agent_context=None, top_k=5):
                return {
                    "query": query,
                    "top_k": top_k,
                    "retrieval_latency_ms": 12,
                    "retrieval_debug": {
                        "query": query,
                        "top_k": top_k,
                        "retrieval_count": 1,
                        "chunks": [],
                        "explanation": "debug info",
                    },
                    "retrieval_count": 1,
                    "retrieved_chunks": [
                        {
                            "document_id": "doc-1",
                            "chunk_index": 0,
                            "chunk_text": "Alpha evidence",
                            "score": 0.95,
                            "distance": 0.05,
                            "metadata": {},
                        }
                    ],
                    "empty_retrieval": False,
                }

        class FailingLlmService:
            default_model = "llama3.2"

            def generate(self, *, system_prompt, user_prompt, model_name=None):
                raise LocalLLMConnectionError("Unable to reach Ollama.")

        service = RAGQueryService(
            retrieval_service=FakeRetrievalService(),
            prompt_builder=RagPromptBuilder(),
            llm_service=FailingLlmService(),
        )

        result = service.execute(query="What is the answer?", agent_context={"agent_id": "agent-1"}, top_k=2)

        self.assertEqual(result["status"], "degraded")
        self.assertEqual(result["error"]["code"], "local_llm_connection_error")
        self.assertEqual(result["generation"]["done_reason"], "generation_failed")
        self.assertIn("local LLM could not generate", result["answer"])


class ApiErrorHandlingTests(unittest.TestCase):
    def test_rag_service_error_returns_structured_payload(self):
        from rag_service.routes import query as query_route_module

        original_service = query_route_module.rag_query_service

        class FailingService:
            def execute(self, query, agent_context=None, top_k=5, model_name=None):
                raise EmbeddingDependencyError("Dependencies are missing.")

        query_route_module.rag_query_service = FailingService()
        client = TestClient(app)

        try:
            with patch(
                "rag_service.middleware.api_key_auth.AgentAPIKeyMiddleware._validate_with_control_plane",
                return_value={"status": "ok", "agent_id": "agent-1", "agent_name": "Agent One"},
            ):
                response = client.post(
                    "/api/v1/query",
                    json={"query": "hello", "top_k": 1},
                    headers={"X-Agent-Key": "fake-key"},
                )
        finally:
            query_route_module.rag_query_service = original_service

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "embedding_dependency_error")


class RetrievalEndpointTests(unittest.TestCase):
    def test_retrieve_endpoint_returns_retrieval_only_payload(self):
        from rag_service.routes import query as query_route_module

        original_service = query_route_module.retrieval_service

        class FakeService:
            def execute(self, query, agent_context=None, top_k=5):
                return {
                    "query": query,
                    "top_k": top_k,
                    "retrieval_latency_ms": 7,
                    "retrieval_debug": {
                        "query": query,
                        "top_k": top_k,
                        "retrieval_count": 1,
                        "chunks": [],
                        "explanation": "Retrieval transparency is critical.",
                    },
                    "retrieval_count": 1,
                    "retrieved_chunks": [
                        {
                            "document_id": "doc-1",
                            "chunk_index": 0,
                            "chunk_text": "alpha chunk",
                            "score": 0.9,
                            "distance": 0.1,
                            "metadata": {
                                "agent_id": "agent-1",
                                "document_id": "doc-1",
                                "chunk_index": 0,
                            },
                        }
                    ],
                }

        query_route_module.retrieval_service = FakeService()
        client = TestClient(app)

        try:
            with patch(
                "rag_service.middleware.api_key_auth.AgentAPIKeyMiddleware._validate_with_control_plane",
                return_value={"status": "ok", "agent_id": "agent-1", "agent_name": "Agent One"},
            ):
                response = client.post(
                    "/api/v1/retrieve",
                    json={"query": "hello", "top_k": 1},
                    headers={"X-Agent-Key": "fake-key"},
                )
        finally:
            query_route_module.retrieval_service = original_service

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["mode"], "retrieval_only")
        self.assertFalse(payload["llm_called"])
        self.assertEqual(payload["agent"]["id"], "agent-1")
        self.assertEqual(payload["result"]["retrieval_count"], 1)
        self.assertEqual(payload["result"]["retrieval_latency_ms"], 7)
        self.assertEqual(payload["result"]["retrieval_debug"]["retrieval_count"], 1)


class QueryEndpointTests(unittest.TestCase):
    def test_query_endpoint_returns_generated_answer_payload(self):
        from rag_service.routes import query as query_route_module

        original_service = query_route_module.rag_query_service

        class FakeService:
            def execute(self, query, agent_context=None, top_k=5, model_name=None):
                return {
                    "query": query,
                    "top_k": top_k,
                    "answer": "Grounded answer [S1].",
                    "llm_provider": "ollama",
                    "generation": {"model": model_name or "llama3.2"},
                    "retrieval_latency_ms": 9,
                    "retrieval_debug": {
                        "query": query,
                        "top_k": top_k,
                        "retrieval_count": 1,
                        "chunks": [],
                        "explanation": "Retrieval transparency is critical for debugging.",
                    },
                    "prompt": {
                        "system_instructions": "sys",
                        "user_message": "user",
                        "full_prompt": "full",
                        "explanation": "Prompt structure affects factual accuracy.",
                        "sources": [],
                    },
                    "latency": {
                        "retrieval_ms": 9,
                        "llm_generation_ms": 21,
                        "total_ms": 35,
                        "explanation": "Latency impacts user experience.",
                    },
                    "retrieval_count": 1,
                    "retrieved_chunks": [],
                }

        query_route_module.rag_query_service = FakeService()
        client = TestClient(app)

        try:
            with patch(
                "rag_service.middleware.api_key_auth.AgentAPIKeyMiddleware._validate_with_control_plane",
                return_value={"status": "ok", "agent_id": "agent-1", "agent_name": "Agent One"},
            ):
                response = client.post(
                    "/api/v1/query",
                    json={"query": "hello", "top_k": 1, "model": "llama3.2"},
                    headers={"X-Agent-Key": "fake-key"},
                )
        finally:
            query_route_module.rag_query_service = original_service

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["mode"], "rag_generation")
        self.assertTrue(payload["llm_called"])
        self.assertEqual(payload["result"]["answer"], "Grounded answer [S1].")
        self.assertEqual(payload["result"]["generation"]["model"], "llama3.2")
        self.assertEqual(payload["result"]["latency"]["llm_generation_ms"], 21)
        self.assertEqual(payload["result"]["retrieval_debug"]["retrieval_count"], 1)


if __name__ == "__main__":
    unittest.main()
