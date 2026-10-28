"""RAG pipeline: chunk → index → retrieve (BM25 / vector / hybrid) → rerank → generate."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from functools import partial

from pydantic import BaseModel

from kensa.data.schema import Document
from kensa.generation.base import GenerationResult, Generator
from kensa.pipeline.config import PipelineConfig
from kensa.retrieval.bm25 import BM25Index
from kensa.retrieval.chunking import Chunk, chunk_corpus
from kensa.retrieval.embeddings import EmbeddingProvider
from kensa.retrieval.vector_store import InMemoryVectorStore, VectorStore
from kensa.text.normalize import normalize
from kensa.text.query import AnalyzedQuery, analyze_query, coverage
from kensa.text.tokenize import text_units, tokenize

VectorStoreFactory = Callable[[str, int], VectorStore]


def memory_store_factory(index_key: str, dim: int) -> VectorStore:
    return InMemoryVectorStore()


class RetrievedChunk(BaseModel):
    chunk_id: str
    doc_id: str
    rank: int  # 1-based final rank
    score: float
    bm25_rank: int | None = None
    vector_rank: int | None = None
    rerank_score: float | None = None
    in_context: bool = False


class PipelineOutput(BaseModel):
    query_text: str
    expansions: list[str]
    retrieved: list[RetrievedChunk]
    context_ids: list[str]
    generation: GenerationResult
    retrieval_ms: float
    rerank_ms: float
    generation_ms: float
    total_ms: float


class RagPipeline:
    def __init__(
        self,
        cfg: PipelineConfig,
        documents: list[Document],
        embedder: EmbeddingProvider,
        generator: Generator,
        vector_store_factory: VectorStoreFactory = memory_store_factory,
    ):
        self.cfg = cfg
        self.documents = documents
        self.embedder = embedder
        self.generator = generator
        self.vector_store_factory = vector_store_factory
        self.norm: Callable[[str], str] = partial(normalize, cfg=cfg.normalization)
        self.chunks: list[Chunk] = []
        self.by_id: dict[str, Chunk] = {}
        self.bm25: BM25Index | None = None
        self.vstore: VectorStore | None = None
        self.index_ms = 0.0

    @property
    def uses_bm25(self) -> bool:
        return self.cfg.retrieval.mode in ("bm25", "hybrid")

    @property
    def uses_vector(self) -> bool:
        return self.cfg.retrieval.mode in ("vector", "hybrid")

    def build_index(self) -> None:
        t0 = time.perf_counter()
        self.chunks = chunk_corpus(self.documents, self.cfg.chunking)
        self.by_id = {c.id: c for c in self.chunks}
        texts = [self.norm(c.index_text) for c in self.chunks]
        if self.uses_bm25:
            r = self.cfg.retrieval
            self.bm25 = BM25Index([tokenize(t, r.tokenizer) for t in texts], k1=r.bm25_k1, b=r.bm25_b)
        if self.uses_vector:
            self.embedder.fit(texts)
            vecs = self.embedder.embed(texts)
            key = hashlib.sha256(
                ("\x1f".join(texts) + self.embedder.name + self.cfg.fingerprint()).encode()
            ).hexdigest()[:24]
            self.vstore = self.vector_store_factory(key, vecs.shape[1])
            self.vstore.add([c.id for c in self.chunks], vecs)
        self.index_ms = (time.perf_counter() - t0) * 1000

    def _bm25_ranking(self, q: AnalyzedQuery, k: int) -> list[tuple[str, float]]:
        assert self.bm25 is not None
        scores = self.bm25.scores(tokenize(q.retrieval_text, self.cfg.retrieval.tokenizer))
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        return [(self.chunks[i].id, scores[i]) for i in order[:k] if scores[i] > 0]

    def _vector_ranking(self, q: AnalyzedQuery, k: int) -> list[tuple[str, float]]:
        assert self.vstore is not None
        qv = self.embedder.embed([q.retrieval_text])[0]
        return [(cid, s) for cid, s in self.vstore.search(qv, k) if s > 0]

    def retrieve(self, q: AnalyzedQuery) -> list[RetrievedChunk]:
        r = self.cfg.retrieval
        pool = max(r.candidate_k, 20) if r.mode == "hybrid" else r.candidate_k
        bm = self._bm25_ranking(q, pool) if self.uses_bm25 else []
        vec = self._vector_ranking(q, pool) if self.uses_vector else []
        bm_rank = {cid: i + 1 for i, (cid, _) in enumerate(bm)}
        vec_rank = {cid: i + 1 for i, (cid, _) in enumerate(vec)}
        order_idx = {c.id: i for i, c in enumerate(self.chunks)}
        if r.mode == "bm25":
            fused = bm
        elif r.mode == "vector":
            fused = vec
        else:  # Reciprocal Rank Fusion
            ids = set(bm_rank) | set(vec_rank)
            score = {
                cid: sum(1.0 / (r.rrf_k + rk[cid]) for rk in (bm_rank, vec_rank) if cid in rk)
                for cid in ids
            }
            fused = sorted(score.items(), key=lambda kv: (-kv[1], order_idx[kv[0]]))
        return [
            RetrievedChunk(
                chunk_id=cid, doc_id=self.by_id[cid].doc_id, rank=i + 1, score=float(s),
                bm25_rank=bm_rank.get(cid), vector_rank=vec_rank.get(cid),
            )
            for i, (cid, s) in enumerate(fused[: r.candidate_k])
        ]

    def rerank(self, q: AnalyzedQuery, items: list[RetrievedChunk]) -> list[RetrievedChunk]:
        """Query-coverage reranker (heuristic, deterministic; not a cross-encoder)."""
        for it in items:
            it.rerank_score = coverage(q, text_units(self.norm(self.by_id[it.chunk_id].index_text)))
        items = sorted(items, key=lambda it: (-(it.rerank_score or 0.0), it.rank))
        for i, it in enumerate(items):
            it.rank = i + 1
        return items

    def select_context(self, items: list[RetrievedChunk]) -> list[RetrievedChunk]:
        top = items[: self.cfg.retrieval.top_k]
        if self.cfg.rerank.enabled and self.cfg.rerank.min_relative_score > 0 and top:
            best = top[0].rerank_score or 0.0
            top = [top[0]] + [
                it for it in top[1:] if (it.rerank_score or 0.0) >= self.cfg.rerank.min_relative_score * best
            ]
        return top

    def answer(self, question: str) -> PipelineOutput:
        t0 = time.perf_counter()
        q = analyze_query(question, self.cfg.normalization, self.cfg.query_expansion)
        items = self.retrieve(q)
        t1 = time.perf_counter()
        if self.cfg.rerank.enabled:
            items = self.rerank(q, items)
        t2 = time.perf_counter()
        context = self.select_context(items)
        ctx_ids = {it.chunk_id for it in context}
        for it in items:
            it.in_context = it.chunk_id in ctx_ids
        gen = self.generator.generate(
            question, q, [self.by_id[it.chunk_id] for it in context], self.cfg.generation, self.norm
        )
        t3 = time.perf_counter()
        return PipelineOutput(
            query_text=q.text,
            expansions=q.expansions,
            retrieved=items,
            context_ids=[it.chunk_id for it in context],
            generation=gen,
            retrieval_ms=(t1 - t0) * 1000,
            rerank_ms=(t2 - t1) * 1000,
            generation_ms=(t3 - t2) * 1000,
            total_ms=(t3 - t0) * 1000,
        )
