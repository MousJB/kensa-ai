# Reproducibility

## What is recorded per run

| Item | Where |
|---|---|
| Dataset id, version and **content hash** (SHA-256 of the canonical dataset JSON, 16 hex chars) | `run.dataset_hash` |
| Full configuration of every pipeline (Pydantic dump) and each config's fingerprint | `run.pipelines` |
| Question ids in evaluation order | `run.settings.question_ids` |
| Embedder name, generator name per pipeline, vector store, Kensa version, metric thresholds | `run.settings` |
| **Run fingerprint**: SHA-256 over dataset hash, pipeline fingerprints and the settings above (latency threshold excluded) | `run.fingerprint` |
| Every per-question record: candidates with scores and offsets, context, answer, citations, claim support, timings, tokens, errors | `kensa_results` / export JSON |

Two runs with the same fingerprint used the same data, the same configurations, the same code
version and the same metric definitions.

## Determinism

In demo mode (extractive generator, local hashing embedder) every score and error category is
deterministic. Verified for this release: re-running the command below on a fresh database gave the
same fingerprint and a report identical to `docs/results/baseline-vs-improved/report.md` apart from
run id, timestamps and latency. **Latency is not deterministic**; it depends on the machine and load.

With an external LLM, outputs can vary between calls even at temperature 0, and providers change
models behind stable names. Record the model id (stored as the generator name) and treat a single
run as one sample.

## Re-running the published results

```bash
cd backend
.venv/bin/pip install -e ".[dev]"
export KENSA_DATABASE_URL=sqlite:///./data/repro.db
.venv/bin/python -m kensa.cli run --pipelines baseline improved --out ../docs/results/repro
diff <(grep -v -i "latency\|ms |\|created\|run \`" ../docs/results/repro/report.md) \
     <(grep -v -i "latency\|ms |\|created\|run \`" ../docs/results/baseline-vs-improved/report.md)
```

Expect the run fingerprint `b523962f406d5464` for this configuration with Kensa 0.1.0 and the default in-memory vector store (the vector store is part of the fingerprint; with pgvector the fingerprint differs but the metrics were identical when checked in the Docker stack). A different
fingerprint means something in the data, configuration, version or thresholds changed.

The three published result sets in `docs/results/` were produced with:

```bash
python -m kensa.cli run --pipelines baseline improved --label "README headline run" --out ../docs/results/baseline-vs-improved
python -m kensa.cli run --pipelines improved improved-no-ja-norm improved-no-rerank improved-no-abstain --label "Ablation" --out ../docs/results/ablation
python -m kensa.cli run --pipelines bm25-janome bm25-whitespace vector-only baseline --label "Retrieval variants" --out ../docs/results/retrieval-variants
```

## Rules we follow to keep comparisons honest

- Pipeline presets were fixed before the published runs; no per-question tuning.
- All configurations in a comparison run on the same dataset hash and question list.
- Reports are generated only from stored results; nothing is typed in by hand.
- Missing measurements (cost without prices, percentiles with too few samples) are shown as N/A.
- The demo dataset has no held-out split, so any tuning on it would overfit; use a separate set for that.
