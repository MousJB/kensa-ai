"""Rule-based error classification.

Every finding separates *observed* facts (read from the recorded result) from a
*hypothesis* about the cause. Hypotheses are plausible explanations, not verified
causal claims.
"""

from __future__ import annotations

from kensa.evaluation.records import ErrorFinding, QuestionResult

ERROR_CATEGORIES: dict[str, str] = {
    "failure_to_abstain": "Answered a question the corpus cannot answer",
    "unnecessary_abstention": "Abstained although the corpus contains the answer",
    "retrieval_miss": "No retrieved chunk covers the expected evidence",
    "poor_ranking": "Expected evidence was retrieved but ranked outside the generator context",
    "irrelevant_context": "Expected evidence was in context but the answer came from another chunk",
    "answer_mismatch": "Answer taken from the right chunk but key facts are missing",
    "incorrect_citation": "No cited chunk covers the expected evidence",
    "unsupported_claim": "Some answer claims are not lexically supported by the retrieved context",
    "excessive_latency": "End-to-end latency above the run's threshold",
    "provider_error": "The generation provider failed or returned invalid structured output",
    "evaluation_limitation": "The automatic metric may be wrong for this case",
}

PRIORITY = list(ERROR_CATEGORIES)


def classify(r: QuestionResult, latency_threshold_ms: float) -> list[ErrorFinding]:
    s = r.scores
    out: list[ErrorFinding] = []
    ctx = [x for x in r.retrieved if x.in_context]

    if r.provider_error:
        out.append(ErrorFinding(category="provider_error", observed=[r.provider_error]))

    if not r.answerable:
        if not r.abstained and not r.provider_error:
            out.append(ErrorFinding(
                category="failure_to_abstain",
                observed=["The question is annotated as unanswerable.", "The pipeline returned an answer."]
                + ([f"Evidence score {r.evidence_score:.2f}."] if r.evidence_score is not None else []),
                hypothesis="Retrieved passages share vocabulary with the question (related topic), "
                "so lexical evidence looked sufficient; an abstention rule (or a stricter threshold) is needed.",
            ))
    elif r.abstained:
        obs = ["The question is answerable from the corpus.", "The pipeline abstained."]
        if r.evidence_score is not None:
            obs.append(f"Evidence score {r.evidence_score:.2f} was below the abstention threshold.")
        obs.append("Expected evidence was in the context." if s.gold_in_context else "Expected evidence was NOT in the context.")
        out.append(ErrorFinding(
            category="unnecessary_abstention", observed=obs,
            hypothesis=("The answer wording differs from the question wording, so term coverage stayed low "
                        "even though the right passage was available." if s.gold_in_context else
                        "Retrieval did not surface the evidence, so abstaining was a reasonable fallback."),
        ))
    elif not s.answer_correct and not r.provider_error:
        source = set(r.source_chunk_ids)
        gold_ids = {x.chunk_id for x in r.retrieved if x.relevant}
        if s.gold_rank is None:
            out.append(ErrorFinding(
                category="retrieval_miss",
                observed=[f"None of the {len(r.retrieved)} retrieved chunks covers the expected evidence.",
                          f"Top-ranked chunk: {r.retrieved[0].chunk_id} ({r.retrieved[0].section or 'no section'})."
                          if r.retrieved else "Nothing was retrieved."],
                hypothesis="Query terms do not match the evidence wording (variant spelling, synonym or "
                "paraphrase), or the evidence was split across chunks.",
            ))
        elif not s.gold_in_context:
            out.append(ErrorFinding(
                category="poor_ranking",
                observed=[f"Expected evidence first appears at rank {s.gold_rank}.",
                          f"Only the top {len(ctx)} chunks were given to the generator."],
                hypothesis="Distractor chunks with stronger lexical overlap outranked the evidence.",
            ))
        elif source and not (source & gold_ids):
            out.append(ErrorFinding(
                category="irrelevant_context",
                observed=[f"Expected evidence was in context (rank {s.gold_rank}).",
                          f"The answer was taken from {', '.join(sorted(source))}, which does not cover it."],
                hypothesis="Another context chunk matched the question wording better than the evidence did "
                "(e.g. a general rule instead of the exception asked about).",
            ))
        else:
            obs = [f"The answer was taken from a chunk that covers the expected evidence (rank {s.gold_rank}).",
                   f"Key-fact recall {s.key_fact_recall:.2f}."]
            out.append(ErrorFinding(
                category="answer_mismatch", observed=obs,
                hypothesis="The generator picked a different sentence of the right passage, or the answer "
                "needs facts from more than one sentence.",
            ))
        if s.char_f1 is not None and s.char_f1 >= 0.5:
            out.append(ErrorFinding(
                category="evaluation_limitation",
                observed=[f"Marked incorrect, but character F1 with the reference is {s.char_f1:.2f}."],
                hypothesis="The answer may be a correct paraphrase that the key-fact check does not recognise; "
                "review manually.",
            ))

    if r.answerable and s.answer_correct and s.gold_rank is None:
        out.append(ErrorFinding(
            category="evaluation_limitation",
            observed=["Key facts matched, but no retrieved chunk covers the annotated evidence."],
            hypothesis="The fact may also appear elsewhere in the corpus (annotation gap) or the match is "
            "coincidental (e.g. a short number such as '2日').",
        ))

    if r.answerable and not r.abstained and s.citation_hit is False and not r.provider_error:
        out.append(ErrorFinding(
            category="incorrect_citation",
            observed=[f"Cited: {', '.join(r.citations) or 'nothing'}.", "No cited chunk covers the expected evidence."],
        ))

    if not r.abstained and s.faithfulness is not None and s.faithfulness < 1.0:
        bad = [d["claim"] for d in s.faithfulness_details if not d["supported"]]
        out.append(ErrorFinding(
            category="unsupported_claim",
            observed=[f"Faithfulness {s.faithfulness:.2f}.", *[f"Unsupported: {c}" for c in bad[:3]]],
            hypothesis="Lexical check only: the claim may be a paraphrase (false alarm) or a hallucination.",
        ))

    if r.total_ms > latency_threshold_ms:
        out.append(ErrorFinding(
            category="excessive_latency",
            observed=[f"Total {r.total_ms:.0f} ms > threshold {latency_threshold_ms:.0f} ms."],
        ))

    out.sort(key=lambda f: PRIORITY.index(f.category))
    return out
