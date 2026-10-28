"""Deterministic evaluation metrics.

All metrics here are computed by code from recorded data — no LLM judge is involved.
See docs/methodology.md for definitions and limitations.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence

from kensa.data.schema import EvidenceSpan
from kensa.retrieval.chunking import Chunk
from kensa.text.normalize import normalize_for_match
from kensa.text.tokenize import char_ngrams

RELEVANCE_MIN_OVERLAP = 0.5  # fraction of an evidence span a chunk must cover
SUPPORT_THRESHOLD = 0.8  # bigram recall needed for a claim to count as supported


# --- relevance ----------------------------------------------------------------

def span_overlap(chunk: Chunk, span: EvidenceSpan) -> float:
    if chunk.doc_id != span.doc_id or span.end <= span.start:
        return 0.0
    inter = max(0, min(chunk.end, span.end) - max(chunk.start, span.start))
    return inter / (span.end - span.start)


def relevant_spans(chunk: Chunk, spans: Sequence[EvidenceSpan]) -> set[int]:
    """Indices of evidence spans that this chunk covers (>= RELEVANCE_MIN_OVERLAP)."""
    return {i for i, s in enumerate(spans) if span_overlap(chunk, s) >= RELEVANCE_MIN_OVERLAP}


# --- retrieval ----------------------------------------------------------------

def recall_at_k(ranked_rel: Sequence[set[int]], n_spans: int, k: int) -> float:
    """Fraction of evidence spans covered by the top-k chunks."""
    if n_spans == 0:
        raise ValueError("recall is undefined without evidence spans")
    covered: set[int] = set()
    for rel in ranked_rel[:k]:
        covered |= rel
    return len(covered) / n_spans


def reciprocal_rank(ranked_rel: Sequence[set[int]]) -> float:
    for i, rel in enumerate(ranked_rel):
        if rel:
            return 1.0 / (i + 1)
    return 0.0


def ndcg_at_k(ranked_rel: Sequence[set[int]], n_spans: int, k: int) -> float:
    """Binary-relevance nDCG@k. A chunk is relevant if it covers any evidence span.

    The ideal ranking places min(n_spans, k) relevant chunks first (one per span).
    """
    dcg = sum(1.0 / math.log2(i + 2) for i, rel in enumerate(ranked_rel[:k]) if rel)
    ideal = sum(1.0 / math.log2(i + 2) for i in range(min(n_spans, k)))
    return min(1.0, dcg / ideal) if ideal else 0.0


def first_relevant_rank(ranked_rel: Sequence[set[int]]) -> int | None:
    for i, rel in enumerate(ranked_rel):
        if rel:
            return i + 1
    return None


# --- answer quality ------------------------------------------------------------

def key_fact_recall(answer: str, key_facts: Sequence[Sequence[str]]) -> float:
    """Fraction of key facts present in the answer (any listed alternative counts)."""
    if not key_facts:
        raise ValueError("no key facts")
    a = normalize_for_match(answer)
    hit = sum(1 for alts in key_facts if any(normalize_for_match(x) in a for x in alts))
    return hit / len(key_facts)


def exact_match(answer: str, reference: str) -> bool:
    strip = re.compile(r"[。、，．,.!！?？「」（）()\s]")
    return strip.sub("", normalize_for_match(answer)) == strip.sub("", normalize_for_match(reference))


def char_f1(answer: str, reference: str) -> float:
    """SQuAD-style F1 over characters (bag of chars after normalization)."""
    a = Counter(normalize_for_match(answer))
    r = Counter(normalize_for_match(reference))
    common = sum((a & r).values())
    if not common:
        return 0.0
    p = common / sum(a.values())
    rc = common / sum(r.values())
    return 2 * p * rc / (p + rc)


# --- grounding / faithfulness ---------------------------------------------------

_CLAIM_SPLIT = re.compile(r"(?<=[。！？!?])|\n")


def split_claims(answer: str) -> list[str]:
    return [c.strip() for c in _CLAIM_SPLIT.split(answer) if c and len(c.strip()) >= 2]


def claim_support(claim: str, passages: Iterable[str]) -> float:
    """Max over passages of the share of the claim's char bigrams found in that passage."""
    grams = set(char_ngrams(normalize_for_match(claim), 2))
    if not grams:
        return 1.0
    best = 0.0
    for p in passages:
        pg = set(char_ngrams(normalize_for_match(p), 2))
        best = max(best, len(grams & pg) / len(grams))
    return best


def faithfulness(answer: str, passages: Sequence[str]) -> tuple[float, list[dict[str, object]]]:
    """Lexical grounding: share of answer claims whose bigrams are >= 80% in one passage.

    Limitation: surface overlap, not entailment. A paraphrased but correct claim can be
    marked unsupported, and a claim that reuses context words with a changed meaning
    (e.g. a negation) can be marked supported.
    """
    claims = split_claims(answer)
    if not claims:
        return 1.0, []
    details = []
    for c in claims:
        s = claim_support(c, passages)
        details.append({"claim": c, "support": round(s, 3), "supported": s >= SUPPORT_THRESHOLD})
    return sum(1 for d in details if d["supported"]) / len(details), details


# --- aggregation -----------------------------------------------------------------

def percentile(values: Sequence[float], p: float) -> float:
    """Linear-interpolated percentile (same convention as numpy's default)."""
    if not values:
        raise ValueError("empty")
    xs = sorted(values)
    pos = (len(xs) - 1) * p / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def mean(values: Iterable[float | None]) -> float | None:
    xs = [v for v in values if v is not None]
    return sum(xs) / len(xs) if xs else None
