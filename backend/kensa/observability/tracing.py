"""Optional Langfuse tracing.

Disabled unless LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are set *and* the optional
``langfuse`` package (>=4) is installed. By default only metadata (ids, latencies,
providers, token counts) is sent; question/answer text is included only when
KENSA_LOG_PROMPTS=true. Tracing failures never fail an evaluation run.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from kensa.config import Settings

log = logging.getLogger("kensa.tracing")


class _NoopHandle:
    def record(self, out: Any) -> None:
        return None


class Tracer:
    enabled = False

    @contextmanager
    def trace(self, name: str, metadata: dict[str, Any]) -> Iterator[_NoopHandle]:
        yield _NoopHandle()

    def flush(self) -> None:
        return None


class _LangfuseHandle:
    def __init__(self, span: Any, include_text: bool):
        self.span = span
        self.include_text = include_text

    def record(self, out: Any) -> None:
        try:
            g = out.generation
            payload: dict[str, Any] = {
                "metadata": {
                    "retrieval_ms": out.retrieval_ms, "generation_ms": out.generation_ms,
                    "total_ms": out.total_ms, "context_ids": out.context_ids,
                    "provider": g.provider, "model": g.model, "is_mock": g.is_mock,
                    "abstained": g.output.abstained, "input_tokens": g.input_tokens,
                    "output_tokens": g.output_tokens,
                },
            }
            if self.include_text:
                payload["input"] = out.query_text
                payload["output"] = g.output.answer
            self.span.update(**payload)
        except Exception:  # pragma: no cover - never break a run because of tracing
            log.warning("langfuse record failed", exc_info=True)


class LangfuseTracer(Tracer):
    enabled = True

    def __init__(self, settings: Settings, client: Any = None):
        if client is None:
            from langfuse import Langfuse

            client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key.get_secret_value() if settings.langfuse_secret_key else None,
                host=settings.langfuse_host,
            )
        self.client = client
        self.include_text = settings.log_prompts

    @contextmanager
    def trace(self, name: str, metadata: dict[str, Any]) -> Iterator[Any]:
        try:
            cm = self.client.start_as_current_observation(name=name, as_type="span", metadata=metadata)
            span = cm.__enter__()
        except Exception:
            log.warning("langfuse trace start failed; continuing without tracing", exc_info=True)
            yield _NoopHandle()
            return
        try:
            yield _LangfuseHandle(span, self.include_text)
        finally:
            try:
                cm.__exit__(None, None, None)
            except Exception:  # pragma: no cover
                log.warning("langfuse trace end failed", exc_info=True)

    def flush(self) -> None:
        try:
            self.client.flush()
        except Exception:  # pragma: no cover
            log.warning("langfuse flush failed", exc_info=True)


def get_tracer(settings: Settings) -> Tracer:
    ok, _ = settings.langfuse_status()
    if not ok:
        return Tracer()
    try:
        return LangfuseTracer(settings)
    except Exception:
        log.warning("Langfuse init failed; tracing disabled", exc_info=True)
        return Tracer()
