from __future__ import annotations

from dataclasses import dataclass
import re


TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def estimate_token_count(text: str) -> int:
    return len(TOKEN_PATTERN.findall(text))


@dataclass(frozen=True)
class ChunkingConfig:
    target_tokens: int = 500
    overlap_tokens: int = 100


@dataclass(frozen=True)
class SemanticUnit:
    text: str
    token_count: int
    unit_index: int
    unit_type: str


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str
    token_count: int
    overlap_tokens: int
    source_unit_start: int
    source_unit_end: int

    def to_dict(self, include_text: bool = True) -> dict[str, object]:
        payload = {
            "chunk_index": self.index,
            "token_count": self.token_count,
            "overlap_tokens": self.overlap_tokens,
            "source_unit_start": self.source_unit_start,
            "source_unit_end": self.source_unit_end,
        }
        if include_text:
            payload["text"] = self.text
        return payload


class DocumentChunker:
    """Split normalized text into overlapping chunks while favoring paragraph/sentence boundaries."""

    def __init__(self, config: ChunkingConfig | None = None) -> None:
        self.config = config or ChunkingConfig()

    def chunk_text(self, text: str) -> list[TextChunk]:
        normalized_text = text.strip()
        if not normalized_text:
            return []

        units = self._build_units(normalized_text)
        chunks: list[TextChunk] = []
        current_units: list[SemanticUnit] = []
        current_overlap_tokens = 0

        for unit in units:
            current_tokens = self._token_sum(current_units)
            if current_units and current_tokens + unit.token_count > self.config.target_tokens:
                chunks.append(self._build_chunk(chunks, current_units, current_overlap_tokens))
                current_units = self._select_overlap_units(current_units)
                current_overlap_tokens = self._token_sum(current_units)

            current_units.append(unit)

        if current_units:
            chunks.append(self._build_chunk(chunks, current_units, current_overlap_tokens))

        return chunks

    def _build_units(self, text: str) -> list[SemanticUnit]:
        units: list[SemanticUnit] = []

        for paragraph in self._split_paragraphs(text):
            paragraph_tokens = estimate_token_count(paragraph)
            if paragraph_tokens <= self.config.target_tokens:
                units.append(
                    SemanticUnit(
                        text=paragraph,
                        token_count=paragraph_tokens,
                        unit_index=len(units),
                        unit_type="paragraph",
                    )
                )
                continue

            for sentence in self._split_sentences(paragraph):
                sentence_tokens = estimate_token_count(sentence)
                if sentence_tokens <= self.config.target_tokens:
                    units.append(
                        SemanticUnit(
                            text=sentence,
                            token_count=sentence_tokens,
                            unit_index=len(units),
                            unit_type="sentence",
                        )
                    )
                    continue

                for window in self._split_large_sentence(sentence):
                    units.append(
                        SemanticUnit(
                            text=window,
                            token_count=estimate_token_count(window),
                            unit_index=len(units),
                            unit_type="window",
                        )
                    )

        return units

    def _split_paragraphs(self, text: str) -> list[str]:
        return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]

    def _split_sentences(self, paragraph: str) -> list[str]:
        parts = re.split(r"(?<=[.!?])\s+|\n", paragraph)
        return [part.strip() for part in parts if part.strip()]

    def _split_large_sentence(self, sentence: str) -> list[str]:
        words = sentence.split()
        windows: list[str] = []

        start = 0
        while start < len(words):
            end = min(start + self.config.target_tokens, len(words))
            windows.append(" ".join(words[start:end]))
            start = end

        return windows

    def _build_chunk(
        self,
        existing_chunks: list[TextChunk],
        units: list[SemanticUnit],
        overlap_tokens: int,
    ) -> TextChunk:
        joiner = " "
        if any(unit.unit_type == "paragraph" for unit in units):
            joiner = "\n\n"

        text = joiner.join(unit.text for unit in units).strip()

        return TextChunk(
            index=len(existing_chunks),
            text=text,
            token_count=self._token_sum(units),
            overlap_tokens=overlap_tokens,
            source_unit_start=units[0].unit_index,
            source_unit_end=units[-1].unit_index,
        )

    def _select_overlap_units(self, units: list[SemanticUnit]) -> list[SemanticUnit]:
        overlap: list[SemanticUnit] = []
        overlap_tokens = 0

        for unit in reversed(units):
            overlap.insert(0, unit)
            overlap_tokens += unit.token_count
            if overlap_tokens >= self.config.overlap_tokens:
                break

        return overlap

    def _token_sum(self, units: list[SemanticUnit]) -> int:
        return sum(unit.token_count for unit in units)
