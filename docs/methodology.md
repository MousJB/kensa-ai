# Methodology and metric definitions

This document describes exactly what Kensa measures. All metrics are deterministic code in
`backend/kensa/evaluation/metrics.py`; no LLM is used as a judge.

## Evaluation protocol

1. A **run** fixes one dataset version (content hash), 1–4 pipeline configurations and the question
   list. Configurations are chosen *before* the run; Kensa never tunes on the evaluated questions.
2. Each pipeline builds its own index from the dataset documents (chunking, normalization, BM25 and/or
   vectors), then answers every question independently.
3. For each question Kensa records: the full ranked candidate list (chunk id, offsets, scores per
   retriever, relevance), the context passed to the generator, the answer, citations, abstention flag,
   per-claim support, per-stage latency, token usage when reported, and error findings.
4. Metrics are aggregated per pipeline, per question category, and pairwise between pipelines.

The bundled demo uses the **extractive demo generator** (it selects the best-matching answer unit from
the context; it is not an LLM). Retrieval, metrics and error analysis are the same code paths an
LLM-backed pipeline would use.

## Relevance

A chunk is **relevant** to a question if it covers at least **50%** of the characters of one annotated
evidence span (`RELEVANCE_MIN_OVERLAP = 0.5`). Evidence spans are located by exact substring match of
the annotated quote in the original document, and chunks keep their original character offsets, so
relevance does not depend on normalization or chunking strategy.

## Retrieval metrics (answerable questions only)

| Metric | Definition |
|---|---|
| Recall@k (k = 1, 3, 5) | Share of the question's evidence spans covered by at least one of the top-k chunks. |
| MRR | 1 / rank of the first relevant chunk in the candidate list; 0 if none is relevant. |
| nDCG@5 | Binary relevance; DCG = Σ 1/log2(rank+1) over relevant chunks in the top 5; ideal = min(#spans, 5) relevant chunks first. Capped at 1. |
| Gold rank | Rank of the first relevant chunk (shown per question). |

Unanswerable questions have no evidence and are excluded from retrieval averages.

## Answer metrics

| Metric | Definition |
|---|---|
| Key-fact recall | Share of annotated key facts present in the normalized answer. Each key fact is a list of accepted alternatives (e.g. `["14,000円", "14000円", "1万4000円"]`). |
| Answer correct | Answerable: key-fact recall = 1 and the system did not abstain. Unanswerable: the system abstained. |
| Answer accuracy | Mean of *answer correct* over answerable questions. |
| Overall accuracy | Mean of *answer correct* over all questions (rewards correct abstention). |
| Exact match | Normalized answer equals the normalized reference after removing punctuation. Strict; reported for completeness. |
| Character F1 | SQuAD-style F1 over the bag of characters of normalized answer vs reference. A softer secondary signal. |

**Matching normalization** (`normalize_for_match`): Unicode NFKC, lowercasing, removal of digit
grouping commas, and whitespace removal. It does not resolve synonyms; synonyms must be listed as
alternatives in `key_facts`.

## Grounding and citations

| Metric | Definition |
|---|---|
| Faithfulness (lexical) | The answer is split into claims at sentence punctuation. A claim is supported if ≥ 80% of its character bigrams occur in a single context passage (`SUPPORT_THRESHOLD = 0.8`). Faithfulness = share of supported claims (1.0 for an abstention). |
| Citation precision | Share of cited chunks that are relevant. Averaged over answerable questions the system answered. |
| Citation hit rate | Share of answered answerable questions where at least one cited chunk is relevant. |

Lexical faithfulness is **not entailment**: a paraphrased correct claim can be marked unsupported, and a
claim that reuses context words with a changed meaning (e.g. a negation) can be marked supported. With
the extractive generator it is 100% by construction, which is why it is reported but not emphasised.

## Abstention

| Metric | Definition |
|---|---|
| Abstention accuracy | Share of unanswerable questions where the system abstained. |
| False abstention rate | Share of answerable questions where the system abstained. |

Both are always reported together: abstention is a trade-off, not a free improvement.

## Latency and cost

- Latency is wall-clock time per question measured in-process (retrieval, rerank, generation, total).
  Index build time is reported separately per pipeline.
- **p50 is reported only with ≥ 5 samples and p95 only with ≥ 20**, otherwise N/A. Percentiles use
  linear interpolation (numpy's default convention).
- **Cost** is computed only when the provider returned token counts *and* both
  `KENSA_LLM_INPUT_PRICE_PER_MTOK` and `KENSA_LLM_OUTPUT_PRICE_PER_MTOK` are configured. Otherwise it is
  N/A. Kensa never estimates tokens or prices.

## Error taxonomy

Each question result is classified by deterministic rules (`backend/kensa/evaluation/classify.py`).
A result can have several findings; the first in the order of `ERROR_CATEGORIES` (failure_to_abstain, unnecessary_abstention, retrieval_miss, … , evaluation_limitation) is its *primary* error. Every finding
lists **observed** facts (taken from the recorded data) and a **hypothesis** (a plausible explanation,
explicitly not a verified cause).

| Category | Rule (simplified) |
|---|---|
| `provider_error` | The generation provider failed or returned invalid structured output. |
| `failure_to_abstain` | Unanswerable question, the system answered. |
| `unnecessary_abstention` | Answerable question, the system abstained. |
| `retrieval_miss` | Wrong answer and no candidate chunk is relevant. |
| `poor_ranking` | Wrong answer; a relevant chunk was retrieved but not in the generator context. |
| `irrelevant_context` | Wrong answer; evidence was in context but the answer came from a non-relevant chunk. |
| `answer_mismatch` | Wrong answer taken from a relevant chunk (wrong sentence, or facts missing). |
| `incorrect_citation` | The system answered but no cited chunk is relevant. |
| `unsupported_claim` | Some answer claims are below the lexical support threshold. |
| `excessive_latency` | Total latency above the run's threshold (default 2,000 ms). |
| `evaluation_limitation` | The automatic grade may be wrong, e.g. marked incorrect but character F1 ≥ 0.5, or key facts matched although no retrieved chunk covers the annotated evidence (coincidental match or annotation gap). |

## Japanese-specific question categories

| Category | What it tests |
|---|---|
| `direct` | Simple lookup (control group). |
| `orthographic_variant` | 表記ゆれ: kanji/kana, long vowel (プリンター/プリンタ), full/half width, okurigana. |
| `terminology_variant` | Synonyms and business terms (テレワーク/在宅勤務, 2FA/二段階認証). |
| `paraphrase` | Question wording differs from the document wording. |
| `date_era` | 和暦 vs Western years (令和6年 = 2024). |
| `table` | Answer is a table row; the header gives the meaning. |
| `list` | Answer is in a bulleted list. |
| `chunk_boundary` | Answer depends on context that fixed-size chunking may split. |
| `related_term_distractor` | A related term appears in a different, wrong passage. |
| `unanswerable` | The corpus does not contain the answer; the system should abstain. |

## What the metrics do not cover

- Semantic correctness of paraphrased answers (only key-fact strings are checked).
- Entailment-level faithfulness, tone, helpfulness, safety.
- Statistical significance: the demo set has 41 questions; differences of a few questions are noise.
- Generalisation: see [limitations in the README](../README.md#limitations).
