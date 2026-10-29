"""FastAPI application factory. OpenAPI docs at /docs and /redoc."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from kensa import __version__
from kensa.api.routes import datasets, evaluations, system
from kensa.config import Settings, get_settings
from kensa.logging_config import configure_logging
from kensa.storage.db import Database, RunRow, utcnow

log = logging.getLogger("kensa.api")


def _recover_interrupted_runs(db: Database) -> None:
    """Runs left 'queued'/'running' by a previous process can never finish; mark them failed."""
    with db.session() as s:
        for run in s.scalars(select(RunRow).where(RunRow.status.in_(["queued", "running"]))):
            run.status, run.error, run.finished_at = "failed", "Interrupted: the server restarted during the run.", utcnow()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.environment != "test":
        configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(settings.database_url)
        db.create_all()
        _recover_interrupted_runs(db)
        app.state.db = db
        app.state.settings = settings
        log.info("startup", extra={"version": __version__, "db": "postgresql" if settings.is_postgres else "sqlite"})
        yield
        db.engine.dispose()

    app = FastAPI(
        title="Kensa AI API",
        version=__version__,
        description="Japanese LLM Reliability Benchmark — evaluate, compare and explain RAG pipelines.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def access_log(request: Request, call_next):  # type: ignore[no-untyped-def]
        rid = uuid.uuid4().hex[:8]
        t0 = time.perf_counter()
        response = await call_next(request)
        log.info("request", extra={"request_id": rid, "method": request.method, "path": request.url.path,
                                   "status": response.status_code,
                                   "ms": round((time.perf_counter() - t0) * 1000, 1)})
        response.headers["X-Request-ID"] = rid
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": "Invalid request", "errors": errors})

    for r in (system.router, datasets.router, evaluations.router):
        app.include_router(r, prefix="/api")
    if settings.static_dir:
        # Mounted last so /api, /docs and /openapi.json keep priority.
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="dashboard")
    return app


app = create_app()
