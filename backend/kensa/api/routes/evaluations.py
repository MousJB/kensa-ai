"""Evaluation runs: creation, status, results, comparison, error analysis and exports."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy import func, select

from kensa.api.deps import get_app_settings, get_db, iso_utc, require_deletes_allowed, run_to_dict
from kensa.config import Settings
from kensa.data.schema import resolve_evidence
from kensa.evaluation.export import build_report, results_to_csv
from kensa.evaluation.runner import RunError, RunRequest, create_run, execute_run, get_dataset
from kensa.storage.db import Database, ResultRow, RunRow

router = APIRouter(tags=["evaluations"])


def _run_or_404(db: Database, run_id: str) -> RunRow:
    with db.session() as s:
        run = s.get(RunRow, run_id)
    if run is None:
        raise HTTPException(404, f"Unknown evaluation run '{run_id}'")
    return run


def _results(db: Database, run_id: str) -> list[dict[str, Any]]:
    with db.session() as s:
        rows = s.scalars(select(ResultRow).where(ResultRow.run_id == run_id).order_by(ResultRow.id)).all()
        return [r.data for r in rows]


@router.post("/evaluations", status_code=202, summary="Create and start an evaluation run")
def create_evaluation(req: RunRequest, background: BackgroundTasks, db: Database = Depends(get_db),
                      settings: Settings = Depends(get_app_settings)) -> dict[str, Any]:
    try:
        run = create_run(db, req, settings)
    except RunError as e:
        status = 429 if "already running" in str(e) else 400
        raise HTTPException(status, str(e)) from e
    background.add_task(execute_run, db, run.id, settings)
    return run_to_dict(run)


@router.get("/evaluations", summary="List evaluation runs (newest first)")
def list_evaluations(limit: int = Query(50, ge=1, le=500), db: Database = Depends(get_db)) -> list[dict[str, Any]]:
    with db.session() as s:
        rows = s.scalars(select(RunRow).order_by(RunRow.created_at.desc()).limit(limit)).all()
    return [run_to_dict(r) for r in rows]


@router.get("/evaluations/{run_id}", summary="Run status, configuration and summary metrics")
def get_evaluation(run_id: str, db: Database = Depends(get_db)) -> dict[str, Any]:
    return run_to_dict(_run_or_404(db, run_id))


@router.delete("/evaluations/{run_id}", status_code=204, summary="Delete a finished run and its results",
               dependencies=[Depends(require_deletes_allowed)])
def delete_evaluation(run_id: str, db: Database = Depends(get_db)) -> None:
    run = _run_or_404(db, run_id)
    if run.status in ("queued", "running"):
        raise HTTPException(409, "Cannot delete a run that is still in progress.")
    with db.session() as s:
        for r in s.scalars(select(ResultRow).where(ResultRow.run_id == run_id)):
            s.delete(r)
        s.delete(s.get(RunRow, run_id))


@router.get("/evaluations/{run_id}/results", summary="Per-question results (compact), filterable")
def list_results(
    run_id: str,
    pipeline_id: str | None = None,
    question_category: str | None = None,
    error_category: str | None = None,
    correct: bool | None = None,
    db: Database = Depends(get_db),
) -> list[dict[str, Any]]:
    _run_or_404(db, run_id)
    out = []
    for r in _results(db, run_id):
        if pipeline_id and r["pipeline_id"] != pipeline_id:
            continue
        if question_category and question_category not in r["categories"]:
            continue
        cats = [e["category"] for e in r["errors"]]
        if error_category and (error_category not in cats if error_category != "none" else bool(cats)):
            continue
        if correct is not None and r["scores"]["answer_correct"] != correct:
            continue
        sc = r["scores"]
        out.append({
            "question_id": r["question_id"], "pipeline_id": r["pipeline_id"], "question": r["question"],
            "categories": r["categories"], "answerable": r["answerable"], "answer": r["answer"],
            "abstained": r["abstained"], "answer_correct": sc["answer_correct"], "gold_rank": sc["gold_rank"],
            "recall_at_3": sc["recall_at_3"], "citation_hit": sc["citation_hit"], "faithfulness": sc["faithfulness"],
            "primary_error": r["primary_error"], "error_categories": cats, "total_ms": r["total_ms"],
            "is_mock": r["is_mock"], "cost_usd": r["cost_usd"],
        })
    return out


@router.get("/evaluations/{run_id}/questions/{question_id}",
            summary="Error analysis: one question across all pipelines of a run")
def question_analysis(run_id: str, question_id: str, db: Database = Depends(get_db)) -> dict[str, Any]:
    run = _run_or_404(db, run_id)
    results = [r for r in _results(db, run_id) if r["question_id"] == question_id]
    if not results:
        raise HTTPException(404, f"Question '{question_id}' has no results in run '{run_id}'")
    ds = get_dataset(db, run.dataset_id)
    evidence: list[dict[str, Any]] = []
    if ds is not None and ds.content_hash() == run.dataset_hash:
        q = next((x for x in ds.questions if x.id == question_id), None)
        if q is not None:
            for sp in resolve_evidence(ds, q):
                doc = ds.doc(sp.doc_id)
                evidence.append({**sp.model_dump(), "doc_title": doc.title,
                                 "context_before": doc.text[max(0, sp.start - 80):sp.start],
                                 "context_after": doc.text[sp.end:sp.end + 80]})
    order = run.settings and [p["id"] for p in run.pipelines]
    results.sort(key=lambda r: order.index(r["pipeline_id"]) if order and r["pipeline_id"] in order else 99)
    qids = run.settings["question_ids"]
    i = qids.index(question_id) if question_id in qids else -1
    first = results[0]
    return {
        "run_id": run_id,
        "question_id": question_id,
        "question": first["question"],
        "categories": first["categories"],
        "answerable": first["answerable"],
        "reference_answer": first["reference_answer"],
        "key_facts": first["key_facts"],
        "evidence": evidence or first["evidence"],
        "prev_question_id": qids[i - 1] if i > 0 else None,
        "next_question_id": qids[i + 1] if 0 <= i < len(qids) - 1 else None,
        "results": results,
    }


@router.get("/evaluations/{run_id}/export.json", summary="Export run + all per-question results as JSON")
def export_json(run_id: str, db: Database = Depends(get_db)) -> Response:
    run = _run_or_404(db, run_id)
    body = json.dumps({"run": run_to_dict(run), "results": _results(db, run_id)}, ensure_ascii=False, indent=2)
    return Response(body, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="kensa-run-{run_id}.json"'})


@router.get("/evaluations/{run_id}/export.csv", summary="Export per-question results as CSV")
def export_csv(run_id: str, db: Database = Depends(get_db)) -> Response:
    _run_or_404(db, run_id)
    # UTF-8 BOM so that spreadsheet tools display Japanese correctly.
    return Response("﻿" + results_to_csv(_results(db, run_id)), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="kensa-run-{run_id}.csv"'})


@router.get("/evaluations/{run_id}/report.md", response_class=PlainTextResponse,
            summary="Markdown benchmark report generated from stored results")
def report(run_id: str, download: bool = False, db: Database = Depends(get_db)) -> PlainTextResponse:
    run = _run_or_404(db, run_id)
    if run.status != "completed":
        raise HTTPException(409, f"Run is '{run.status}'; reports are only generated for completed runs.")
    ds = get_dataset(db, run.dataset_id)
    if ds is None:
        raise HTTPException(409, "The run's dataset no longer exists.")
    md = build_report(run_to_dict(run), _results(db, run_id), ds.model_dump(mode="json"))
    headers = {"Content-Disposition": f'attachment; filename="kensa-report-{run_id}.md"'} if download else {}
    return PlainTextResponse(md, media_type="text/markdown; charset=utf-8", headers=headers)


@router.get("/dashboard", summary="Aggregates for the overview dashboard")
def dashboard(db: Database = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> dict[str, Any]:
    with db.session() as s:
        runs = s.scalars(select(RunRow).order_by(RunRow.created_at.desc())).all()
        n_results = s.scalar(select(func.count()).select_from(ResultRow)) or 0
        n_questions = s.scalar(select(func.count(func.distinct(ResultRow.question_id)))) or 0
    completed = [r for r in runs if r.status == "completed"]
    latest = completed[0] if completed else None
    trend = []
    for r in reversed(completed[:20]):
        trend.append({
            "run_id": r.id, "created_at": iso_utc(r.created_at), "label": r.label,
            "pipelines": {pid: {"answer_accuracy": b["answer_accuracy"], "recall_at_3": b["recall_at_3"],
                                "overall_accuracy": b["overall_accuracy"]}
                          for pid, b in (r.summary or {}).get("pipelines", {}).items()},
        })
    llm_ok, _ = settings.llm_status()
    return {
        "total_runs": len(runs),
        "completed_runs": len(completed),
        "failed_runs": sum(1 for r in runs if r.status == "failed"),
        "active_runs": sum(1 for r in runs if r.status in ("queued", "running")),
        "evaluated_results": n_results,
        "distinct_questions": n_questions,
        "latest_run": run_to_dict(latest) if latest else None,
        "recent_runs": [run_to_dict(r, with_summary=False) for r in runs[:8]],
        "trend": trend,
        "mode": "llm_available" if llm_ok else "demo",
    }
