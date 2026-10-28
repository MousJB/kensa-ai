"""Vector stores: in-memory (default) and PostgreSQL + pgvector (optional).

Both return the same cosine-similarity ranking, so an evaluation run gives the same
retrieval results on either backend (verified by tests/test_pgvector.py when a
PostgreSQL URL is provided).
"""

from __future__ import annotations

from typing import Protocol

import numpy as np
from sqlalchemy import text
from sqlalchemy.engine import Engine


class VectorStore(Protocol):
    name: str

    def add(self, ids: list[str], vectors: np.ndarray) -> None: ...
    def search(self, query: np.ndarray, k: int) -> list[tuple[str, float]]: ...


def _rank(ids: list[str], sims: np.ndarray, k: int) -> list[tuple[str, float]]:
    # Stable ordering: similarity desc, then insertion order (deterministic ties).
    order = sorted(range(len(ids)), key=lambda i: (-round(float(sims[i]), 12), i))
    return [(ids[i], float(sims[i])) for i in order[:k]]


class InMemoryVectorStore:
    name = "memory"

    def __init__(self) -> None:
        self.ids: list[str] = []
        self.mat: np.ndarray | None = None

    def add(self, ids: list[str], vectors: np.ndarray) -> None:
        self.ids.extend(ids)
        self.mat = vectors if self.mat is None else np.vstack([self.mat, vectors])

    def search(self, query: np.ndarray, k: int) -> list[tuple[str, float]]:
        if self.mat is None or not self.ids:
            return []
        return _rank(self.ids, self.mat @ query, k)


class PgVectorStore:
    """Stores chunk embeddings in a pgvector column; similarity via the <=> operator.

    One table holds all indexes, partitioned by ``index_key`` (a hash of corpus +
    chunking + embedder), so repeated runs reuse stored embeddings.
    """

    name = "pgvector"

    def __init__(self, engine: Engine, index_key: str, dim: int):
        self.engine = engine
        self.index_key = index_key
        self.dim = dim
        self.ids: list[str] = []
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.execute(text(
                f"CREATE TABLE IF NOT EXISTS kensa_chunk_embeddings_{dim} ("
                " index_key text NOT NULL, chunk_id text NOT NULL, ord integer NOT NULL,"
                f" embedding vector({dim}) NOT NULL, PRIMARY KEY (index_key, chunk_id))"
            ))

    @staticmethod
    def _lit(v: np.ndarray) -> str:
        return "[" + ",".join(f"{x:.8f}" for x in v.tolist()) + "]"

    def add(self, ids: list[str], vectors: np.ndarray) -> None:
        table = f"kensa_chunk_embeddings_{self.dim}"
        with self.engine.begin() as conn:
            conn.execute(text(f"DELETE FROM {table} WHERE index_key = :k"), {"k": self.index_key})
            conn.execute(
                text(f"INSERT INTO {table} (index_key, chunk_id, ord, embedding) "
                     "VALUES (:k, :c, :o, CAST(:e AS vector))"),
                [{"k": self.index_key, "c": cid, "o": len(self.ids) + i, "e": self._lit(vec)}
                 for i, (cid, vec) in enumerate(zip(ids, vectors, strict=True))],
            )
        self.ids.extend(ids)

    def search(self, query: np.ndarray, k: int) -> list[tuple[str, float]]:
        table = f"kensa_chunk_embeddings_{self.dim}"
        with self.engine.connect() as conn:
            rows = conn.execute(
                text(f"SELECT chunk_id, 1 - (embedding <=> CAST(:q AS vector)) AS sim, ord "
                     f"FROM {table} WHERE index_key = :k ORDER BY embedding <=> CAST(:q AS vector), ord LIMIT :n"),
                {"q": self._lit(query), "k": self.index_key, "n": k},
            ).all()
        return [(r[0], float(r[1])) for r in rows]
