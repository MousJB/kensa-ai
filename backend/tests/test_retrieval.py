import copy

import numpy as np

from kensa.data.schema import validate_dataset_payload
from kensa.generation.extractive import ExtractiveDemoGenerator
from kensa.pipeline.config import BASELINE, IMPROVED, PRESETS
from kensa.pipeline.pipeline import RagPipeline
from kensa.retrieval.bm25 import BM25Index
from kensa.retrieval.chunking import ChunkingConfig, chunk_document
from kensa.retrieval.embeddings import LocalHashingEmbedder
from kensa.retrieval.vector_store import InMemoryVectorStore
from tests.fixtures.mini import MINI


def _mini():
    return validate_dataset_payload(copy.deepcopy(MINI))[0]


def test_bm25_ranks_matching_document_first():
    idx = BM25Index([["有給", "休暇"], ["紙", "詰まり"], ["休暇", "手当"]])
    s = idx.scores(["紙", "詰まり"])
    assert int(np.argmax(s)) == 1
    assert s[0] == 0.0


def test_bm25_idf_is_non_negative_for_common_terms():
    idx = BM25Index([["a"], ["a"], ["a", "b"]])
    assert all(v >= 0 for v in idx.idf.values())


def test_fixed_chunks_cover_document_with_offsets(demo):
    doc = demo.documents[0]
    chunks = chunk_document(doc, ChunkingConfig(strategy="fixed", chunk_size=200, overlap=50))
    assert chunks[0].start == 0 and chunks[-1].end == len(doc.text)
    for c in chunks:
        assert doc.text[c.start:c.end] == c.text
    assert chunks[1].start == 150


def test_structure_chunks_respect_headings_and_keep_tables(demo):
    doc = demo.doc("expense_policy")
    chunks = chunk_document(doc, ChunkingConfig(strategy="structure", chunk_size=300))
    for c in chunks:
        assert doc.text[c.start:c.end] == c.text
        assert not c.text.lstrip().startswith("#")
    table = next(c for c in chunks if "| 課長 | 14,000円" in c.text)
    assert "| 役職 |" in table.text and table.section == "第4条（宿泊費）"


def test_structure_chunker_splits_long_table_and_repeats_header():
    from kensa.data.schema import Document
    rows = "\n".join(f"| R{i} | 値{i} |" for i in range(40))
    doc = Document(id="t", title="t", text=f"## 表\n\n| 項目 | 値 |\n| --- | --- |\n{rows}\n")
    chunks = chunk_document(doc, ChunkingConfig(strategy="structure", chunk_size=120))
    assert len(chunks) > 2
    assert all("| 項目 | 値 |" in c.index_text for c in chunks)


def test_local_embedder_is_deterministic_and_normalized():
    e = LocalHashingEmbedder(dim=256)
    e.fit(["紙詰まりの対処", "有給休暇の日数"])
    a = e.embed(["紙詰まりの対処"])
    b = e.embed(["紙詰まりの対処"])
    assert np.allclose(a, b)
    assert abs(np.linalg.norm(a[0]) - 1) < 1e-9


def test_in_memory_vector_store_orders_by_cosine():
    vs = InMemoryVectorStore()
    vs.add(["x", "y"], np.array([[1.0, 0.0], [0.6, 0.8]]))
    assert [i for i, _ in vs.search(np.array([0.0, 1.0]), 2)] == ["y", "x"]


def test_pipelines_retrieve_expected_chunk_on_mini():
    ds = _mini()
    for cfg in (BASELINE, IMPROVED):
        p = RagPipeline(cfg, ds.documents, LocalHashingEmbedder(), ExtractiveDemoGenerator())
        p.build_index()
        out = p.answer("E02の内容は？")
        top = p.by_id[out.retrieved[0].chunk_id]
        assert top.doc_id == "d2"
        assert "紙詰まり" in out.generation.output.answer


def test_hybrid_reports_component_ranks(demo):
    p = RagPipeline(IMPROVED, demo.documents, LocalHashingEmbedder(), ExtractiveDemoGenerator())
    p.build_index()
    out = p.answer("リモートワークは週に何日までできますか？")
    assert any(r.bm25_rank is not None and r.vector_rank is not None for r in out.retrieved)
    assert [r.rank for r in out.retrieved] == list(range(1, len(out.retrieved) + 1))
    assert "在宅勤務" in out.expansions


def test_whitespace_tokenizer_control_retrieves_nothing(demo):
    p = RagPipeline(PRESETS["bm25-whitespace"], demo.documents, LocalHashingEmbedder(), ExtractiveDemoGenerator())
    p.build_index()
    assert p.answer("在宅勤務は週何日まで？").retrieved == []
