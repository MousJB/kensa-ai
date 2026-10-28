"""Chunking strategies.

Chunks always keep character offsets into the *original* document so that relevance
(overlap with annotated evidence spans) and citations can be checked exactly.

* ``fixed`` — sliding window of ``chunk_size`` characters with ``overlap``; ignores
  document structure (may cut sentences, tables and headings apart).
* ``structure`` — splits at markdown headings, then packs paragraphs / tables / lists
  into chunks up to ``chunk_size``. Over-long blocks are split at sentence or row
  boundaries. The heading path is prepended to the *indexed* text (not the offsets),
  and table header rows are repeated for split tables.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from kensa.data.schema import Document, section_at

_HEADING_LINE = re.compile(r"^#{1,6}\s+(.+?)\s*$")
_SENT_END = re.compile(r"(?<=[。！？!?])")


class ChunkingConfig(BaseModel):
    strategy: Literal["fixed", "structure"] = "fixed"
    chunk_size: int = Field(default=200, ge=50, le=4000)
    overlap: int = Field(default=0, ge=0, le=2000)


class Chunk(BaseModel):
    id: str
    doc_id: str
    doc_title: str
    start: int
    end: int
    text: str  # original text slice [start:end]
    index_text: str  # text used for indexing (may include heading / table header)
    section: str | None


def _fixed(doc: Document, size: int, overlap: int) -> list[tuple[int, int, str]]:
    step = max(1, size - overlap)
    out = []
    pos = 0
    while pos < len(doc.text):
        end = min(len(doc.text), pos + size)
        out.append((pos, end, ""))
        if end == len(doc.text):
            break
        pos += step
    return out


def _blocks(text: str) -> list[tuple[int, int, str, str]]:
    """Yield (start, end, kind, heading) blocks: paragraphs, tables, lists, headings."""
    blocks: list[tuple[int, int, str, str]] = []
    heading = ""
    pos = 0
    for para in re.split(r"(\n\s*\n)", text):
        start = pos
        pos += len(para)
        stripped = para.strip()
        if not stripped or re.fullmatch(r"\n\s*\n", para):
            continue
        s = start + (len(para) - len(para.lstrip()))
        e = s + len(stripped)
        m = _HEADING_LINE.match(stripped)
        if m and "\n" not in stripped:
            heading = m.group(1)
            blocks.append((s, e, "heading", heading))
            continue
        kind = "table" if stripped.startswith("|") else "list" if stripped.startswith("- ") else "para"
        blocks.append((s, e, kind, heading))
    return blocks


def _split_block(text: str, s: int, e: int, kind: str, size: int) -> list[tuple[int, int, str]]:
    """Split an over-long block at row / sentence boundaries. Returns (start, end, prefix)."""
    body = text[s:e]
    if kind in ("table", "list"):
        lines = body.split("\n")
        header = "\n".join(lines[:2]) + "\n" if kind == "table" and len(lines) > 2 else ""
        units, off = [], s
        for ln in lines:
            units.append((off, off + len(ln)))
            off += len(ln) + 1
    else:
        header = ""
        units, off = [], s
        for piece in _SENT_END.split(body):
            if piece:
                units.append((off, off + len(piece)))
                off += len(piece)
    out: list[tuple[int, int, str]] = []
    cur_s, cur_e = units[0]
    for us, ue in units[1:]:
        if ue - cur_s > size:
            out.append((cur_s, cur_e, header if out else ""))
            cur_s = us
        cur_e = ue
    out.append((cur_s, cur_e, header if out else ""))
    return out


def _structure(doc: Document, size: int) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    cur: tuple[int, int] | None = None
    cur_heading = ""
    for s, e, kind, heading in _blocks(doc.text):
        if kind == "heading":
            if cur:
                out.append((cur[0], cur[1], cur_heading))
            cur = None
            cur_heading = heading
            continue
        if e - s > size:
            if cur:
                out.append((cur[0], cur[1], cur_heading))
                cur = None
            for ps, pe, header in _split_block(doc.text, s, e, kind, size):
                out.append((ps, pe, cur_heading + ("\n" + header if header else "")))
            continue
        if cur and e - cur[0] <= size:
            cur = (cur[0], e)
        else:
            if cur:
                out.append((cur[0], cur[1], cur_heading))
            cur = (s, e)
    if cur:
        out.append((cur[0], cur[1], cur_heading))
    return out


def chunk_document(doc: Document, cfg: ChunkingConfig) -> list[Chunk]:
    if cfg.strategy == "fixed":
        if cfg.overlap >= cfg.chunk_size:
            raise ValueError("overlap must be smaller than chunk_size")
        spans = _fixed(doc, cfg.chunk_size, cfg.overlap)
    else:
        spans = _structure(doc, cfg.chunk_size)
    chunks = []
    for i, (s, e, prefix) in enumerate(spans):
        text = doc.text[s:e]
        chunks.append(
            Chunk(
                id=f"{doc.id}#{i}",
                doc_id=doc.id,
                doc_title=doc.title,
                start=s,
                end=e,
                text=text,
                index_text=(prefix + "\n" + text) if prefix else text,
                section=section_at(doc.text, s) if cfg.strategy == "fixed" else (prefix.split("\n")[0] or None),
            )
        )
    return chunks


def chunk_corpus(docs: list[Document], cfg: ChunkingConfig) -> list[Chunk]:
    out: list[Chunk] = []
    for d in docs:
        out.extend(chunk_document(d, cfg))
    return out
