"""Generation interfaces and the structured answer schema."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from kensa.retrieval.chunking import Chunk
from kensa.text.query import AnalyzedQuery

ABSTAIN_TEXT = "提供された資料からは回答できません。"


class GenerationConfig(BaseModel):
    provider: Literal["extractive_demo", "llm"] = "extractive_demo"
    abstain: bool = False
    min_evidence_score: float = Field(default=0.5, ge=0, le=1)
    citation_mode: Literal["all_context", "source_chunk"] = "all_context"
    max_answer_units: int = Field(default=1, ge=1, le=5)


class StructuredAnswer(BaseModel):
    """Validated answer format (used for every provider)."""

    answer: str = Field(max_length=4_000)
    citations: list[str] = Field(default_factory=list, max_length=20)
    abstained: bool = False


class GenerationResult(BaseModel):
    output: StructuredAnswer
    provider: str
    model: str
    is_mock: bool  # True for the deterministic demo generator (not an LLM)
    evidence_score: float | None = None
    source_chunk_ids: list[str] = Field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None  # billed cost reported by the provider (e.g. OpenRouter usage.cost)
    error: str | None = None


class Generator(Protocol):
    name: str
    external: bool

    def generate(
        self, question: str, query: AnalyzedQuery, context: list[Chunk], cfg: GenerationConfig,
        normalize_fn: Callable[[str], str],
    ) -> GenerationResult: ...
