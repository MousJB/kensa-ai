# Technical report template

Use this template for a write-up of a Kensa evaluation. Start from the Markdown report the tool generates
(`GET /api/evaluations/{id}/report.md` or `kensa.cli run --out`), which fills sections 2–6 from stored data.
Text in *italics* is guidance; delete it.

---

# [Title: what was compared, on what data]

**Authors:** … · **Date:** … · **Kensa version:** … · **Run id / fingerprint:** … / …

## Abstract

*Three to five sentences: question, setup, main result with numbers, main caveat.*

## 1. Question

*What decision does this evaluation inform? (e.g. "Should we switch our internal-policy assistant from BM25 to hybrid retrieval?")*

## 2. Data

- Dataset id, version, content hash; number of documents and questions (answerable / unanswerable).
- **Synthetic or real?** Source and license of the documents. Who wrote the questions and annotations.
- Category distribution (table).
- Known biases (e.g. the question author also wrote the query-expansion dictionary).

## 3. Systems compared

*One subsection per pipeline: chunking, normalization, retrieval, rerank, generator (model id if an LLM),
abstention. State that settings were fixed before the run, or describe how they were tuned and on which data.*

## 4. Metrics

*List the metrics used and link to docs/methodology.md. Say which metric is primary for the decision and why.*

## 5. Results

- Main metric table (copy from the generated report; do not retype numbers).
- Per-category table.
- Pairwise outcome counts (both correct / only A / only B / both wrong).
- Latency p50/p95 and cost (N/A if unknown, never estimated).

## 6. Error analysis

*Three to five representative questions per failure type. For each: question, expected evidence, what each system
retrieved and answered, the observed facts, and your hypothesis (label it as such). Include at least one case
where the "better" system loses.*

## 7. Threats to validity

- Sample size (with n ≈ 40, one question ≈ 2.5 points); no significance test unless you ran one.
- Annotation quality and agreement.
- Lexical faithfulness and key-fact matching limitations.
- Provider non-determinism and model version drift (if an LLM was used).

## 8. Conclusion and next steps

*What the evidence supports, what it does not, and the next experiment that would reduce the biggest uncertainty.*

## Appendix

- Exact commands, environment, configuration JSON, links to exported JSON/CSV.
