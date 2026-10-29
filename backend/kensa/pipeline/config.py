"""Pipeline configuration and built-in presets.

Presets were fixed *before* looking at evaluation results and have not been tuned on
the demo questions (there is no held-out split yet; see docs/methodology.md).
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from kensa.generation.base import GenerationConfig
from kensa.retrieval.chunking import ChunkingConfig
from kensa.text.normalize import NormalizationConfig
from kensa.text.tokenize import TokenizerName


class RetrievalConfig(BaseModel):
    mode: Literal["bm25", "vector", "hybrid"] = "bm25"
    tokenizer: TokenizerName = "char_bigram"
    top_k: int = Field(default=3, ge=1, le=20, description="Chunks passed to the generator")
    candidate_k: int = Field(default=10, ge=1, le=50, description="Ranked list length (used for metrics)")
    rrf_k: int = Field(default=60, ge=1, le=1000)
    bm25_k1: float = Field(default=1.2, gt=0, le=5)
    bm25_b: float = Field(default=0.75, ge=0, le=1)

    @model_validator(mode="after")
    def _k(self) -> RetrievalConfig:
        if self.top_k > self.candidate_k:
            raise ValueError("top_k must be <= candidate_k")
        return self


class RerankConfig(BaseModel):
    enabled: bool = False
    method: Literal["query_coverage"] = "query_coverage"
    min_relative_score: float = Field(
        default=0.0, ge=0, le=1,
        description="Context selection: drop chunks scoring below this fraction of the best chunk",
    )


class PipelineConfig(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_\-]{0,39}$")
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=1000)
    chunking: ChunkingConfig = ChunkingConfig()
    normalization: NormalizationConfig = NormalizationConfig()
    query_expansion: bool = False
    retrieval: RetrievalConfig = RetrievalConfig()
    rerank: RerankConfig = RerankConfig()
    generation: GenerationConfig = GenerationConfig()

    def fingerprint(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:12]


BASELINE = PipelineConfig(
    id="baseline",
    name="A · Baseline BM25",
    description=(
        "Fixed 200-char chunks without overlap, minimal normalization (NFKC, lowercase), "
        "BM25 over character bigrams, top-3 context, extractive answer, always answers, "
        "cites every retrieved context chunk."
    ),
    chunking=ChunkingConfig(strategy="fixed", chunk_size=200, overlap=0),
    normalization=NormalizationConfig(nfkc=True),
    retrieval=RetrievalConfig(mode="bm25", tokenizer="char_bigram", top_k=3, candidate_k=10),
    generation=GenerationConfig(abstain=False, citation_mode="all_context"),
)

IMPROVED = PipelineConfig(
    id="improved",
    name="B · Hybrid + rerank + abstention",
    description=(
        "Structure-aware chunks (headings, tables, lists; max 300 chars), Japanese normalization "
        "(NFKC, long-vowel folding, era→Western year), variant-dictionary query expansion, hybrid "
        "retrieval (BM25 over Janome words + char n-gram vectors, RRF fusion), query-coverage "
        "reranking with context selection, structured answer citing only the source chunk, "
        "abstention when evidence coverage < 0.5."
    ),
    chunking=ChunkingConfig(strategy="structure", chunk_size=300, overlap=0),
    normalization=NormalizationConfig(nfkc=True, fold_long_vowel=True, era_to_western=True),
    query_expansion=True,
    retrieval=RetrievalConfig(mode="hybrid", tokenizer="janome", top_k=3, candidate_k=10),
    rerank=RerankConfig(enabled=True, min_relative_score=0.5),
    generation=GenerationConfig(abstain=True, min_evidence_score=0.5, citation_mode="source_chunk"),
)


def _variant(base: PipelineConfig, **update: object) -> PipelineConfig:
    return base.model_copy(deep=True, update=update)


PRESETS: dict[str, PipelineConfig] = {
    p.id: p
    for p in [
        BASELINE,
        IMPROVED,
        # Ablations: each changes one or a few factors relative to A or B.
        _variant(BASELINE, id="bm25-janome", name="BM25 · Janome words",
                 description="Baseline with Janome word tokens instead of char bigrams.",
                 retrieval=RetrievalConfig(mode="bm25", tokenizer="janome")),
        _variant(BASELINE, id="bm25-whitespace", name="BM25 · whitespace (negative control)",
                 description="Baseline with whitespace tokenization. Japanese has no spaces, so this is expected to fail; it shows why tokenization matters.",
                 retrieval=RetrievalConfig(mode="bm25", tokenizer="whitespace")),
        _variant(BASELINE, id="vector-only", name="Vector only (local char n-gram embedder)",
                 description="Baseline chunking with vector retrieval only. With the default local embedder this is NOT semantic search.",
                 retrieval=RetrievalConfig(mode="vector")),
        _variant(IMPROVED, id="improved-no-rerank", name="B without rerank",
                 description="Pipeline B with the reranker and context selection disabled.",
                 rerank=RerankConfig(enabled=False)),
        _variant(IMPROVED, id="improved-no-ja-norm", name="B without Japanese normalization/expansion",
                 description="Pipeline B without long-vowel folding, era conversion and query expansion.",
                 normalization=NormalizationConfig(nfkc=True), query_expansion=False),
        _variant(IMPROVED, id="improved-no-abstain", name="B without abstention",
                 description="Pipeline B that always answers (isolates the abstention trade-off).",
                 generation=GenerationConfig(abstain=False, citation_mode="source_chunk")),
        # Real-LLM variants: same retrieval as A / B, answer written by the configured LLM provider.
        # They only run when KENSA_LLM_* is set and the run opts in to external providers.
        _variant(BASELINE, id="baseline-llm", name="A + LLM answer",
                 description="Baseline retrieval; the configured LLM writes the answer (no abstention rule).",
                 generation=GenerationConfig(provider="llm", abstain=False, citation_mode="all_context")),
        _variant(IMPROVED, id="improved-llm", name="B + LLM answer",
                 description="Pipeline B retrieval; the configured LLM writes the answer, cites C-labels, "
                             "and is told to abstain when the context has no evidence.",
                 generation=GenerationConfig(provider="llm", abstain=True, citation_mode="source_chunk")),
    ]
}
