import copy
import json

from kensa.data.schema import parse_dataset_bytes, resolve_evidence, section_at, validate_dataset_payload
from tests.fixtures.mini import MINI


def test_builtin_demo_dataset_is_valid(demo):
    assert demo.synthetic is True
    assert len(demo.documents) == 5
    assert len(demo.questions) == 41
    unanswerable = [q for q in demo.questions if not q.answerable]
    assert len(unanswerable) == 7
    # every answerable question's evidence resolves to exact offsets
    for q in demo.questions:
        for span in resolve_evidence(demo, q):
            assert demo.doc(span.doc_id).text[span.start:span.end] == span.quote
            assert span.section


def test_demo_covers_japanese_categories(demo):
    cats = {c for q in demo.questions for c in q.categories}
    for c in ["orthographic_variant", "terminology_variant", "paraphrase", "date_era", "table",
              "list", "chunk_boundary", "related_term_distractor", "unanswerable"]:
        assert c in cats, c


def test_valid_payload():
    ds, errors, _ = validate_dataset_payload(copy.deepcopy(MINI))
    assert errors == [] and ds is not None
    assert ds.content_hash() == validate_dataset_payload(copy.deepcopy(MINI))[0].content_hash()


def test_rejects_quote_not_in_document_and_collects_all_errors():
    bad = copy.deepcopy(MINI)
    bad["questions"][0]["evidence"][0]["quote"] = "存在しない文"
    bad["questions"][1]["evidence"][0]["doc_id"] = "nope"
    bad["questions"].append(dict(bad["questions"][2]))  # duplicate id
    ds, errors, _ = validate_dataset_payload(bad)
    assert ds is None
    assert any("quote not found verbatim" in e for e in errors)
    assert any("unknown doc_id 'nope'" in e for e in errors)
    assert any("duplicate question id" in e for e in errors)


def test_rejects_answerable_without_evidence_and_unanswerable_with_evidence():
    bad = copy.deepcopy(MINI)
    bad["questions"][0]["evidence"] = []
    bad["questions"][2]["evidence"] = [{"doc_id": "d1", "quote": "有給休暇は年10日とする。"}]
    _, errors, _ = validate_dataset_payload(bad)
    assert any("need at least one evidence" in e for e in errors)
    assert any("must not have evidence" in e for e in errors)


def test_rejects_malformed_fields():
    bad = copy.deepcopy(MINI)
    bad["questions"][0]["id"] = "bad id with spaces"
    bad["questions"][1]["key_facts"] = [[]]
    bad.pop("synthetic")
    _, errors, _ = validate_dataset_payload(bad)
    assert any("questions[0].id" in e for e in errors)
    assert any("key_facts" in e for e in errors)
    assert any("dataset.synthetic" in e for e in errors)


def test_parse_json_and_jsonl_equivalent():
    raw = json.dumps(MINI, ensure_ascii=False).encode()
    ds1, e1, _ = parse_dataset_bytes(raw, "x.json")
    lines = [json.dumps({"type": "dataset", **{k: v for k, v in MINI.items() if k not in ("documents", "questions")}}, ensure_ascii=False)]
    lines += [json.dumps({"type": "document", **d}, ensure_ascii=False) for d in MINI["documents"]]
    lines += [json.dumps({"type": "question", **q}, ensure_ascii=False) for q in MINI["questions"]]
    ds2, e2, _ = parse_dataset_bytes("\n".join(lines).encode(), "x.jsonl")
    assert not e1 and not e2
    assert ds1.content_hash() == ds2.content_hash()


def test_parse_reports_invalid_json_and_encoding():
    _, errors, _ = parse_dataset_bytes(b"{not json", "x.json")
    assert errors and "Invalid JSON" in errors[0]
    _, errors, _ = parse_dataset_bytes("{}".encode("utf-16"), "x.json")
    assert errors == ["File must be UTF-8 encoded."]
    _, errors, _ = parse_dataset_bytes(b'{"type": "other"}\n', "x.jsonl")
    assert "line 1" in errors[0]


def test_section_at():
    text = "# T\n\n## 第1条\n\nA\n\n## 第2条\n\nB"
    assert section_at(text, text.index("A")) == "第1条"
    assert section_at(text, text.index("B")) == "第2条"
