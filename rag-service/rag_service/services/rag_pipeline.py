from __future__ import annotations

from rag_service.services.local_llm import OllamaGenerationService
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
        retrieval_result = self.retrieval_service.execute(
            query,
            agent_context=agent_context,
            top_k=top_k,
        )
        prompt = self.prompt_builder.build(
            query=query,
            retrieved_chunks=retrieval_result["retrieved_chunks"],
        )
        generation = self.llm_service.generate(
            system_prompt=prompt.system_instructions,
            user_prompt=prompt.user_message,
            model_name=model_name,
        )

        return {
            **retrieval_result,
            "answer": generation["text"],
            "generation": generation,
            "prompt": prompt.to_dict(),
            "llm_provider": "ollama",
        }
