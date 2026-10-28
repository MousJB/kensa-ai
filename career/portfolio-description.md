# Portfolio description

## Short (one line)

Kensa AI: an open-source workbench that benchmarks and explains RAG pipelines on Japanese documents
(FastAPI, Next.js, PostgreSQL/pgvector).

## Medium (one paragraph)

Kensa AI evaluates retrieval-augmented generation over Japanese text, where whitespace tokenization,
orthographic variants (表記ゆれ), Japanese era dates and tables break common RAG defaults. It runs several
pipeline configurations on the same annotated questions, scores retrieval, answers, citations and abstention
with deterministic metrics, and classifies each failure into categories that separate observed facts from
hypotheses. It includes a synthetic Japanese benchmark (5 documents, 41 questions, clearly labelled), a
reproducible runner with fingerprints, a Next.js dashboard for comparison and error analysis, JSON/CSV/Markdown
exports, dataset import with validation, optional LLM/pgvector/Langfuse integrations, Docker and CI. On the
synthetic set, a hybrid pipeline with Japanese normalization raised Recall@3 from 88% to 100% and answer
accuracy from 50% to 68% over a BM25 baseline, at the cost of a 17.6% false-abstention rate; these are
measurements of an extractive demo generator, not of an LLM.

## Technical highlights

- Japanese text handling: NFKC, long-vowel folding, era→Western conversion, Janome and character n-gram
  tokenizers, structure-aware chunking that keeps tables and lists intact.
- Retrieval: BM25, pluggable vector stores (in-memory, pgvector), RRF hybrid, heuristic rerank, abstention.
- Evaluation: Recall@k, MRR, nDCG, key-fact accuracy, lexical faithfulness, citation precision, abstention and
  false-abstention rates, latency percentiles with minimum sample sizes, cost only when measurable.
- Engineering: typed Python (mypy), 69 backend tests including pgvector, offline-by-default design, explicit
  opt-in for sending data to external providers, upload validation and limits.

*Before publishing: update numbers from your latest run and link the repository only after you have
published it yourself.*
