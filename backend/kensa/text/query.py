"""Query analysis shared by the reranker, the extractive generator and abstention.

A question is reduced to *terms* (content words). With query expansion enabled, a
term that belongs to a variant group is matched by any member of that group.
Coverage of a passage = mean over terms of the best bigram recall of any alternative.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from kensa.text.normalize import NormalizationConfig, normalize
from kensa.text.tokenize import char_ngrams, janome_tokens
from kensa.text.variants import VARIANT_GROUPS


@dataclass
class QueryTerm:
    surface: str
    alternatives: list[str] = field(default_factory=list)


@dataclass
class AnalyzedQuery:
    text: str  # normalized question
    terms: list[QueryTerm]
    expansions: list[str]  # extra strings appended for retrieval (empty if disabled)

    @property
    def retrieval_text(self) -> str:
        return " ".join([self.text, *self.expansions])


def _matched_groups(norm_q: str, cfg: NormalizationConfig) -> list[tuple[str, list[str]]]:
    found: list[tuple[str, list[str]]] = []
    for group in VARIANT_GROUPS:
        members = list(dict.fromkeys(normalize(v, cfg) for v in group))
        hits = [m for m in members if m and m in norm_q]
        if hits:
            found.append((max(hits, key=len), members))
    return found


def analyze_query(question: str, cfg: NormalizationConfig, expand: bool) -> AnalyzedQuery:
    norm_q = normalize(question, cfg)
    groups = _matched_groups(norm_q, cfg) if expand else []
    terms: list[QueryTerm] = []
    covered: set[str] = set()
    for surface, members in groups:
        terms.append(QueryTerm(surface=surface, alternatives=members))
        covered.add(surface)
    rest = norm_q
    for s in sorted(covered, key=len, reverse=True):
        rest = rest.replace(s, " ")  # already represented by an expanded concept
    for w in janome_tokens(rest, drop_question_words=True):
        if w not in {t.surface for t in terms}:
            terms.append(QueryTerm(surface=w, alternatives=[w]))
    expansions = [m for _, members in groups for m in members if m not in norm_q]
    return AnalyzedQuery(text=norm_q, terms=terms, expansions=expansions)


def term_score(alt: str, units: set[str]) -> float:
    grams = set(char_ngrams(alt, 2))
    if not grams:
        return 0.0
    return len(grams & units) / len(grams)


def coverage(query: AnalyzedQuery, units: set[str]) -> float:
    """Fraction of query terms found in a passage (0..1)."""
    if not query.terms:
        return 0.0
    total = sum(max(term_score(a, units) for a in t.alternatives) for t in query.terms)
    return total / len(query.terms)
