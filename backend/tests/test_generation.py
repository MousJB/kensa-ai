import json

import httpx
import pytest
from pydantic import ValidationError

from kensa.generation.base import ABSTAIN_TEXT, GenerationConfig, StructuredAnswer
from kensa.generation.extractive import ExtractiveDemoGenerator, answer_units
from kensa.generation.llm import AnthropicGenerator, OpenAICompatibleGenerator, parse_answer
from kensa.retrieval.chunking import Chunk
from kensa.text.normalize import NormalizationConfig, normalize
from kensa.text.query import analyze_query

CFG = NormalizationConfig()


def _ch(cid, text, prefix=""):
    return Chunk(id=cid, doc_id="d", doc_title="T", start=0, end=len(text), text=text,
                 index_text=(prefix + "\n" + text) if prefix else text, section=None)


CTX = [
    _ch("c1", "宿泊費は上限額の範囲内で実費を支給する。\n\n| 役職 | 大阪市 | その他 |\n| --- | --- | --- |\n| 課長 | 14,000円 | 11,000円 |"),
    _ch("c2", "日帰り出張には日当を支給しない。"),
]


def _gen(q, cfg, ctx=CTX):
    return ExtractiveDemoGenerator().generate(q, analyze_query(q, CFG, False), ctx, cfg, lambda t: normalize(t, CFG))


def test_answer_units_score_table_rows_with_header():
    units = answer_units(CTX[0])
    row = [u for u in units if u[0].startswith("| 課長")][0]
    assert "大阪市" in row[1] and "大阪市" not in row[0]
    assert not any(u[0].startswith("| ---") or u[0].startswith("| 役職") for u in units)


def test_extractive_picks_table_row_and_cites_source_chunk():
    r = _gen("課長の大阪市の金額は？", GenerationConfig(citation_mode="source_chunk"))
    assert r.is_mock and r.provider == "extractive_demo"
    assert "14,000円" in r.output.answer
    assert r.output.citations == ["c1"]


def test_all_context_citation_mode_cites_everything():
    r = _gen("課長の大阪市の金額は？", GenerationConfig(citation_mode="all_context"))
    assert r.output.citations == ["c1", "c2"]


def test_abstains_when_evidence_is_insufficient():
    r = _gen("社員食堂の営業時間は？", GenerationConfig(abstain=True, min_evidence_score=0.5))
    assert r.output.abstained and r.output.answer == ABSTAIN_TEXT and r.output.citations == []
    r2 = _gen("社員食堂の営業時間は？", GenerationConfig(abstain=False))
    assert not r2.output.abstained


def test_empty_context_abstains_even_without_abstention_rule():
    assert _gen("何か", GenerationConfig(abstain=False), ctx=[]).output.abstained


def test_structured_answer_validation():
    with pytest.raises(ValidationError):
        StructuredAnswer.model_validate({"answer": 1, "citations": "C1"})
    ans, src = parse_answer('```json\n{"answer": "14,000円", "citations": ["C1", "C9"], "abstained": false}\n```',
                            CTX, GenerationConfig(citation_mode="source_chunk"))
    assert ans.answer == "14,000円" and src == ["c1"] and ans.citations == ["c1"]
    with pytest.raises(ValueError):
        parse_answer("no json here", CTX, GenerationConfig())


def test_openai_compatible_generator_success_and_usage():
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        assert body["response_format"] == {"type": "json_object"}
        return httpx.Response(200, json={
            "model": "test-model",
            "choices": [{"message": {"content": '{"answer": "14,000円です", "citations": ["C1"], "abstained": false}'}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 15},
        })
    g = OpenAICompatibleGenerator("http://llm.test/v1", "test-model", None, transport=httpx.MockTransport(handler))
    r = g.generate("課長の上限は？", analyze_query("課長の上限は？", CFG, False), CTX,
                   GenerationConfig(citation_mode="source_chunk"), lambda t: t)
    assert not r.is_mock and r.error is None
    assert r.input_tokens == 120 and r.output_tokens == 15
    assert r.output.citations == ["c1"]


def test_openrouter_requests_usage_and_records_billed_cost():
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        assert body["usage"] == {"include": True} and body["temperature"] == 0
        assert req.headers["authorization"] == "Bearer sk-test"
        return httpx.Response(200, json={
            "model": "google/test-model",
            "choices": [{"message": {"content": '{"answer": "14,000円", "citations": ["C1"], "abstained": false}'}}],
            "usage": {"prompt_tokens": 300, "completion_tokens": 20, "cost": 0.0000375},
        })
    g = OpenAICompatibleGenerator("https://openrouter.ai/api/v1", "google/test-model", "sk-test",
                                  transport=httpx.MockTransport(handler))
    r = g.generate("課長の上限は？", analyze_query("課長の上限は？", CFG, False), CTX,
                   GenerationConfig(citation_mode="source_chunk"), lambda t: t)
    assert r.error is None and r.provider == "openrouter"
    assert r.cost_usd == pytest.approx(0.0000375)


def test_non_openrouter_endpoint_gets_no_openrouter_fields():
    def handler(req: httpx.Request) -> httpx.Response:
        assert "usage" not in json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer": "x", "citations": [], "abstained": false}'}}]})
    g = OpenAICompatibleGenerator("http://llm.test/v1", "m", None, transport=httpx.MockTransport(handler))
    r = g.generate("q", analyze_query("q", CFG, False), CTX, GenerationConfig(), lambda t: t)
    assert r.provider == "openai_compatible" and r.cost_usd is None


def test_openai_compatible_generator_unavailable_is_recorded_not_raised():
    def handler(req):
        raise httpx.ConnectError("connection refused")
    g = OpenAICompatibleGenerator("http://llm.test/v1", "m", None, transport=httpx.MockTransport(handler))
    r = g.generate("q", analyze_query("q", CFG, False), CTX, GenerationConfig(), lambda t: t)
    assert r.error and r.error.startswith("provider_error")


def test_invalid_structured_output_is_recorded():
    def handler(req):
        return httpx.Response(200, json={"choices": [{"message": {"content": "I think 14000"}}]})
    g = OpenAICompatibleGenerator("http://llm.test/v1", "m", None, transport=httpx.MockTransport(handler))
    r = g.generate("q", analyze_query("q", CFG, False), CTX, GenerationConfig(), lambda t: t)
    assert r.error and r.error.startswith("structured_output_invalid")
    assert r.input_tokens is None


class _FakeMessages:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.kwargs = resp, exc, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self.exc:
            raise self.exc
        return self.resp


class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_anthropic_generator_with_injected_client():
    resp = _Obj(model="claude-test", stop_reason="end_turn",
                usage=_Obj(input_tokens=200, output_tokens=20),
                content=[_Obj(type="text", text='{"answer": "11,000円", "citations": ["C1"], "abstained": false}')])
    msgs = _FakeMessages(resp)
    g = AnthropicGenerator("claude-test", None, client=_Obj(messages=msgs))
    r = g.generate("q", analyze_query("q", CFG, False), CTX, GenerationConfig(abstain=True), lambda t: t)
    assert r.output.answer == "11,000円" and r.input_tokens == 200 and r.provider == "anthropic"
    assert msgs.kwargs["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in msgs.kwargs


def test_anthropic_generator_failure_and_refusal():
    g = AnthropicGenerator("m", None, client=_Obj(messages=_FakeMessages(exc=RuntimeError("boom"))))
    assert g.generate("q", analyze_query("q", CFG, False), CTX, GenerationConfig(), lambda t: t).error.startswith("provider_error")
    resp = _Obj(model="m", stop_reason="refusal", usage=_Obj(input_tokens=1, output_tokens=0), content=[])
    g = AnthropicGenerator("m", None, client=_Obj(messages=_FakeMessages(resp)))
    assert g.generate("q", analyze_query("q", CFG, False), CTX, GenerationConfig(), lambda t: t).error == "provider_refusal"
