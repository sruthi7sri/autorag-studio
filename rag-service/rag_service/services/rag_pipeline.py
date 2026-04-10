from __future__ import annotations

import time

from rag_service.services.local_llm import OllamaGenerationService
from rag_service.services.exceptions import LocalLLMConnectionError, LocalLLMResponseError
from rag_service.services.prompt_builder import RagPromptBuilder
from rag_service.services.query_service import QueryService


class RAGQueryService:
    """Run retrieval, build a grounded prompt, and request a local LLM answer."""

    def __init__(
        self,
        retrieval_service: QueryService | None = None,
        prompt_builder: RagPromptBuilder | None = None,
        llm_service: OllamaGenerationService | None = None,
    ) -> None:
        self.retrieval_service = retrieval_service or QueryService()
        self.prompt_builder = prompt_builder or RagPromptBuilder()
        self.llm_service = llm_service or OllamaGenerationService()

    def execute(
        self,
        *,
        query: str,
        agent_context: dict | None = None,
        top_k: int = 5,
        model_name: str | None = None,
    ) -> dict[str, object]:
        overall_started_at = time.perf_counter()
        retrieval_result = self.retrieval_service.execute(
            query,
            agent_context=agent_context,
            top_k=top_k,
        )
        prompt = self.prompt_builder.build(
            query=query,
            retrieved_chunks=retrieval_result["retrieved_chunks"],
        )
        if retrieval_result.get("empty_retrieval"):
            total_latency_ms = max(0, int((time.perf_counter() - overall_started_at) * 1000))
            return {
                **retrieval_result,
                "status": "no_context",
                "answer": (
                    "I could not find any indexed evidence for this agent yet. Upload documents or rebuild embeddings, "
                    "then try the question again."
                ),
                "generation": {
                    "model": model_name or self.llm_service.default_model,
                    "done": False,
                    "done_reason": "no_retrieval_context",
                },
                "prompt": prompt.to_dict(),
                "latency": {
                    "retrieval_ms": retrieval_result.get("retrieval_latency_ms", 0),
                    "llm_generation_ms": 0,
                    "total_ms": total_latency_ms,
                    "explanation": (
                        "Latency still matters during failed queries because users need a quick, clear signal that "
                        "the system did not find evidence instead of waiting on an avoidable LLM call."
                    ),
                },
                "llm_provider": "skipped",
                "error": {
                    "code": "empty_retrieval",
                    "detail": (
                        "No indexed chunks were retrieved for this query. The agent may need documents uploaded "
                        "or fresh embeddings before it can answer."
                    ),
                },
                "why_graceful_failure": (
                    "Resilient RAG systems should fail clearly when retrieval has no evidence so users do not receive "
                    "hallucinated answers that sound confident but are unsupported."
                ),
            }

        generation_started_at = time.perf_counter()
        try:
            generation = self.llm_service.generate(
                system_prompt=prompt.system_instructions,
                user_prompt=prompt.user_message,
                model_name=model_name,
            )
            result_status = "ok"
            answer_text = generation["text"]
            error_payload = None
        except (LocalLLMConnectionError, LocalLLMResponseError) as exc:
            generation = {
                "text": "",
                "model": model_name or self.llm_service.default_model,
                "done": False,
                "done_reason": "generation_failed",
            }
            result_status = "degraded"
            answer_text = (
                "I found relevant retrieved context, but the local LLM could not generate a final answer right now. "
                "Please retry after checking the Ollama runtime."
            )
            error_payload = {
                "code": exc.code,
                "detail": exc.message,
            }
        generation_latency_ms = max(0, int((time.perf_counter() - generation_started_at) * 1000))
        total_latency_ms = max(0, int((time.perf_counter() - overall_started_at) * 1000))
        latency = {
            "retrieval_ms": retrieval_result.get("retrieval_latency_ms", 0),
            "llm_generation_ms": generation_latency_ms,
            "total_ms": total_latency_ms,
            "explanation": (
                "Latency directly shapes user experience in RAG systems. Slow retrieval delays visible progress, "
                "slow generation makes answers feel unresponsive, and measuring both separately helps you find "
                "whether the bottleneck is search, prompting, or model inference."
            ),
        }

        return {
            **retrieval_result,
            "status": result_status,
            "answer": answer_text,
            "generation": generation,
            "prompt": prompt.to_dict(),
            "latency": latency,
            "llm_provider": "ollama",
            "error": error_payload,
            "why_graceful_failure": (
                "Resilient AI systems should surface dependency failures clearly so operators can recover without "
                "mistaking an LLM outage for a retrieval or application bug."
            )
            if error_payload
            else None,
        }
