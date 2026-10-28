import math

import pytest

from kensa.data.schema import EvidenceSpan
from kensa.evaluation import metrics as M
from kensa.retrieval.chunking import Chunk


def _chunk(cid, start, end, doc="d"):
    return Chunk(id=cid, doc_id=doc, doc_title="t", start=start, end=end, text="x" * (end - start),
                 index_text="", section=None)


SPAN = EvidenceSpan(doc_id="d", start=100, end=140, section=None, quote="q")


def test_relevance_requires_half_of_span():
    assert M.span_overlap(_chunk("a", 90, 125), SPAN) == pytest.approx(0.625)
    assert M.relevant_spans(_chunk("a", 90, 125), [SPAN]) == {0}
    assert M.relevant_spans(_chunk("b", 90, 105), [SPAN]) == set()  # 5/40


def test_relevance_threshold_boundary():
    assert M.relevant_spans(_chunk("a", 120, 200), [SPAN]) == {0}  # exactly 50%
    assert M.relevant_spans(_chunk("b", 121, 200), [SPAN]) == set()
    assert M.relevant_spans(_chunk("c", 0, 500, doc="other"), [SPAN]) == set()


def test_recall_mrr_ndcg():
    ranked = [set(), {0}, set(), {1}]
    assert M.recall_at_k(ranked, 2, 1) == 0
    assert M.recall_at_k(ranked, 2, 2) == 0.5
    assert M.recall_at_k(ranked, 2, 4) == 1.0
    assert M.reciprocal_rank(ranked) == 0.5
    assert M.reciprocal_rank([set(), set()]) == 0.0
    assert M.first_relevant_rank(ranked) == 2
    ideal = 1 + 1 / math.log2(3)
    assert M.ndcg_at_k(ranked, 2, 5) == pytest.approx((1 / math.log2(3) + 1 / math.log2(5)) / ideal)
    assert M.ndcg_at_k([{0}], 1, 5) == 1.0


def test_recall_undefined_without_spans():
    with pytest.raises(ValueError):
        M.recall_at_k([set()], 0, 3)


def test_key_fact_recall_alternatives_and_normalization():
    facts = [["14,000円", "1万4000円"], ["課長"]]
    assert M.key_fact_recall("課長は１４０００円です", facts) == 1.0
    assert M.key_fact_recall("課長は11,000円", facts) == 0.5


def test_exact_match_and_char_f1():
    assert M.exact_match("A3です。", "Ａ３です")
    assert not M.exact_match("A4", "A3")
    assert M.char_f1("abc", "abc") == 1.0
    assert M.char_f1("", "abc") == 0.0
    assert 0 < M.char_f1("毎分40枚", "毎分40枚（A4片面）です。") < 1


def test_faithfulness_detects_unsupported_claim():
    ctx = ["パスワードは12文字以上とする。"]
    f, details = M.faithfulness("パスワードは12文字以上です。有効期限は90日です。", ctx)
    assert f == 0.5
    assert details[0]["supported"] and not details[1]["supported"]
    assert M.faithfulness("パスワードは12文字以上とする。", ctx)[0] == 1.0


def test_percentile_matches_numpy_convention():
    xs = [1.0, 2.0, 3.0, 4.0]
    assert M.percentile(xs, 50) == 2.5
    assert M.percentile(xs, 95) == pytest.approx(3.85)
    assert M.mean([None, 1.0, 3.0]) == 2.0 and M.mean([None]) is None
