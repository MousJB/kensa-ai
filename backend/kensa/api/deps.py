from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request

from kensa.config import Settings
from kensa.storage.db import Database, RunRow


def get_db(request: Request) -> Database:
    return request.app.state.db  # type: ignore[no-any-return]


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def require_deletes_allowed(request: Request) -> None:
    if not request.app.state.settings.allow_delete:
        raise HTTPException(status_code=403, detail="Deleting is disabled on this instance (KENSA_ALLOW_DELETE=false).")


def iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    # SQLite drops tzinfo; all timestamps are stored in UTC.
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).isoformat()


def run_to_dict(r: RunRow, with_summary: bool = True) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": r.id,
        "label": r.label,
        "status": r.status,
        "created_at": iso_utc(r.created_at),
        "started_at": iso_utc(r.started_at),
        "finished_at": iso_utc(r.finished_at),
        "duration_ms": r.duration_ms,
        "dataset_id": r.dataset_id,
        "dataset_version": r.dataset_version,
        "dataset_hash": r.dataset_hash,
        "fingerprint": r.fingerprint,
        "pipeline_ids": [p["id"] for p in r.pipelines],
        "pipelines": r.pipelines,
        "settings": r.settings,
        "progress": r.progress,
        "total": r.total,
        "error": r.error,
    }
    if with_summary:
        d["summary"] = r.summary
    return d
