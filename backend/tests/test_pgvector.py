"""PostgreSQL + pgvector path. Runs only when KENSA_TEST_POSTGRES_URL is set."""

import numpy as np
import pytest

from kensa.config import Settings
from kensa.evaluation.runner import RunRequest, create_run, execute_run
from kensa.retrieval.vector_store import InMemoryVectorStore, PgVectorStore
from kensa.storage.db import Base, Database, RunRow

pytestmark = pytest.mark.postgres


def test_pgvector_matches_in_memory_ranking(pg_url):
    db = Database(pg_url)
    rng = np.random.default_rng(0)
    vecs = rng.normal(size=(30, 16))
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    ids = [f"c{i}" for i in range(30)]
    pg = PgVectorStore(db.engine, "test-index", 16)
    pg.add(ids, vecs)
    mem = InMemoryVectorStore()
    mem.add(ids, vecs)
    q = vecs[3] + 0.1 * vecs[7]
    q /= np.linalg.norm(q)
    assert [i for i, _ in pg.search(q, 5)] == [i for i, _ in mem.search(q, 5)]


def test_full_run_on_postgres_with_pgvector(pg_url):
    settings = Settings(environment="test", database_url=pg_url, vector_store="pgvector")
    db = Database(pg_url)
    Base.metadata.drop_all(db.engine)
    db.create_all()
    mem_settings = Settings(environment="test", database_url=pg_url, vector_store="memory")
    summaries = []
    for s in (settings, mem_settings):
        row = create_run(db, RunRequest(), s)
        execute_run(db, row.id, s)
        with db.session() as sess:
            run = sess.get(RunRow, row.id)
            assert run.status == "completed", run.error
            summaries.append(run.summary["pipelines"]["improved"])
    for k in ("recall_at_3", "mrr", "answer_accuracy", "abstention_accuracy"):
        assert summaries[0][k] == summaries[1][k]
