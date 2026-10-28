"""Japanese text normalization.

Each step is optional so that pipelines can be compared with and without it.
Normalization is only applied to *index and query* representations; the original
text (and its character offsets) is always kept for display, citation and evaluation.
"""

from __future__ import annotations

import re
import unicodedata

from pydantic import BaseModel

_ERA_BASE = {"令和": 2018, "平成": 1988, "昭和": 1925}
_ERA_RE = re.compile(r"(令和|平成|昭和)(元|\d{1,2})年")
# Katakana word-final long vowel mark: プリンター -> プリンタ, サーバー -> サーバ
_LONG_VOWEL_RE = re.compile(r"(?<=[ァ-ヺ])ー(?![ァ-ーー])")
_DIGIT_COMMA_RE = re.compile(r"(?<=\d),(?=\d{3})")


class NormalizationConfig(BaseModel):
    nfkc: bool = True
    lowercase: bool = True
    fold_long_vowel: bool = False
    kana_fold: bool = False
    era_to_western: bool = False
    strip_digit_commas: bool = True


def era_to_western(text: str) -> str:
    """Convert Japanese era years to Western years: 令和7年 -> 2025年.

    Requires digits to be ASCII (apply NFKC first). Only 昭和/平成/令和 are handled.
    """

    def repl(m: re.Match[str]) -> str:
        n = 1 if m.group(2) == "元" else int(m.group(2))
        return f"{_ERA_BASE[m.group(1)] + n}年"

    return _ERA_RE.sub(repl, text)


def katakana_to_hiragana(text: str) -> str:
    return "".join(
        chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text
    )


def normalize(text: str, cfg: NormalizationConfig | None = None) -> str:
    cfg = cfg or NormalizationConfig()
    if cfg.nfkc:
        text = unicodedata.normalize("NFKC", text)
    if cfg.lowercase:
        text = text.lower()
    if cfg.strip_digit_commas:
        text = _DIGIT_COMMA_RE.sub("", text)
    if cfg.era_to_western:
        text = era_to_western(text)
    if cfg.fold_long_vowel:
        text = _LONG_VOWEL_RE.sub("", text)
    if cfg.kana_fold:
        text = katakana_to_hiragana(text)
    return text


def normalize_for_match(text: str) -> str:
    """Canonical form used by answer metrics (independent of pipeline config)."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = _DIGIT_COMMA_RE.sub("", text)
    return re.sub(r"\s+", "", text)
