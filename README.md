# Kensa AI — Japanese LLM Reliability Benchmark

**Evaluate. Compare. Explain. Improve.**

Kensa AI (検査, "inspection") is an open-source evaluation and error-analysis workbench for
retrieval-augmented generation (RAG) over **Japanese** documents. It runs two or more RAG
pipelines against the same annotated question set, scores retrieval, answers, citations and
abstention with deterministic metrics, and shows *why* each answer failed, side by side.

> **Status: MVP / portfolio project.** Everything runs offline without API keys. The bundled
> dataset is **synthetic** (fictional company, fictional products) and the default answer
> generator is a **deterministic extractive demo generator, not an LLM**. Results below are
> real measurements of this code on that dataset, nothing more. 日本語の概要は
> [README.ja.md](README.ja.md) を参照してください。

## Contents

- [Why Japanese RAG needs its own benchmark](#why-japanese-rag-needs-its-own-benchmark)
- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Results on the demo dataset](#results-on-the-demo-dataset)
- [Failure cases](#failure-cases)
- [Metrics](#metrics)
- [Using a real LLM](#using-a-real-llm-optional)
- [Limitations](#limitations)
- [Roadmap / future experiments](#roadmap--future-experiments)
- [Documentation](#documentation)

## Why Japanese RAG needs its own benchmark

Most RAG tooling assumes whitespace-delimited text. Japanese breaks that assumption in ways that
silently degrade retrieval and grading:

- **No spaces between words.** A whitespace tokenizer turns a whole sentence into one token.
  In this repo the `bm25-whitespace` negative control scores **Recall@3 = 0%**.
- **Orthographic variants (表記ゆれ).** プリンター / プリンタ, 紙詰まり / かみづまり,
  full-width vs half-width digits, okurigana differences.
- **Terminology variants.** テレワーク / リモートワーク / 在宅勤務, 2FA / 二段階認証.
- **Japanese era dates (和暦).** 令和6年 = 2024. Questions and documents often use different systems.
- **Tables and lists** in business documents, which naive fixed-size chunking cuts apart.
- **Related-term distractors** (e.g. 宿泊費 vs 日当) that share most characters with the right passage.

Kensa tags every question with these categories so you can see *where* a pipeline fails, not
only by how much.

## What it does

- **Pipelines as data.** Chunking (fixed / structure-aware), Japanese normalization, tokenizer
  (character bigrams, Janome morphological analysis, whitespace), BM25, vector search, hybrid
  (RRF), optional rerank and context selection, generator and abstention are all configuration.
  Eight presets ship, including ablations; custom pipelines can be posted as JSON.
- **Reproducible runs.** Every run stores the dataset content hash, full pipeline configs, a
  fingerprint, per-stage timings and every per-question output. Runs are deterministic in demo mode.
- **Deterministic metrics.** Recall@k, MRR, nDCG@5, key-fact accuracy, character F1, lexical
  faithfulness, citation precision / hit rate, abstention accuracy, false-abstention rate,
  latency p50 / p95, and cost only when token counts and prices are actually known (otherwise N/A).
- **Error analysis.** Rule-based classification into 11 error categories. Each finding separates
  the **observed facts** (recorded data) from a **hypothesis** (a diagnostic guess, labelled as such).
- **Dashboard.** Next.js app with overview, run list and detail, new-run form, A/B comparison,
  question-level error analysis with evidence highlighting, dataset explorer and import,
  methodology / limitations, and integrations status.
- **Exports.** JSON, CSV (UTF-8 BOM, formula-injection safe) and a Markdown report generated from
  stored results only.
- **Dataset import.** JSON or JSONL, size-limited, fully validated (every evidence quote must be
  an exact substring of its document) with all errors reported at once.
- **Optional integrations.** OpenAI-compatible or Anthropic LLMs, OpenAI-compatible embeddings,
  PostgreSQL + pgvector, Langfuse tracing. None are required; external calls need an explicit opt-in per run.

## Architecture

```mermaid
flowchart LR
    subgraph UI["Next.js dashboard (frontend/)"]
        P1[Overview] --- P2[Runs / New run]
        P2 --- P3[Compare]
        P3 --- P4[Error analysis]
        P4 --- P5[Dataset explorer]
    end

    subgraph API["FastAPI (backend/kensa/api)"]
        R1["/api/datasets"]
        R2["/api/evaluations"]
        R3["/api/dashboard, /api/integrations"]
    end

    subgraph Core["Evaluation core (backend/kensa)"]
        D[data: schema + validation]
        PL["pipeline: chunk → normalize → BM25 / vector / hybrid → rerank → generate"]
        EV["evaluation: runner, metrics, error classifier, report"]
    end

    subgraph Store["Storage"]
        DB[(SQLite or PostgreSQL)]
        VS[(in-memory vectors or pgvector)]
    end

    subgraph Opt["Optional, opt-in"]
        LLM[LLM provider<br/>OpenAI-compatible / Anthropic]
        EMB[Embedding provider]
        LF[Langfuse]
    end

    UI -->|HTTP JSON| API
    API --> D & EV
    EV --> PL
    PL --> VS
    EV --> DB
    D --> DB
    PL -.->|allow_external_providers| LLM & EMB
    EV -.-> LF
    CLI["CLI: python -m kensa.cli run"] --> EV
```

More detail, including the request lifecycle of a run, is in [docs/architecture.md](docs/architecture.md).

## Quick start

Requirements: Python 3.11+, Node.js 20+ (22 recommended). No API keys.

```bash
# Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn kensa.api.main:app --port 8000      # http://localhost:8000/docs

# Frontend (second terminal)
cd frontend
npm ci
npm run dev                                           # http://localhost:3000
```

Open http://localhost:3000 and click **Run sample benchmark**. A two-pipeline run over the 41
demo questions finishes in a few seconds.

Command-line run (writes `report.md`, `results.csv`, `results.json`):

```bash
cd backend
.venv/bin/python -m kensa.cli presets
.venv/bin/python -m kensa.cli run --pipelines baseline improved --out ../docs/results/local
```

Docker (PostgreSQL + pgvector, backend, frontend):

```bash
docker compose up --build    # dashboard on :3000, API on :8000
```

Tests:

```bash
cd backend && .venv/bin/pytest                        # pgvector tests skip without a database
KENSA_TEST_POSTGRES_URL=postgresql+psycopg://kensa:kensa@localhost:5432/kensa_test .venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/mypy kensa
cd ../frontend && npm run lint && npm run build
```

## Results on the demo dataset

> **Real measurements, synthetic data, no LLM.** Run `d0b42dd66dac`, 2026-10-28, fingerprint
> `b523962f406d5464`, dataset `demo-ja-v1` (hash `4fd85199780e86e9`, 41 questions: 34 answerable,
> 7 unanswerable), Kensa 0.1.0, extractive demo generator. Full report:
> [docs/results/baseline-vs-improved/report.md](docs/results/baseline-vs-improved/report.md).
> Regenerate with the CLI command above; the numbers are deterministic except latency.

| Metric | A · Baseline BM25 | B · Hybrid + rerank + abstention |
|---|---|---|
| Recall@3 | 88.2% | 100.0% |
| MRR | 0.802 | 0.966 |
| nDCG@5 | 0.832 | 0.963 |
| Answer accuracy (answerable) | 50.0% | 67.6% |
| Overall accuracy (incl. abstention) | 41.5% | 63.4% |
| Citation precision | 29.4% | 96.4% |
| Abstention accuracy (unanswerable) | 0.0% | 42.9% |
| **False abstention rate** | **0.0%** | **17.6%** |
| Latency p50 / p95 per query | 3.0 / 5.9 ms | 6.3 / 8.8 ms |
| Index build | 3.3 ms | 466 ms |
| Cost | N/A (no LLM) | N/A (no LLM) |

**B does not win everywhere.** Per question: both correct 16, only A 1, only B 10, both wrong 14.
B refuses 6 answerable questions that A answered or could have answered (false abstention 17.6%),
still answers 4 of 7 unanswerable questions, and neither pipeline answers either list question
correctly. B's index build is two orders of magnitude slower because of Janome tokenization.

Ablations of B (run `d368c24d813b`, [report](docs/results/ablation/report.md)):

| Variant of B | Recall@3 | Answer acc. | Overall acc. | Abstention acc. |
|---|---|---|---|---|
| B (full) | 100.0% | 67.6% | 63.4% | 42.9% |
| without Japanese normalization / expansion | 100.0% | 50.0% | 46.3% | 28.6% |
| without rerank | 97.1% | 58.8% | 56.1% | 42.9% |
| without abstention | 100.0% | **73.5%** | 61.0% | 0.0% |

Removing abstention *raises* answer accuracy on answerable questions; abstention trades answers
for refusals. Note also that normalization helps answers far more than retrieval here, and the
query-expansion dictionary was written by the same author as the questions (a bias, see
limitations). Retrieval-only variants (run `188a8bb02c51`,
[report](docs/results/retrieval-variants/report.md)): BM25 over Janome words 94.1% Recall@3,
character-bigram BM25 88.2%, local char n-gram vectors alone 79.4%, whitespace BM25 0.0%.

## Failure cases

Taken from the run above; open them in the dashboard under **Error analysis**.

- **q023, both wrong.** "深夜に移動するとき、事前承認なしでタクシーを使えますか？" Both pipelines
  retrieve the right passage at rank 1 but extract the general rule (上記以外の理由で…事前承認を得なければならない)
  instead of the late-night exception. The classifier labels this `irrelevant_context` for A (answer taken
  from a chunk that does not cover the evidence) and `answer_mismatch` for B (right chunk, wrong sentence).
- **q002, B wrong (`unnecessary_abstention`).** Retrieval is correct (rank 1), but the best answer unit
  covers too few query terms for B's 0.5 abstention threshold, so B refuses. A answers from the wrong chunk.
- **u001–u004, both wrong (`failure_to_abstain`).** Unanswerable questions adjacent to the corpus
  (e.g. 海外出張の日当, 介護休業) share enough vocabulary with real passages to clear B's threshold.
- **q022 (list), both wrong.** A returns the list's lead sentence (次の場合に慶弔休暇を取得することができる)
  rather than the item; B abstains. The extractive generator picks one unit, which suits lists badly.
- **q017, A: a false `evaluation_limitation` flag.** A is marked incorrect with character F1 0.56, so
  Kensa flags a possible paraphrase. Manual review shows A is genuinely wrong (it states the opposite rule).
  The flag is a heuristic and is surfaced as such.

## Metrics

| Metric | Definition (short) |
|---|---|
| Recall@k | Share of annotated evidence spans covered (≥ 50% of characters) by the top-k chunks. Answerable only. |
| MRR | 1 / rank of the first relevant chunk (0 if none in top 10). |
| nDCG@5 | Binary relevance, log2 discount. |
| Answer accuracy | All key facts (each with accepted alternatives) appear in the normalized answer. |
| Overall accuracy | Answerable: answer accuracy. Unanswerable: the system abstained. |
| Character F1 | Character-level F1 vs reference answer after normalization (soft signal). |
| Faithfulness (lexical) | Share of answer claims whose bigrams are ≥ 80% contained in one context chunk. Not entailment. |
| Citation precision / hit | Share of cited chunks that cover evidence / whether any does. |
| Abstention accuracy | Share of unanswerable questions where the system abstained. |
| False abstention rate | Share of answerable questions where the system abstained. |
| Latency p50 / p95 | Wall clock per query; N/A below 5 / 20 samples. |
| Cost | Only when the provider reports tokens **and** prices are configured; otherwise N/A. |

Full definitions and rationale: [docs/methodology.md](docs/methodology.md). No LLM-as-judge is used.

## Using a real LLM (optional)

```bash
# Anthropic
pip install -e ".[llm]"
export KENSA_LLM_PROVIDER=anthropic KENSA_LLM_MODEL=claude-opus-5-5 KENSA_LLM_API_KEY=...
# or any OpenAI-compatible endpoint (OpenAI, Azure, vLLM, Ollama, ...)
export KENSA_LLM_PROVIDER=openai_compatible KENSA_LLM_BASE_URL=https://.../v1 KENSA_LLM_MODEL=... KENSA_LLM_API_KEY=...
# OpenRouter (any model on openrouter.ai; the billed cost of each call is recorded from usage.cost)
export KENSA_LLM_PROVIDER=openai_compatible KENSA_LLM_BASE_URL=https://openrouter.ai/api/v1 \
       KENSA_LLM_MODEL=google/gemini-2.5-flash-lite KENSA_LLM_API_KEY=...
python -m kensa.cli run --pipelines baseline improved baseline-llm improved-llm --allow-external --out out/
```

The presets `baseline-llm` and `improved-llm` keep the retrieval of A and B and let the LLM write the answer.
You can also create a custom pipeline with `"generation": {"provider": "llm"}` and tick **Allow sending questions and document text to the configured external provider**
for that run (or pass `--allow-external` to the CLI). Questions and retrieved passages are sent to
the provider only for runs that opt in; runs that used an external model are labelled in the UI and
report. Keys are read from the environment and never logged or returned by the API.

## Limitations

- The dataset is small (5 documents, 41 questions), synthetic, and written by one author, who also
  wrote the query-expansion dictionary. There is no held-out split. Results do not generalise.
- The default generator is extractive and rule-based; it says nothing about LLM behaviour, and its
  lexical faithfulness is 100% by construction.
- The local embedder is hashed character n-grams, not a semantic model.
- Answer grading is key-fact string matching after normalization: it can miss correct paraphrases
  and accept a fact found in the wrong line. Such cases are flagged as `evaluation_limitation` when detectable.
- Error categories come from deterministic rules; hypotheses are guesses, not verified root causes.
- Single-process background runner; one run at a time by default; no auth (do not expose publicly as is).

## Roadmap / future experiments

1. Larger, independently annotated Japanese corpus (with a held-out split) and inter-annotator agreement.
2. Run the same protocol with 2–3 real LLMs and semantic embeddings; add an NLI-based faithfulness check
   alongside the lexical one and measure how often they disagree.
3. Multi-unit answers for list questions; abstention-threshold sweeps with precision/recall curves.
4. Statistical significance (paired bootstrap / McNemar) for A/B comparisons.
5. Auth, a job queue and Alembic migrations before any multi-user deployment.

## Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Components, run lifecycle, key decisions |
| [docs/methodology.md](docs/methodology.md) | Evaluation protocol, metric definitions, error taxonomy |
| [docs/dataset-schema.md](docs/dataset-schema.md) | Dataset format and annotation guide |
| [docs/reproducibility.md](docs/reproducibility.md) | Fingerprints, determinism, re-running results |
| [docs/deployment.md](docs/deployment.md) | Environment variables, database, deployment, health checks |
| [docs/report-template.md](docs/report-template.md) | Technical report template |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development workflow |
| [career/](career/) | Demo script, portfolio description, CV bullet and outreach templates |

## License

MIT, chosen so that companies and researchers can reuse the evaluation code and the synthetic
dataset without friction. The demo dataset is original work written for this project and is
released under the same license. See [LICENSE](LICENSE).
