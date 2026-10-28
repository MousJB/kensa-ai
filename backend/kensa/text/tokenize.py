"""Tokenizers for lexical retrieval.

* ``char_bigram`` — overlapping character bigrams. Dependency-free and robust to
  Japanese word-segmentation errors, but blind to word boundaries.
* ``janome`` — morphological analysis with Janome (pure-Python, IPADIC). Content
  words only (nouns, verbs, adjectives, adverbs; base forms), particles dropped.
* ``whitespace`` — split on whitespace. Included as a *negative control*: Japanese is
  not space-delimited, so this tokenizer is expected to perform poorly.
"""

from __future__ import annotations

import re
import threading
from functools import lru_cache
from typing import Literal

TokenizerName = Literal["char_bigram", "janome", "whitespace"]

_SPLIT_RE = re.compile(r"[\s　、。，．,.!?！？「」『』（）()［］\[\]【】・:：;；|｜\-—→〜~/#*]+")
_CONTENT_POS = {"名詞", "動詞", "形容詞", "副詞"}
_SKIP_POS1 = {"非自立", "代名詞", "接尾", "数接続"}
# Interrogatives and question boilerplate that carry no retrievable content.
_QUESTION_STOPWORDS = {
    "何", "なに", "なん", "いつ", "どこ", "どれ", "どう", "どの", "どんな", "いくら",
    "くらい", "ぐらい", "よい", "いい", "する", "ある", "いる", "なる", "できる",
    "教える", "くださる", "ください", "場合", "とき", "こと", "もの", "ため",
}
_lock = threading.Lock()


def char_ngrams(text: str, n: int = 2) -> list[str]:
    out: list[str] = []
    for seg in _SPLIT_RE.split(text):
        if not seg:
            continue
        if len(seg) < n:
            out.append(seg)
        else:
            out.extend(seg[i : i + n] for i in range(len(seg) - n + 1))
    return out


@lru_cache(maxsize=1)
def _janome():  # type: ignore[no-untyped-def]
    from janome.tokenizer import Tokenizer

    return Tokenizer()


def janome_tokens(text: str, drop_question_words: bool = False) -> list[str]:
    with _lock:
        toks = list(_janome().tokenize(text))
    out: list[str] = []
    for t in toks:
        pos = t.part_of_speech.split(",")
        if pos[0] not in _CONTENT_POS or pos[1] in _SKIP_POS1:
            continue
        base = t.base_form if t.base_form != "*" else t.surface
        if not base.strip() or _SPLIT_RE.fullmatch(base):
            continue
        if drop_question_words and base in _QUESTION_STOPWORDS:
            continue
        out.append(base)
    return out


def tokenize(text: str, name: TokenizerName) -> list[str]:
    if name == "char_bigram":
        return char_ngrams(text, 2)
    if name == "janome":
        return janome_tokens(text)
    if name == "whitespace":
        return [t for t in text.split() if t]
    raise ValueError(f"Unknown tokenizer: {name}")


def content_units(text: str) -> set[str]:
    """Matching units for a question: char bigrams of its content words.

    Used by the extractive generator, the reranker and the abstention score. Content
    words come from Janome with interrogatives removed; single-character words are
    kept as unigrams.
    """
    units: set[str] = set()
    for w in janome_tokens(text, drop_question_words=True):
        units.update(char_ngrams(w, 2))
    return units


def text_units(text: str) -> set[str]:
    """Char unigrams + bigrams of a passage, to test containment of content units."""
    units: set[str] = set()
    for seg in _SPLIT_RE.split(text):
        units.update(seg)
        units.update(seg[i : i + 2] for i in range(len(seg) - 1))
    units.discard("")
    return units
