"""Reproducible evaluation runner.

A run evaluates 1..N pipeline configurations on the same questions of one dataset
version and stores every per-question record. Retrieval, generation (in demo mode),
metrics and error categories are deterministic: two runs with the same fingerprint
produce identical scores; only latency differs.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from collections import Counter, defaultdict
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select

from kensa import __version__
from kensa.config import Settings
from kensa.data.builtin import builtin_datasets
from kensa.data.schema import Dataset, resolve_evidence
from kensa.evaluation import metrics as M
from kensa.evaluation.classify import classify
from kensa.evaluation.records import QuestionResult, RetrievedRecord, Scores
from kensa.generation.base import Generator
from kensa.generation.extractive import ExtractiveDemoGenerator
from kensa.observability.tracing import Tracer, get_tracer
from kensa.pipeline.config import PRESETS, PipelineConfig
from kensa.pipeline.pipeline import RagPipeline, VectorStoreFactory, memory_store_factory
from kensa.retrieval.embeddings import EmbeddingProvider, LocalHashingEmbedder, OpenAICompatibleEmbedder
from kensa.storage.db import Database, DatasetRow, ResultRow, RunRow, utcnow
from kensa.text.tokenize import janome_tokens

log = logging.getLogger("kensa.runner")

P50_MIN_N = 5
P95_MIN_N = 20


class RunRequest(BaseModel):
    dataset_id: str = "demo-ja-v1"
    pipelines: list[str | PipelineConfig] = Field(
        default_factory=lambda: list[str | PipelineConfig](["baseline", "improved"]), min_length=1
    )
    question_ids: list[str] | None = None
    label: str | None = Field(default=None, max_length=200)
    latency_threshold_ms: float = Field(default=2000, gt=0, le=600_000)
    allow_external_providers: bool = Field(
        default=False,
        description="Must be true to send corpus text to a configured external LLM/embedding provider.",
    )


class RunError(ValueError):
    """Invalid run request (reported to the API client as 4xx)."""


# --- dataset / provider resolution ----------------------------------------------

def get_dataset(db: Database, dataset_id: str) -> Dataset | None:
    if dataset_id in builtin_datasets():
        return builtin_datasets()[dataset_id]
    with db.session() as s:
        row = s.get(DatasetRow, dataset_id)
        return Dataset.model_validate(row.payload) if row else None


def build_embedder(settings: Settings, allow_external: bool) -> EmbeddingProvider:
    if settings.embedding_provider == "local_hashing":
        return LocalHashingEmbedder()
    ok, reason = settings.embedding_status()
    if not ok:
        raise RunError(f"Embedding provider unavailable: {reason}")
    if not allow_external:
        raise RunError("An external embedding provider is configured; set allow_external_providers=true "
                       "to send corpus text to it, or set KENSA_EMBEDDING_PROVIDER=local_hashing.")
    key = settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else None
    return OpenAICompatibleEmbedder(settings.embedding_base_url, settings.embedding_model or "", key)


def build_generator(cfg: PipelineConfig, settings: Settings, allow_external: bool) -> Generator:
    if cfg.generation.provider == "extractive_demo":
        return ExtractiveDemoGenerator()
    ok, reason = settings.llm_status()
    if not ok:
        raise RunError(f"Pipeline '{cfg.id}' requests an LLM but none is available: {reason}")
    if not allow_external:
        raise RunError(f"Pipeline '{cfg.id}' uses an external LLM; set allow_external_providers=true to allow "
                       "sending questions and context to the provider.")
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
    if settings.llm_provider == "anthropic":
        from kensa.generation.llm import AnthropicGenerator

        try:
            return AnthropicGenerator(settings.llm_model or "", key, settings.llm_timeout_s)
        except ImportError as e:
            raise RunError("The 'anthropic' package is not installed (pip install '.[llm]').") from e
    from kensa.generation.llm import OpenAICompatibleGenerator

    return OpenAICompatibleGenerator(settings.llm_base_url, settings.llm_model or "", key, settings.llm_timeout_s)


def resolve_pipelines(items: list[str | PipelineConfig], max_n: int) -> list[PipelineConfig]:
    if len(items) > max_n:
        raise RunError(f"At most {max_n} pipelines per run.")
    out: list[PipelineConfig] = []
    for it in items:
        if isinstance(it, str):
            if it not in PRESETS:
                raise RunError(f"Unknown pipeline preset '{it}'. Available: {', '.join(PRESETS)}")
            out.append(PRESETS[it])
        else:
            out.append(it)
    ids = [p.id for p in out]
    if len(set(ids)) != len(ids):
        raise RunError("Pipeline ids within a run must be unique.")
    return out


# --- run lifecycle ------------------------------------------------------------------

def create_run(db: Database, req: RunRequest, settings: Settings) -> RunRow:
    ds = get_dataset(db, req.dataset_id)
    if ds is None:
        raise RunError(f"Unknown dataset '{req.dataset_id}'.")
    pipelines = resolve_pipelines(req.pipelines, settings.max_pipelines_per_run)
    qids = [q.id for q in ds.questions]
    if req.question_ids is not None:
        unknown = sorted(set(req.question_ids) - set(qids))
        if unknown:
            raise RunError(f"Unknown question ids: {', '.join(unknown[:10])}")
        qids = [q for q in qids if q in set(req.question_ids)]
        if not qids:
            raise RunError("question_ids selects no questions.")
    if len(qids) > settings.max_questions_per_run:
        raise RunError(f"Run would evaluate {len(qids)} questions; the limit is {settings.max_questions_per_run}.")
    embedder = build_embedder(settings, req.allow_external_providers)
    generators = [build_generator(p, settings, req.allow_external_providers) for p in pipelines]
    external_calls = len(qids) * sum(1 for g in generators if g.external)
    if external_calls > settings.max_external_calls_per_run:
        raise RunError(f"Run would make {external_calls} external LLM calls; the limit is "
                       f"{settings.max_external_calls_per_run} (KENSA_MAX_EXTERNAL_CALLS_PER_RUN).")

    with db.session() as s:
        active = s.scalars(select(RunRow).where(RunRow.status.in_(["queued", "running"]))).all()
        if len(active) >= settings.max_concurrent_runs:
            raise RunError("Another evaluation is already running; wait for it to finish.")
        run_settings = {
            "question_ids": qids,
            "latency_threshold_ms": req.latency_threshold_ms,
            "allow_external_providers": req.allow_external_providers,
            "embedder": embedder.name,
            "generators": {p.id: g.name for p, g in zip(pipelines, generators, strict=True)},
            "vector_store": settings.vector_store,
            "kensa_version": __version__,
            "relevance_min_overlap": M.RELEVANCE_MIN_OVERLAP,
            "support_threshold": M.SUPPORT_THRESHOLD,
        }
        fp_src = json.dumps({
            "dataset": ds.content_hash(), "pipelines": [p.fingerprint() for p in pipelines],
            **{k: v for k, v in run_settings.items() if k not in ("latency_threshold_ms",)},
        }, sort_keys=True)
        row = RunRow(
            id=uuid.uuid4().hex[:12],
            label=req.label,
            status="queued",
            dataset_id=ds.id,
            dataset_version=ds.version,
            dataset_hash=ds.content_hash(),
            fingerprint=hashlib.sha256(fp_src.encode()).hexdigest()[:16],
            pipelines=[p.model_dump(mode="json") for p in pipelines],
            settings=run_settings,
            total=len(qids) * len(pipelines),
        )
        s.add(row)
    return row


def _vector_factory(db: Database, settings: Settings) -> VectorStoreFactory:
    if settings.vector_store == "pgvector":
        if not settings.is_postgres:
            raise RunError("KENSA_VECTOR_STORE=pgvector requires a PostgreSQL KENSA_DATABASE_URL.")
        from kensa.retrieval.vector_store import PgVectorStore

        return lambda key, dim: PgVectorStore(db.engine, key, dim)
    return memory_store_factory


def evaluate_question(run_id: str, pipe: RagPipeline, ds: Dataset, qid: str, settings: Settings,
                      latency_threshold_ms: float, tracer: Tracer) -> QuestionResult:
    q = next(x for x in ds.questions if x.id == qid)
    spans = resolve_evidence(ds, q)
    with tracer.trace(name=f"{pipe.cfg.id}:{qid}", metadata={"run_id": run_id, "pipeline": pipe.cfg.id}) as tr:
        out = pipe.answer(q.question)
        tr.record(out)
    gen = out.generation
    cited = set(gen.output.citations)

    retrieved: list[RetrievedRecord] = []
    for it in out.retrieved:
        ch = pipe.by_id[it.chunk_id]
        rel = M.relevant_spans(ch, spans)
        retrieved.append(RetrievedRecord(
            chunk_id=ch.id, doc_id=ch.doc_id, doc_title=ch.doc_title, section=ch.section,
            start=ch.start, end=ch.end, text=ch.text, rank=it.rank, score=it.score,
            bm25_rank=it.bm25_rank, vector_rank=it.vector_rank, rerank_score=it.rerank_score,
            in_context=it.in_context, cited=ch.id in cited, relevant=bool(rel), relevant_spans=sorted(rel),
        ))
    ranked_rel = [set(r.relevant_spans) for r in retrieved]
    context_texts = [pipe.by_id[c].text for c in out.context_ids]
    abstained = gen.output.abstained
    answered = not abstained and not gen.error

    sc: dict[str, Any] = {}
    if q.answerable:
        n = len(spans)
        sc.update(
            recall_at_1=M.recall_at_k(ranked_rel, n, 1), recall_at_3=M.recall_at_k(ranked_rel, n, 3),
            recall_at_5=M.recall_at_k(ranked_rel, n, 5), mrr=M.reciprocal_rank(ranked_rel),
            ndcg_at_5=M.ndcg_at_k(ranked_rel, n, 5), gold_rank=M.first_relevant_rank(ranked_rel),
        )
        sc["gold_in_context"] = any(r.relevant and r.in_context for r in retrieved)
        kfr = M.key_fact_recall(gen.output.answer, q.key_facts) if answered else 0.0
        sc.update(
            key_fact_recall=kfr,
            answer_correct=answered and kfr == 1.0,
            exact_match=answered and M.exact_match(gen.output.answer, q.reference_answer),
            char_f1=M.char_f1(gen.output.answer, q.reference_answer) if answered else 0.0,
        )
        if answered:
            cited_chunks = [pipe.by_id[c] for c in gen.output.citations if c in pipe.by_id]
            rel_cited = [c for c in cited_chunks if M.relevant_spans(c, spans)]
            sc["citation_precision"] = len(rel_cited) / len(cited_chunks) if cited_chunks else 0.0
            sc["citation_hit"] = bool(rel_cited)
    else:
        sc["answer_correct"] = abstained
        sc["abstention_correct"] = abstained
    if answered:
        f, details = M.faithfulness(gen.output.answer, context_texts)
        sc["faithfulness"], sc["faithfulness_details"] = f, details

    cost = gen.cost_usd
    if (cost is None and gen.input_tokens is not None and gen.output_tokens is not None
            and settings.llm_input_price_per_mtok is not None and settings.llm_output_price_per_mtok is not None):
        cost = (gen.input_tokens * settings.llm_input_price_per_mtok
                + gen.output_tokens * settings.llm_output_price_per_mtok) / 1e6

    res = QuestionResult(
        run_id=run_id, pipeline_id=pipe.cfg.id, question_id=q.id, question=q.question,
        categories=q.categories, answerable=q.answerable, reference_answer=q.reference_answer,
        key_facts=q.key_facts, evidence=spans, query_text=out.query_text, expansions=out.expansions,
        retrieved=retrieved, answer=gen.output.answer, citations=gen.output.citations, abstained=abstained,
        evidence_score=gen.evidence_score, source_chunk_ids=gen.source_chunk_ids, provider=gen.provider,
        model=gen.model, is_mock=gen.is_mock, scores=Scores(**sc), retrieval_ms=out.retrieval_ms,
        rerank_ms=out.rerank_ms, generation_ms=out.generation_ms, total_ms=out.total_ms,
        input_tokens=gen.input_tokens, output_tokens=gen.output_tokens, cost_usd=cost, provider_error=gen.error,
    )
    res.errors = classify(res, latency_threshold_ms)
    res.primary_error = res.errors[0].category if res.errors else None
    return res


def execute_run(db: Database, run_id: str, settings: Settings) -> None:
    """Execute a queued run (called from a background task or the CLI)."""
    with db.session() as s:
        run = s.get(RunRow, run_id)
        if run is None:
            raise RunError(f"Unknown run {run_id}")
        run.status, run.started_at = "running", utcnow()
        pipelines = [PipelineConfig.model_validate(p) for p in run.pipelines]
        rs = dict(run.settings)
        dataset_id = run.dataset_id
    t_start = time.perf_counter()
    try:
        ds = get_dataset(db, dataset_id)
        if ds is None:
            raise RunError(f"Dataset {dataset_id} no longer exists.")
        allow = bool(rs["allow_external_providers"])
        janome_tokens("ウォームアップ")  # load the Janome dictionary before timing anything
        tracer = get_tracer(settings)
        factory = _vector_factory(db, settings)
        results: list[QuestionResult] = []
        index_ms: dict[str, float] = {}
        done = 0
        for cfg in pipelines:
            pipe = RagPipeline(cfg, ds.documents, build_embedder(settings, allow),
                               build_generator(cfg, settings, allow), factory)
            pipe.build_index()
            index_ms[cfg.id] = pipe.index_ms
            batch: list[QuestionResult] = []
            for qid in rs["question_ids"]:
                batch.append(evaluate_question(run_id, pipe, ds, qid, settings, rs["latency_threshold_ms"], tracer))
                done += 1
            with db.session() as s:
                s.add_all(ResultRow(run_id=run_id, pipeline_id=r.pipeline_id, question_id=r.question_id,
                                    primary_error=r.primary_error, answer_correct=r.scores.answer_correct,
                                    data=r.model_dump(mode="json")) for r in batch)
                s.get(RunRow, run_id).progress = done  # type: ignore[union-attr]
            results.extend(batch)
            log.info("pipeline finished", extra={"run_id": run_id, "pipeline": cfg.id, "questions": len(batch)})
        summary = summarize(results, pipelines, index_ms)
        tracer.flush()
        with db.session() as s:
            run = s.get(RunRow, run_id)
            assert run is not None
            run.summary = summary
            run.status = "completed"
            run.finished_at = utcnow()
            run.duration_ms = (time.perf_counter() - t_start) * 1000
        log.info("run completed", extra={"run_id": run_id, "duration_ms": round((time.perf_counter() - t_start) * 1000)})
    except Exception as e:
        log.exception("run failed", extra={"run_id": run_id})
        with db.session() as s:
            run = s.get(RunRow, run_id)
            if run is not None:
                run.status, run.error, run.finished_at = "failed", f"{type(e).__name__}: {e}"[:2000], utcnow()


# --- aggregation --------------------------------------------------------------------

def _latency_stats(xs: list[float]) -> dict[str, Any]:
    return {
        "n": len(xs),
        "mean_ms": sum(xs) / len(xs) if xs else None,
        "p50_ms": M.percentile(xs, 50) if len(xs) >= P50_MIN_N else None,
        "p95_ms": M.percentile(xs, 95) if len(xs) >= P95_MIN_N else None,
        "max_ms": max(xs) if xs else None,
    }


def _block(rs: list[QuestionResult]) -> dict[str, Any]:
    ans = [r for r in rs if r.answerable]
    una = [r for r in rs if not r.answerable]
    answered = [r for r in ans if not r.abstained and not r.provider_error]

    def rate(xs: list[bool]) -> float | None:
        return sum(xs) / len(xs) if xs else None

    return {
        "n_questions": len(rs),
        "n_answerable": len(ans),
        "n_unanswerable": len(una),
        "recall_at_1": M.mean(r.scores.recall_at_1 for r in ans),
        "recall_at_3": M.mean(r.scores.recall_at_3 for r in ans),
        "recall_at_5": M.mean(r.scores.recall_at_5 for r in ans),
        "mrr": M.mean(r.scores.mrr for r in ans),
        "ndcg_at_5": M.mean(r.scores.ndcg_at_5 for r in ans),
        "answer_accuracy": rate([r.scores.answer_correct for r in ans]),
        "overall_accuracy": rate([r.scores.answer_correct for r in rs]),
        "key_fact_recall": M.mean(r.scores.key_fact_recall for r in ans),
        "exact_match_rate": rate([bool(r.scores.exact_match) for r in ans]),
        "char_f1": M.mean(r.scores.char_f1 for r in ans),
        "faithfulness": M.mean(r.scores.faithfulness for r in rs),
        "citation_precision": M.mean(r.scores.citation_precision for r in answered),
        "citation_hit_rate": rate([bool(r.scores.citation_hit) for r in answered]),
        "abstention_accuracy": rate([r.abstained for r in una]),
        "false_abstention_rate": rate([r.abstained for r in ans]),
    }


def summarize(results: list[QuestionResult], pipelines: list[PipelineConfig],
              index_ms: dict[str, float]) -> dict[str, Any]:
    by_pipe: dict[str, list[QuestionResult]] = defaultdict(list)
    for r in results:
        by_pipe[r.pipeline_id].append(r)
    out: dict[str, Any] = {"pipelines": {}}
    for cfg in pipelines:
        rs = by_pipe[cfg.id]
        blk = _block(rs)
        cats: dict[str, list[QuestionResult]] = defaultdict(list)
        for r in rs:
            for c in r.categories:
                cats[c].append(r)
        tokens_known = bool(rs) and all(r.input_tokens is not None and r.output_tokens is not None for r in rs)
        cost_known = bool(rs) and all(r.cost_usd is not None for r in rs)
        blk.update(
            pipeline_name=cfg.name,
            is_mock=all(r.is_mock for r in rs),
            provider=rs[0].provider if rs else None,
            model=rs[0].model if rs else None,
            latency=_latency_stats([r.total_ms for r in rs]),
            retrieval_latency=_latency_stats([r.retrieval_ms for r in rs]),
            generation_latency=_latency_stats([r.generation_ms for r in rs]),
            index_ms=index_ms.get(cfg.id),
            input_tokens=sum(r.input_tokens or 0 for r in rs) if tokens_known else None,
            output_tokens=sum(r.output_tokens or 0 for r in rs) if tokens_known else None,
            total_cost_usd=sum(r.cost_usd or 0 for r in rs) if cost_known else None,
            cost_per_query_usd=(sum(r.cost_usd or 0 for r in rs) / len(rs)) if cost_known else None,
            provider_errors=sum(1 for r in rs if r.provider_error),
            error_counts=dict(Counter(e.category for r in rs for e in r.errors)),
            primary_error_counts=dict(Counter(r.primary_error or "none" for r in rs)),
            by_category={c: _block(v) for c, v in sorted(cats.items())},
        )
        out["pipelines"][cfg.id] = blk
    # Pairwise outcome matrix between the first two pipelines (same questions).
    if len(pipelines) >= 2:
        a, b = pipelines[0].id, pipelines[1].id
        ra = {r.question_id: r.scores.answer_correct for r in by_pipe[a]}
        rb = {r.question_id: r.scores.answer_correct for r in by_pipe[b]}
        m = Counter(("both_correct" if ra[q] and rb[q] else f"only_{a}" if ra[q] else f"only_{b}" if rb[q]
                     else "both_wrong") for q in ra)
        out["pairwise"] = {"a": a, "b": b, **{k: m.get(k, 0) for k in ("both_correct", f"only_{a}", f"only_{b}", "both_wrong")}}
    return out
