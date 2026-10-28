"""Deterministic extractive demo generator — NOT an LLM.

It splits the context into answer units (sentences, list items, table rows), scores
each unit by *query-term coverage* (see kensa.text.query.coverage) and returns the
best unit verbatim. Table rows are scored together with their table header row so
that column names (e.g. 大阪市) can match.

Because it copies text from the context, its faithfulness is high by construction;
faithfulness numbers are only informative for real LLM generators.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from kensa.generation.base import ABSTAIN_TEXT, GenerationConfig, GenerationResult, StructuredAnswer
from kensa.retrieval.chunking import Chunk
from kensa.text.query import AnalyzedQuery, coverage
from kensa.text.tokenize import text_units

_SEP_ROW = re.compile(r"^\|\s*:?-{2,}")
_SENT_SPLIT = re.compile(r"(?<=[。！？!?])")


def answer_units(chunk: Chunk) -> list[tuple[str, str]]:
    """Return (answer_text, scoring_text) units of a chunk in document order."""
    units: list[tuple[str, str]] = []
    lines = chunk.index_text.split("\n")
    n_prefix = len(lines) - len(chunk.text.split("\n"))
    header = ""
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("|"):
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if _SEP_ROW.match(nxt):
                header = s
                continue
            if _SEP_ROW.match(s):
                continue
        else:
            header = "" if s else header
        if i < n_prefix or not s or s.startswith("#"):
            continue
        if s.startswith("|"):
            units.append((s, f"{header}\n{s}" if header else s))
        else:
            for sent in _SENT_SPLIT.split(s):
                sent = sent.strip()
                if sent:
                    units.append((sent, sent))
    return units


class ExtractiveDemoGenerator:
    name = "extractive-demo"
    external = False

    def generate(
        self, question: str, query: AnalyzedQuery, context: list[Chunk], cfg: GenerationConfig,
        normalize_fn: Callable[[str], str],
    ) -> GenerationResult:
        scored: list[tuple[float, int, int, str, str]] = []
        for rank, ch in enumerate(context):
            for pos, (ans, scoring) in enumerate(answer_units(ch)):
                score = coverage(query, text_units(normalize_fn(scoring)))
                scored.append((score, rank, pos, ans, ch.id))
        # Highest coverage; ties broken by retrieval rank, then position (deterministic).
        scored.sort(key=lambda t: (-t[0], t[1], t[2]))
        best = scored[0][0] if scored else 0.0

        if not scored or (cfg.abstain and best < cfg.min_evidence_score):
            return GenerationResult(
                output=StructuredAnswer(answer=ABSTAIN_TEXT, citations=[], abstained=True),
                provider="extractive_demo", model=self.name, is_mock=True, evidence_score=best,
            )

        picked = scored[: cfg.max_answer_units]
        picked.sort(key=lambda t: (t[1], t[2]))
        source_ids = list(dict.fromkeys(t[4] for t in picked))
        citations = [c.id for c in context] if cfg.citation_mode == "all_context" else source_ids
        return GenerationResult(
            output=StructuredAnswer(answer="\n".join(t[3] for t in picked), citations=citations),
            provider="extractive_demo", model=self.name, is_mock=True,
            evidence_score=best, source_chunk_ids=source_ids,
        )
