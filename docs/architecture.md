# Architecture

## Components

```mermaid
flowchart TB
    subgraph frontend["frontend/ (Next.js 16, React 19, Tailwind 4, Recharts)"]
        views["src/views/*: overview, runs, new run, compare, errors, dataset, settings"]
        lib["src/lib/api.ts: typed fetch client (NEXT_PUBLIC_KENSA_API_URL)"]
    end

    subgraph api["backend/kensa/api (FastAPI)"]
        sys["routes/system.py: health, integrations, presets, taxonomy"]
        dsr["routes/datasets.py: list, detail, validate, import, export, delete"]
        evr["routes/evaluations.py: create run, status, results, question analysis, exports, report, dashboard"]
    end

    subgraph core["backend/kensa"]
        data["data/: schema, validation, built-in dataset loader"]
        text["text/: normalize, tokenize (char n-grams, Janome), variants, query analysis"]
        retr["retrieval/: chunking, BM25, embeddings, vector stores"]
        gen["generation/: extractive demo, OpenAI-compatible, Anthropic"]
        pipe["pipeline/: PipelineConfig, presets, RagPipeline"]
        evalx["evaluation/: runner, metrics, classify, export"]
        obs["observability/: no-op or Langfuse tracer"]
        store["storage/db.py: SQLAlchemy models"]
    end

    views --> lib --> api
    sys & dsr & evr --> core
    pipe --> text & retr & gen
    evalx --> pipe & data & store & obs
```

## Run lifecycle

```mermaid
sequenceDiagram
    participant UI as Dashboard / CLI
    participant API as FastAPI
    participant R as Runner
    participant P as RagPipeline (per config)
    participant DB as Database

    UI->>API: POST /api/evaluations {dataset_id, pipelines, label, allow_external_providers}
    API->>R: create_run (validate limits, resolve presets, compute fingerprint)
    R->>DB: insert run (status=queued)
    API-->>UI: 202 Accepted + run
    API->>R: background task execute_run
    R->>DB: status=running
    loop each pipeline
        R->>P: build_index(documents)
        loop each question
            R->>P: retrieve → rerank → select context → answer
            R->>R: metrics + error classification
        end
        R->>DB: batch insert results, update progress
    end
    R->>DB: summary (per pipeline, per category, pairwise), status=completed
    UI->>API: GET /api/evaluations/{id} (polls until completed)
```

## Key decisions

| Decision | Why |
|---|---|
| **Pipelines are Pydantic configs, not code.** | Runs become reproducible and diffable; the fingerprint is a hash of the config. New variants need no code. |
| **Offline by default.** Extractive generator, local hashing embedder, SQLite, in-memory vectors. | The demo and the full test suite run with no keys and no network. External providers are opt-in per run. |
| **Character offsets everywhere.** | Chunks keep offsets into the original text, so relevance is computed against annotated evidence spans independent of normalization or chunking. |
| **Deterministic metrics, no LLM judge.** | Cheap, reproducible and inspectable. Known weaknesses (paraphrases) are surfaced as `evaluation_limitation` instead of hidden. |
| **Observed vs hypothesis in error findings.** | Rule-based diagnosis can be wrong; keeping facts and guesses apart avoids over-claiming. |
| **Two genuinely different presets.** | Baseline (fixed chunks, char-bigram BM25, no abstention) and Improved (structure-aware chunks, Japanese normalization, hybrid RRF, rerank, abstention) trade off differently; Improved has a non-zero false-abstention rate and a much slower index build. |
| **Character bigrams and Janome both available.** | Bigrams are robust and dependency-free; Janome (pure Python) gives word-level BM25. A whitespace tokenizer is kept as a negative control. |
| **pgvector optional behind a `VectorStore` protocol.** | Local development needs no database server; PostgreSQL + pgvector is the production path and is covered by its own tests. |
| **Background tasks in-process, one run at a time.** | Enough for an MVP; interrupted runs are marked failed on startup. A real job queue is on the roadmap. |
| **Schema via `create_all`.** | No migrations framework yet; acceptable for a single-version MVP (see deployment docs). |

## Japanese text processing

- **Normalization** (configurable per pipeline): NFKC (full/half width), lowercase, digit grouping
  commas, word-final long-vowel folding (プリンター → プリンタ), Japanese era → Western year (令和6年 → 2024年),
  optional hiragana/katakana folding.
- **Query analysis**: known variant surfaces from a small dictionary (`text/variants.py`) are matched first,
  then the rest is tokenized with Janome; query expansion adds the other members of each variant group.
  The dictionary was written by the dataset author, which biases results toward pipelines that use it.
- **Chunking**: `fixed` (N characters, optional overlap) or `structure` (splits on Markdown headings,
  keeps tables and lists intact, prefixes the heading path, max size).

## Data model

Tables (`backend/kensa/storage/db.py`): `kensa_datasets` (full dataset JSON, hash, built-in flag),
`kensa_runs` (configs, settings, fingerprint, status, progress, summary), `kensa_results` (one row per
question × pipeline with the full record as JSON), and `kensa_chunk_embeddings_<dim>` (created on demand, keyed by an index key derived from the pipeline and dataset) when pgvector is used.
