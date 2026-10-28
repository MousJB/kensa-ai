# CV bullet templates

Use only the bullets that are true for you, and keep the qualifiers. Replace `[...]` with facts you can
back up. Do not claim users, adoption or production impact that has not happened.

**Project: Kensa AI — Japanese RAG evaluation workbench (personal project, [year])**

- Built an open-source evaluation and error-analysis tool for retrieval-augmented generation on Japanese
  documents (Python/FastAPI, Next.js/TypeScript, PostgreSQL + pgvector), runnable fully offline.
- Designed a synthetic Japanese benchmark (5 documents, 41 annotated questions across 10 categories such as
  orthographic variants, era dates, tables and unanswerable questions) with evidence spans validated against
  the source text.
- Implemented deterministic retrieval, answer, citation and abstention metrics and a rule-based error
  classifier that separates observed facts from hypotheses.
- On the synthetic benchmark, measured that a hybrid pipeline with Japanese normalization raised Recall@3
  from 88% to 100% versus a BM25 baseline, while also documenting its 17.6% false-abstention rate.
- Wrote [69] automated tests (pytest, incl. pgvector integration), CI, Docker setup and methodology,
  reproducibility and limitations documentation.

Optional, only if true:

- Evaluated [model names] on [dataset] and found [measured result with n and caveat].
- [Number] people / teams used it for [purpose], [link or reference].
