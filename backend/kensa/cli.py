"""Command-line interface: ``python -m kensa.cli <command>``.

    init-db                         create tables
    run [--pipelines a b] [--out d] run an evaluation synchronously and write a report
    presets                         list pipeline presets
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select

from kensa.api.deps import run_to_dict
from kensa.config import get_settings
from kensa.evaluation.export import build_report, results_to_csv
from kensa.evaluation.runner import RunError, RunRequest, create_run, execute_run, get_dataset
from kensa.pipeline.config import PRESETS
from kensa.storage.db import Database, ResultRow, RunRow


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kensa")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    sub.add_parser("presets")
    run = sub.add_parser("run")
    run.add_argument("--dataset", default="demo-ja-v1")
    run.add_argument("--pipelines", nargs="+", default=["baseline", "improved"])
    run.add_argument("--label", default=None)
    run.add_argument("--out", default=None, help="directory for report.md, results.csv, results.json")
    run.add_argument("--allow-external", action="store_true")
    args = ap.parse_args(argv)

    settings = get_settings()
    db = Database(settings.database_url)
    db.create_all()
    if args.cmd == "init-db":
        print("tables created")
        return 0
    if args.cmd == "presets":
        for p in PRESETS.values():
            print(f"{p.id:22s} {p.name}")
        return 0

    try:
        row = create_run(db, RunRequest(dataset_id=args.dataset, pipelines=args.pipelines, label=args.label,
                                        allow_external_providers=args.allow_external), settings)
    except RunError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    execute_run(db, row.id, settings)
    with db.session() as s:
        r = s.get(RunRow, row.id)
        assert r is not None
        results = [x.data for x in s.scalars(select(ResultRow).where(ResultRow.run_id == row.id).order_by(ResultRow.id))]
        run_d = run_to_dict(r)
    if run_d["status"] != "completed":
        print(f"run {row.id} failed: {run_d['error']}", file=sys.stderr)
        return 1
    print(f"run {row.id} completed in {run_d['duration_ms']:.0f} ms (fingerprint {run_d['fingerprint']})")
    for pid, b in run_d["summary"]["pipelines"].items():
        print(f"  {pid:22s} recall@3={b['recall_at_3']:.3f} mrr={b['mrr']:.3f} "
              f"answer_acc={b['answer_accuracy']:.3f} overall_acc={b['overall_accuracy']:.3f} "
              f"abstain_acc={b['abstention_accuracy'] if b['abstention_accuracy'] is not None else float('nan'):.3f}")
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        ds = get_dataset(db, run_d["dataset_id"])
        assert ds is not None
        (out / "report.md").write_text(build_report(run_d, results, ds.model_dump(mode="json")), encoding="utf-8")
        (out / "results.csv").write_text(results_to_csv(results), encoding="utf-8")
        (out / "results.json").write_text(json.dumps({"run": run_d, "results": results}, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
        print(f"wrote {out}/report.md, results.csv, results.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
