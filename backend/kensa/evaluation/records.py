"""Typed records produced by an evaluation run."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from kensa.data.schema import EvidenceSpan


class RetrievedRecord(BaseModel):
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str | None
    start: int
    end: int
    text: str
    rank: int
    score: float
    bm25_rank: int | None = None
    vector_rank: int | None = None
    rerank_score: float | None = None
    in_context: bool
    cited: bool
    relevant: bool
    relevant_spans: list[int] = Field(default_factory=list)


class ErrorFinding(BaseModel):
    category: str
    observed: list[str]  # facts read directly from the recorded data
    hypothesis: str | None = None  # diagnostic interpretation (not verified)


class Scores(BaseModel):
    recall_at_1: float | None = None
    recall_at_3: float | None = None
    recall_at_5: float | None = None
    mrr: float | None = None
    ndcg_at_5: float | None = None
    gold_rank: int | None = None
    gold_in_context: bool | None = None
    key_fact_recall: float | None = None
    answer_correct: bool
    exact_match: bool | None = None
    char_f1: float | None = None
    faithfulness: float | None = None
    faithfulness_details: list[dict[str, Any]] = Field(default_factory=list)
    citation_precision: float | None = None
    citation_hit: bool | None = None
    abstention_correct: bool | None = None


class QuestionResult(BaseModel):
    run_id: str
    pipeline_id: str
    question_id: str
    question: str
    categories: list[str]
    answerable: bool
    reference_answer: str
    key_facts: list[list[str]]
    evidence: list[EvidenceSpan]
    query_text: str
    expansions: list[str]
    retrieved: list[RetrievedRecord]
    answer: str
    citations: list[str]
    abstained: bool
    evidence_score: float | None
    source_chunk_ids: list[str]
    provider: str
    model: str
    is_mock: bool
    scores: Scores
    retrieval_ms: float
    rerank_ms: float
    generation_ms: float
    total_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    provider_error: str | None = None
    errors: list[ErrorFinding] = Field(default_factory=list)
    primary_error: str | None = None
