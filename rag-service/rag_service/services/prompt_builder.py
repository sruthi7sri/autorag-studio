from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class PromptDocument:
    source_label: str
    document_id: str
    chunk_index: int
    score: float
    content: str


@dataclass(frozen=True)
class PromptBuildResult:
    system_instructions: str
    user_message: str
    full_prompt: str
    explanation: str
    sources: list[PromptDocument]

    def to_dict(self) -> dict[str, object]:
        return {
            "system_instructions": self.system_instructions,
            "user_message": self.user_message,
            "full_prompt": self.full_prompt,
            "explanation": self.explanation,
            "sources": [asdict(source) for source in self.sources],
        }


class RagPromptBuilder:
    """Build a grounded prompt that keeps instructions and retrieved evidence distinct."""

    def build(self, query: str, retrieved_chunks: list[dict[str, object]]) -> PromptBuildResult:
        prompt_sources = [
            PromptDocument(
                source_label=f"S{index}",
                document_id=str(chunk.get("document_id", "")),
                chunk_index=int(chunk.get("chunk_index", 0)),
                score=round(float(chunk.get("score", 0.0)), 4),
                content=str(chunk.get("chunk_text", "")).strip(),
            )
            for index, chunk in enumerate(retrieved_chunks, start=1)
        ]

        system_instructions = (
            "You are a retrieval-grounded assistant.\n"
            "Answer only with facts supported by the retrieved context.\n"
            "Use every relevant fact from the retrieved context before saying evidence is missing.\n"
            "If the context explicitly contains the answer, do not say the information is unavailable.\n"
            "If the context is incomplete, say you do not have enough evidence.\n"
            "Cite supporting snippets inline using source labels like [S1] and [S2].\n"
            "Do not invent documents, policies, figures, or citations."
        )

        if prompt_sources:
            context_blocks = "\n\n".join(
                (
                    f"[{source.source_label}] "
                    f"document_id={source.document_id} "
                    f"chunk_index={source.chunk_index} "
                    f"score={source.score}\n"
                    f"{source.content}"
                )
                for source in prompt_sources
            )
        else:
            context_blocks = "[S0] No retrieved context was available."

        user_message = (
            "Question:\n"
            f"{query.strip()}\n\n"
            "Retrieved context:\n"
            f"{context_blocks}\n\n"
            "Required answer format:\n"
            "1. Give a direct answer.\n"
            "2. Add a short evidence section listing the sources used.\n"
            "3. If multiple relevant facts are present in the context, include them.\n"
            "4. Only say evidence is missing if the retrieved context truly does not contain it."
        )

        full_prompt = f"System Instructions:\n{system_instructions}\n\nUser Request:\n{user_message}"
        explanation = (
            "Prompt structure affects factual accuracy because it separates model instructions from user intent and "
            "retrieved evidence. That reduces ambiguity, makes grounding easier for the LLM, and gives the model a "
            "clear rule to abstain instead of guessing when context is weak."
        )

        return PromptBuildResult(
            system_instructions=system_instructions,
            user_message=user_message,
            full_prompt=full_prompt,
            explanation=explanation,
            sources=prompt_sources,
        )
