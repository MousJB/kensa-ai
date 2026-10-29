"""Dataset listing, inspection, validation and import."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select

from kensa.api.deps import get_app_settings, get_db, require_deletes_allowed
from kensa.config import Settings
from kensa.data.builtin import builtin_datasets
from kensa.data.schema import Dataset, parse_dataset_bytes, resolve_evidence
from kensa.evaluation.runner import get_dataset
from kensa.storage.db import Database, DatasetRow

router = APIRouter(prefix="/datasets", tags=["datasets"])


class DatasetSummary(BaseModel):
    id: str
    name: str
    version: str
    language: str
    synthetic: bool
    license: str
    description: str
    builtin: bool
    n_documents: int
    n_questions: int
    n_unanswerable: int
    categories: dict[str, int]
    content_hash: str


class ValidationReport(BaseModel):
    valid: bool
    errors: list[str]
    warnings: list[str]
    dataset: DatasetSummary | None = None


def _summary(ds: Dataset, builtin: bool) -> DatasetSummary:
    cats: dict[str, int] = {}
    for q in ds.questions:
        for c in q.categories:
            cats[c] = cats.get(c, 0) + 1
    return DatasetSummary(
        id=ds.id, name=ds.name, version=ds.version, language=ds.language, synthetic=ds.synthetic,
        license=ds.license, description=ds.description, builtin=builtin, n_documents=len(ds.documents),
        n_questions=len(ds.questions), n_unanswerable=sum(1 for q in ds.questions if not q.answerable),
        categories=dict(sorted(cats.items())), content_hash=ds.content_hash(),
    )


@router.get("", response_model=list[DatasetSummary], summary="List built-in and imported datasets")
def list_datasets(db: Database = Depends(get_db)) -> list[DatasetSummary]:
    out = [_summary(ds, True) for ds in builtin_datasets().values()]
    with db.session() as s:
        for row in s.scalars(select(DatasetRow).order_by(DatasetRow.created_at)):
            out.append(_summary(Dataset.model_validate(row.payload), False))
    return out


@router.get("/{dataset_id}", summary="Full dataset with documents, questions and resolved evidence")
def get_dataset_detail(dataset_id: str, db: Database = Depends(get_db)) -> dict[str, Any]:
    ds = get_dataset(db, dataset_id)
    if ds is None:
        raise HTTPException(404, f"Unknown dataset '{dataset_id}'")
    data = ds.model_dump(mode="json")
    for q, qd in zip(ds.questions, data["questions"], strict=True):
        qd["evidence_spans"] = [s.model_dump() for s in resolve_evidence(ds, q)]
    data["summary"] = _summary(ds, dataset_id in builtin_datasets()).model_dump()
    return data


@router.get("/{dataset_id}/export", summary="Download the dataset in the canonical JSON import format")
def export_dataset(dataset_id: str, db: Database = Depends(get_db)) -> JSONResponse:
    ds = get_dataset(db, dataset_id)
    if ds is None:
        raise HTTPException(404, f"Unknown dataset '{dataset_id}'")
    return JSONResponse(ds.model_dump(mode="json"),
                        headers={"Content-Disposition": f'attachment; filename="{ds.id}.json"'})


async def _read_upload(file: UploadFile, settings: Settings) -> tuple[bytes, str]:
    name = file.filename or "upload.json"
    if not name.lower().endswith((".json", ".jsonl")):
        raise HTTPException(415, "Only .json and .jsonl files are accepted.")
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, f"File exceeds the {settings.max_upload_bytes} byte limit.")
    return data, name


@router.post("/validate", response_model=ValidationReport, summary="Validate a JSON/JSONL dataset without saving it")
async def validate_dataset(file: UploadFile, settings: Settings = Depends(get_app_settings)) -> ValidationReport:
    data, name = await _read_upload(file, settings)
    ds, errors, warnings = parse_dataset_bytes(data, name)
    return ValidationReport(valid=ds is not None, errors=errors, warnings=warnings,
                            dataset=_summary(ds, False) if ds else None)


@router.post("/import", response_model=ValidationReport, status_code=201, summary="Validate and store a dataset")
async def import_dataset(file: UploadFile, db: Database = Depends(get_db),
                         settings: Settings = Depends(get_app_settings)) -> ValidationReport | JSONResponse:
    data, name = await _read_upload(file, settings)
    ds, errors, warnings = parse_dataset_bytes(data, name)
    if ds is None:
        return JSONResponse(status_code=422, content=ValidationReport(
            valid=False, errors=errors, warnings=warnings).model_dump())
    if ds.id in builtin_datasets():
        raise HTTPException(409, f"'{ds.id}' is a built-in dataset id; choose another id.")
    with db.session() as s:
        if s.get(DatasetRow, ds.id):
            raise HTTPException(409, f"Dataset '{ds.id}' already exists; delete it first or change its id.")
        s.add(DatasetRow(id=ds.id, name=ds.name, version=ds.version, content_hash=ds.content_hash(),
                         synthetic=ds.synthetic, payload=ds.model_dump(mode="json")))
    return ValidationReport(valid=True, errors=[], warnings=warnings, dataset=_summary(ds, False))


@router.delete("/{dataset_id}", status_code=204, summary="Delete an imported dataset",
               dependencies=[Depends(require_deletes_allowed)])
def delete_dataset(dataset_id: str, db: Database = Depends(get_db)) -> None:
    if dataset_id in builtin_datasets():
        raise HTTPException(400, "Built-in datasets cannot be deleted.")
    with db.session() as s:
        row = s.get(DatasetRow, dataset_id)
        if row is None:
            raise HTTPException(404, f"Unknown dataset '{dataset_id}'")
        s.delete(row)
