"""Optional real-LLM generators (OpenAI-compatible chat completions, Anthropic).

Never used unless (1) a provider is configured through environment variables and
(2) the evaluation request explicitly sets ``allow_external_providers=true``. Outputs
are parsed into :class:`StructuredAnswer` with Pydantic; invalid output is recorded as
an error instead of being silently repaired.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

import httpx
from pydantic import ValidationError

from kensa.generation.base import ABSTAIN_TEXT, GenerationConfig, GenerationResult, StructuredAnswer
from kensa.retrieval.chunking import Chunk
from kensa.text.query import AnalyzedQuery

SYSTEM_PROMPT = (
    "あなたは社内文書に基づいて質問に答えるアシスタントです。"
    "与えられたコンテキストだけを根拠に、日本語で簡潔に答えてください。"
)

ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "string"}},
        "abstained": {"type": "boolean"},
    },
    "required": ["answer", "citations", "abstained"],
    "additionalProperties": False,
}


def build_prompt(question: str, context: list[Chunk], cfg: GenerationConfig) -> str:
    blocks = [
        f"[C{i + 1}] (文書: {c.doc_title} / 節: {c.section or '-'})\n{c.text}"
        for i, c in enumerate(context)
    ]
    rules = [
        "回答は JSON で出力してください: {\"answer\": string, \"citations\": [\"C1\", ...], \"abstained\": boolean}",
        "citations には回答の根拠となったコンテキスト番号（例: C1）だけを入れてください。",
    ]
    if cfg.abstain:
        rules.append(
            f"コンテキストに根拠がない場合は推測せず、abstained を true、answer を「{ABSTAIN_TEXT}」にしてください。"
        )
    return "# コンテキスト\n" + "\n\n".join(blocks) + "\n\n# ルール\n" + "\n".join(
        f"- {r}" for r in rules
    ) + f"\n\n# 質問\n{question}"


def parse_answer(raw: str, context: list[Chunk], cfg: GenerationConfig) -> tuple[StructuredAnswer, list[str]]:
    """Parse model output into a StructuredAnswer; map C-labels to chunk ids."""
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        raise ValueError("model output contains no JSON object")
    data = json.loads(m.group(0))
    ans = StructuredAnswer.model_validate(data)
    ids: list[str] = []
    for c in ans.citations:
        mm = re.fullmatch(r"\[?C(\d+)\]?", c.strip())
        if mm and 1 <= int(mm.group(1)) <= len(context):
            ids.append(context[int(mm.group(1)) - 1].id)
    source = list(dict.fromkeys(ids))
    if not cfg.abstain and ans.abstained:
        ans.abstained = False  # baseline config has no abstention channel
    citations = [c.id for c in context] if cfg.citation_mode == "all_context" else source
    return StructuredAnswer(answer=ans.answer, citations=citations, abstained=ans.abstained), source


class OpenAICompatibleGenerator:
    external = True

    def __init__(self, base_url: str, model: str, api_key: str | None, timeout_s: float = 60.0,
                 transport: httpx.BaseTransport | None = None, max_tokens: int = 1024):
        self.name = f"openai-compatible:{model}"
        self.base_url = base_url.rstrip("/")
        # OpenRouter reports the billed cost per request in usage.cost; use it instead of a price table.
        self.is_openrouter = "openrouter.ai" in self.base_url
        self.max_tokens = max_tokens
        self.model = model
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.transport = transport

    def generate(self, question: str, query: AnalyzedQuery, context: list[Chunk],
                 cfg: GenerationConfig, normalize_fn: Callable[[str], str]) -> GenerationResult:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_prompt(question, context, cfg)},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_tokens": self.max_tokens,
        }
        if self.is_openrouter:
            body["usage"] = {"include": True}
            headers["X-Title"] = "Kensa AI"
        base = GenerationResult(output=StructuredAnswer(answer="", abstained=False),
                                provider="openrouter" if self.is_openrouter else "openai_compatible",
                                model=self.model, is_mock=False)
        try:
            with httpx.Client(timeout=self.timeout_s, transport=self.transport) as client:
                r = client.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
                r.raise_for_status()
                data = r.json()
        except httpx.HTTPError as e:
            return base.model_copy(update={"error": f"provider_error: {type(e).__name__}: {e}"})
        usage = data.get("usage") or {}
        base.input_tokens = usage.get("prompt_tokens")
        base.output_tokens = usage.get("completion_tokens")
        if isinstance(usage.get("cost"), int | float):
            base.cost_usd = float(usage["cost"])
        base.model = data.get("model", self.model)
        raw = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        try:
            out, src = parse_answer(raw, context, cfg)
        except (ValueError, ValidationError) as e:
            return base.model_copy(update={"error": f"structured_output_invalid: {e}"[:500]})
        return base.model_copy(update={"output": out, "source_chunk_ids": src})


class AnthropicGenerator:
    """Uses the official ``anthropic`` SDK (optional dependency: pip install '.[llm]')."""

    external = True

    def __init__(self, model: str, api_key: str | None, timeout_s: float = 60.0, client: Any = None):
        self.name = f"anthropic:{model}"
        self.model = model
        if client is None:
            import anthropic

            client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=2)
        self.client = client

    def generate(self, question: str, query: AnalyzedQuery, context: list[Chunk],
                 cfg: GenerationConfig, normalize_fn: Callable[[str], str]) -> GenerationResult:
        base = GenerationResult(output=StructuredAnswer(answer="", abstained=False),
                                provider="anthropic", model=self.model, is_mock=False)
        try:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_prompt(question, context, cfg)}],
                output_config={"format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
            )
        except Exception as e:  # SDK raises typed errors; record and continue the run
            return base.model_copy(update={"error": f"provider_error: {type(e).__name__}: {e}"[:500]})
        base.input_tokens = getattr(resp.usage, "input_tokens", None)
        base.output_tokens = getattr(resp.usage, "output_tokens", None)
        base.model = getattr(resp, "model", self.model)
        if getattr(resp, "stop_reason", None) == "refusal":
            return base.model_copy(update={"error": "provider_refusal"})
        raw = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
        try:
            out, src = parse_answer(raw, context, cfg)
        except (ValueError, ValidationError) as e:
            return base.model_copy(update={"error": f"structured_output_invalid: {e}"[:500]})
        return base.model_copy(update={"output": out, "source_chunk_ids": src})
