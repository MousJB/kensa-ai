"""Embedding providers.

``LocalHashingEmbedder`` is the default. It is NOT a neural/semantic model: it hashes
character 2–3-grams into a fixed-size TF-IDF vector (IDF fitted on the indexed
corpus) and L2-normalizes it. It gives vector search a similarity function that
differs from BM25 (char n-gram cosine vs. term-weighted lexical scoring) while
staying deterministic and offline. Configure an OpenAI-compatible endpoint for real
neural embeddings.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from typing import Protocol

import httpx
import numpy as np

from kensa.text.tokenize import char_ngrams


class EmbeddingProvider(Protocol):
    name: str
    external: bool

    def fit(self, texts: list[str]) -> None: ...
    def embed(self, texts: list[str]) -> np.ndarray: ...


def _bucket(gram: str, dim: int) -> int:
    return int.from_bytes(hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest(), "big") % dim


class LocalHashingEmbedder:
    name = "local-hashing-char-ngram-tfidf"
    external = False

    def __init__(self, dim: int = 2048, ngram_range: tuple[int, int] = (2, 3)):
        self.dim = dim
        self.ngram_range = ngram_range
        self.idf = np.ones(dim, dtype=np.float64)

    def _grams(self, text: str) -> list[str]:
        out: list[str] = []
        for n in range(self.ngram_range[0], self.ngram_range[1] + 1):
            out.extend(char_ngrams(text, n))
        return out

    def fit(self, texts: list[str]) -> None:
        df = np.zeros(self.dim, dtype=np.float64)
        for t in texts:
            for b in {_bucket(g, self.dim) for g in self._grams(t)}:
                df[b] += 1
        n = max(1, len(texts))
        self.idf = np.log((1 + n) / (1 + df)) + 1.0

    def embed(self, texts: list[str]) -> np.ndarray:
        mat = np.zeros((len(texts), self.dim), dtype=np.float64)
        for i, t in enumerate(texts):
            counts = Counter(_bucket(g, self.dim) for g in self._grams(t))
            for b, c in counts.items():
                mat[i, b] = (1 + math.log(c)) * self.idf[b]
            norm = np.linalg.norm(mat[i])
            if norm > 0:
                mat[i] /= norm
        return mat


class OpenAICompatibleEmbedder:
    """POST {base_url}/embeddings — works with OpenAI and compatible local servers."""

    external = True

    def __init__(self, base_url: str, model: str, api_key: str | None, timeout_s: float = 60.0,
                 transport: httpx.BaseTransport | None = None):
        self.name = f"openai-compatible:{model}"
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.transport = transport

    def fit(self, texts: list[str]) -> None:  # stateless
        return None

    def embed(self, texts: list[str]) -> np.ndarray:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        vecs: list[list[float]] = []
        with httpx.Client(timeout=self.timeout_s, transport=self.transport) as client:
            for i in range(0, len(texts), 64):
                r = client.post(
                    f"{self.base_url}/embeddings",
                    json={"model": self.model, "input": texts[i : i + 64]},
                    headers=headers,
                )
                r.raise_for_status()
                data = sorted(r.json()["data"], key=lambda d: d["index"])
                vecs.extend(d["embedding"] for d in data)
        mat = np.asarray(vecs, dtype=np.float64)
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        return mat / np.where(norms == 0, 1, norms)
