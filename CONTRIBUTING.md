# Contributing to Kensa AI

Thanks for your interest. Kensa is a small evaluation tool; contributions that make its measurements
more trustworthy are the most valuable.

## Development setup

```bash
make install        # backend venv with dev extras + frontend npm ci
make backend        # API on :8000 (auto-reload)
make frontend       # dashboard on :3000
```

## Before opening a pull request

```bash
make lint           # ruff, mypy, eslint, tsc
make test           # pytest (pgvector tests skip without a database)
make pgtest         # optional: pgvector tests against KENSA_TEST_POSTGRES_URL
cd frontend && npm run build
```

CI runs the same checks plus an offline benchmark smoke run.

## Ground rules

- **No fabricated numbers.** Results in docs must come from a run you can reproduce with a command in
  the PR description. Regenerate `docs/results/` with the CLI rather than editing tables by hand.
- **Label things.** Synthetic data, mocked providers and illustrative examples must be labelled as such.
- **Tests and the demo must work offline.** Do not add a dependency on an API key or network access to
  the default path. External providers stay opt-in.
- **Metric changes are breaking changes.** If you change a metric or threshold, update
  `docs/methodology.md`, bump the version, and note that old and new runs are not comparable.
- **Datasets:** follow `docs/dataset-schema.md`; state the license; never include personal data.
- **Secrets:** never commit keys; use `.env` (git-ignored) and `.env.example` placeholders.

## Adding a pipeline preset

Add a `PipelineConfig` to `backend/kensa/pipeline/config.py`, describe what differs in its `description`,
add it to `PRESETS`, and add a test if it exercises a new code path.

## Adding a question category

Add it to `KNOWN_CATEGORIES` in `backend/kensa/data/schema.py` and to the table in `docs/methodology.md`.

## Commit style

Small, focused commits with an imperative subject line ("Add nDCG@10 to summaries").
