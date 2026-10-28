"""Dataset schema (documents + annotated questions) and validation.

See docs/dataset-schema.md for the annotation guide.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator

ID_PATTERN = r"^[A-Za-z0-9_.\-]{1,64}$"
MAX_DOC_CHARS = 200_000
MAX_DOCS = 200
MAX_QUESTIONS = 2_000

KNOWN_CATEGORIES = {
    "direct": "Simple lookup (control group)",
    "orthographic_variant": "Kanji / kana / long-vowel / full-width / okurigana variants (表記ゆれ)",
    "terminology_variant": "Synonyms, abbreviations and business terminology variants",
    "paraphrase": "Question wording differs from the document wording",
    "date_era": "Japanese era (和暦) vs. Western dates",
    "table": "Answer is in a table row",
    "list": "Answer is in a bulleted list",
    "chunk_boundary": "Answer depends on context that may be split across chunks",
    "related_term_distractor": "A related term appears in a different, wrong passage",
    "unanswerable": "The corpus does not contain the answer; the system should abstain",
}

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


class Evidence(BaseModel):
    doc_id: str = Field(pattern=ID_PATTERN)
    quote: str = Field(min_length=1, max_length=4_000)


class Question(BaseModel):
    id: str = Field(pattern=ID_PATTERN)
    question: str = Field(min_length=1, max_length=2_000)
    categories: list[str] = Field(default_factory=list, max_length=10)
    answerable: bool = True
    reference_answer: str = Field(min_length=1, max_length=4_000)
    key_facts: list[list[str]] = Field(default_factory=list, max_length=20)
    evidence: list[Evidence] = Field(default_factory=list, max_length=20)
    notes: str | None = Field(default=None, max_length=2_000)

    @field_validator("categories")
    @classmethod
    def _cat_slugs(cls, v: list[str]) -> list[str]:
        for c in v:
            if not re.fullmatch(r"[a-z0-9_]{1,40}", c):
                raise ValueError(f"category '{c}' must be a lowercase slug (a-z, 0-9, _)")
        return v

    @field_validator("key_facts")
    @classmethod
    def _facts_nonempty(cls, v: list[list[str]]) -> list[list[str]]:
        for i, alts in enumerate(v):
            if not alts or any(not a.strip() for a in alts):
                raise ValueError(f"key_facts[{i}] must be a non-empty list of non-empty strings")
        return v


class Document(BaseModel):
    id: str = Field(pattern=ID_PATTERN)
    title: str = Field(min_length=1, max_length=500)
    text: str = Field(min_length=1, max_length=MAX_DOC_CHARS)
    doc_type: str | None = Field(default=None, max_length=100)
    source: str | None = Field(default=None, max_length=1_000)


class DatasetMeta(BaseModel):
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1, max_length=300)
    version: str = Field(default="1.0.0", min_length=1, max_length=50)
    language: str = Field(default="ja", max_length=10)
    synthetic: bool
    license: str = Field(min_length=1, max_length=500)
    description: str = Field(default="", max_length=5_000)


class Dataset(DatasetMeta):
    documents: list[Document]
    questions: list[Question]

    def doc(self, doc_id: str) -> Document:
        for d in self.documents:
            if d.id == doc_id:
                return d
        raise KeyError(doc_id)

    def content_hash(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class EvidenceSpan(BaseModel):
    doc_id: str
    start: int
    end: int
    section: str | None
    quote: str


def section_at(text: str, offset: int) -> str | None:
    """Heading path (e.g. '第4条（宿泊費）') of the closest preceding markdown heading."""
    current: str | None = None
    for m in _HEADING_RE.finditer(text):
        if m.start() > offset:
            break
        if len(m.group(1)) > 1 or current is None:
            current = m.group(2)
    return current


def resolve_evidence(ds: Dataset, q: Question) -> list[EvidenceSpan]:
    spans = []
    for ev in q.evidence:
        text = ds.doc(ev.doc_id).text
        start = text.find(ev.quote)
        if start < 0:
            raise ValueError(f"quote not found in document '{ev.doc_id}'")
        spans.append(
            EvidenceSpan(
                doc_id=ev.doc_id,
                start=start,
                end=start + len(ev.quote),
                section=section_at(text, start),
                quote=ev.quote,
            )
        )
    return spans


def _fmt_pydantic(prefix: str, err: ValidationError) -> list[str]:
    out = []
    for e in err.errors():
        loc = ".".join(str(p) for p in e["loc"])
        out.append(f"{prefix}{('.' + loc) if loc else ''}: {e['msg']}")
    return out


def validate_dataset_payload(raw: Any) -> tuple[Dataset | None, list[str], list[str]]:
    """Validate a raw (already JSON-decoded) dataset.

    Returns (dataset or None, errors, warnings). Every record is checked so that a
    user sees all problems at once instead of fixing them one by one.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(raw, dict):
        return None, ["Top-level value must be a JSON object."], []

    try:
        meta = DatasetMeta.model_validate({k: v for k, v in raw.items() if k in DatasetMeta.model_fields})
    except ValidationError as e:
        meta = None
        errors += _fmt_pydantic("dataset", e)

    docs_raw = raw.get("documents")
    qs_raw = raw.get("questions")
    if not isinstance(docs_raw, list) or not docs_raw:
        errors.append("documents: must be a non-empty list")
        docs_raw = []
    if not isinstance(qs_raw, list) or not qs_raw:
        errors.append("questions: must be a non-empty list")
        qs_raw = []
    if len(docs_raw) > MAX_DOCS:
        errors.append(f"documents: at most {MAX_DOCS} documents are allowed")
    if len(qs_raw) > MAX_QUESTIONS:
        errors.append(f"questions: at most {MAX_QUESTIONS} questions are allowed")

    docs: dict[str, Document] = {}
    for i, d in enumerate(docs_raw[:MAX_DOCS]):
        try:
            doc = Document.model_validate(d)
        except ValidationError as e:
            errors += _fmt_pydantic(f"documents[{i}]", e)
            continue
        if doc.id in docs:
            errors.append(f"documents[{i}]: duplicate document id '{doc.id}'")
        docs[doc.id] = doc

    questions: list[Question] = []
    seen: set[str] = set()
    for i, q in enumerate(qs_raw[:MAX_QUESTIONS]):
        try:
            qq = Question.model_validate(q)
        except ValidationError as e:
            errors += _fmt_pydantic(f"questions[{i}]", e)
            continue
        where = f"questions[{i}] (id={qq.id})"
        if qq.id in seen:
            errors.append(f"{where}: duplicate question id")
        seen.add(qq.id)
        if qq.answerable and not qq.evidence:
            errors.append(f"{where}: answerable questions need at least one evidence quote")
        if qq.answerable and not qq.key_facts:
            errors.append(f"{where}: answerable questions need at least one key_facts entry")
        if not qq.answerable and qq.evidence:
            errors.append(f"{where}: unanswerable questions must not have evidence")
        if not qq.answerable and "unanswerable" not in qq.categories:
            warnings.append(f"{where}: consider adding the 'unanswerable' category")
        for c in qq.categories:
            if c not in KNOWN_CATEGORIES:
                warnings.append(f"{where}: custom category '{c}' (not in the standard list)")
        for j, ev in enumerate(qq.evidence):
            found = docs.get(ev.doc_id)
            if found is None:
                errors.append(f"{where}.evidence[{j}]: unknown doc_id '{ev.doc_id}'")
            elif ev.quote not in found.text:
                errors.append(
                    f"{where}.evidence[{j}]: quote not found verbatim in document '{ev.doc_id}' "
                    f"(quotes must be exact substrings, including punctuation and width)"
                )
            elif found.text.count(ev.quote) > 1:
                warnings.append(f"{where}.evidence[{j}]: quote occurs more than once; the first occurrence is used")
        questions.append(qq)

    if errors or meta is None:
        return None, errors, warnings
    ds = Dataset(**meta.model_dump(), documents=list(docs.values()), questions=questions)
    return ds, errors, warnings


def parse_dataset_bytes(data: bytes, filename: str) -> tuple[Dataset | None, list[str], list[str]]:
    """Parse JSON or JSONL bytes safely (json module only; nothing is executed)."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, ["File must be UTF-8 encoded."], []
    if filename.lower().endswith(".jsonl"):
        meta: dict[str, Any] = {}
        documents: list[Any] = []
        questions: list[Any] = []
        errors: list[str] = []
        for n, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append(f"line {n}: invalid JSON ({e.msg})")
                continue
            if not isinstance(rec, dict) or rec.get("type") not in {"dataset", "document", "question"}:
                errors.append(f"line {n}: each record needs \"type\": \"dataset\" | \"document\" | \"question\"")
                continue
            kind = rec.pop("type")
            if kind == "dataset":
                meta.update(rec)
            elif kind == "document":
                documents.append(rec)
            else:
                questions.append(rec)
        if errors:
            return None, errors, []
        raw: Any = {**meta, "documents": documents, "questions": questions}
    else:
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as e:
            return None, [f"Invalid JSON at line {e.lineno}, column {e.colno}: {e.msg}"], []
    return validate_dataset_payload(raw)
