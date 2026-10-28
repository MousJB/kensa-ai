"""Built-in datasets shipped with the package (kensa/datasets/<name>/)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from kensa.data.schema import Dataset, validate_dataset_payload

DATASETS_DIR = Path(__file__).resolve().parent.parent / "datasets"


def _load_dir(path: Path) -> Dataset:
    meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
    documents = []
    for d in meta.pop("documents"):
        text = (path / d.pop("file")).read_text(encoding="utf-8")
        documents.append({**d, "text": text})
    questions = [
        json.loads(line)
        for line in (path / "questions.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ds, errors, _ = validate_dataset_payload({**meta, "documents": documents, "questions": questions})
    if ds is None:
        raise ValueError(f"Built-in dataset {path.name} is invalid: {errors}")
    return ds


@lru_cache
def builtin_datasets() -> dict[str, Dataset]:
    out: dict[str, Dataset] = {}
    for meta in sorted(DATASETS_DIR.glob("*/meta.json")):
        ds = _load_dir(meta.parent)
        out[ds.id] = ds
    return out
