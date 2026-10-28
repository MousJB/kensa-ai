"""Health, integration status and pipeline presets."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text

from kensa import __version__
from kensa.api.deps import get_app_settings, get_db
from kensa.config import Settings
from kensa.data.schema import KNOWN_CATEGORIES
from kensa.evaluation.classify import ERROR_CATEGORIES
from kensa.pipeline.config import PRESETS
from kensa.storage.db import Database

router = APIRouter(tags=["system"])


class Health(BaseModel):
    status: str
    version: str
    database: str
    database_ok: bool


@router.get("/health", response_model=Health, summary="Liveness and database connectivity")
def health(db: Database = Depends(get_db), settings: Settings = Depends(get_app_settings)) -> Health:
    ok = True
    try:
        with db.engine.connect() as c:
            c.execute(text("SELECT 1"))
    except Exception:
        ok = False
    return Health(status="ok" if ok else "degraded", version=__version__,
                  database="postgresql" if settings.is_postgres else "sqlite", database_ok=ok)


class Integration(BaseModel):
    name: str
    kind: str
    enabled: bool
    detail: str
    external: bool


@router.get("/integrations", response_model=list[Integration], summary="Optional provider / integration status")
def integrations(settings: Settings = Depends(get_app_settings)) -> list[Integration]:
    llm_ok, llm_detail = settings.llm_status()
    emb_ok, emb_detail = settings.embedding_status()
    lf_ok, lf_detail = settings.langfuse_status()
    return [
        Integration(name="Extractive demo generator", kind="generation", enabled=True, external=False,
                    detail="Deterministic rule-based sentence extraction. Labelled DEMO/MOCK; not an LLM."),
        Integration(name=f"LLM provider ({settings.llm_provider})", kind="generation", enabled=llm_ok,
                    external=True, detail=llm_detail + " Used only by pipelines with generation.provider='llm' "
                    "and runs that set allow_external_providers=true."),
        Integration(name=f"Embeddings ({settings.embedding_provider})", kind="embedding", enabled=emb_ok,
                    external=settings.embedding_provider != "local_hashing", detail=emb_detail),
        Integration(name="Database", kind="storage", enabled=True, external=False,
                    detail="PostgreSQL" if settings.is_postgres else "SQLite (local development fallback)"),
        Integration(name=f"Vector store ({settings.vector_store})", kind="storage", enabled=True, external=False,
                    detail="pgvector in PostgreSQL" if settings.vector_store == "pgvector" else "In-memory NumPy cosine search"),
        Integration(name="Langfuse tracing", kind="observability", enabled=lf_ok, external=True, detail=lf_detail),
    ]


@router.get("/pipelines/presets", summary="Built-in pipeline configurations")
def presets() -> list[dict[str, Any]]:
    return [p.model_dump(mode="json") for p in PRESETS.values()]


@router.get("/taxonomy", summary="Question and error category definitions")
def taxonomy() -> dict[str, dict[str, str]]:
    return {"question_categories": KNOWN_CATEGORIES, "error_categories": ERROR_CATEGORIES}
