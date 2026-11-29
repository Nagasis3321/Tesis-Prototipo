"""Elige el LLM de runtime: un solo S6 (Haiku) para todos los brazos del compare.

Las técnicas de S5 (truncate, pruning, LLMLingua, DistilBART, …) siguen
usando sus motores locales. Este cliente solo genera la respuesta ciudadana.
"""

from __future__ import annotations

import logging
import threading
from typing import Iterator

from prototipo.core.context import LlmResult, PackedPrompt
from prototipo.core.identity import (
    EchoLlmClient,
    ExtractiveLlmClient,
    IdentityPromptBuilder,
    text_stream_chunks,
)
from prototipo.core.pipeline import DEFAULT_TEMPLATE
from prototipo.core.ports import LlmClient
from prototipo.http.prompting import COMPARE_CONTEXT_HEADER, load_compare_template
from prototipo.secrets import live_llm_blocked, live_llm_enabled

_LOG = logging.getLogger(__name__)

COMPARE_TEMPLATE = load_compare_template()
_LIVE_LLM: LlmClient | None = None
_LIVE_LLM_LOCK = threading.Lock()


class ResilientLlmClient:
    """Intenta el modelo externo; si falla, usa el contexto comprimido."""

    name = "claude"
    accepts_embeddings = False

    def __init__(self, primary: LlmClient, fallback: LlmClient):
        self.primary = primary
        self.fallback = fallback
        self.name = getattr(primary, "name", "claude")
        self.accepts_embeddings = bool(
            getattr(primary, "accepts_embeddings", False)
        )
        self.last_stream_result: LlmResult | None = None

    def complete(self, prompt):
        from prototipo.generation.answer_format import sanitize_llm_result

        try:
            result = self.primary.complete(prompt)
            if result and (result.text or "").strip():
                return sanitize_llm_result(result)
        except Exception as exc:
            _LOG.exception("LLM externo falló; se usa el contexto comprimido")
            fallback = sanitize_llm_result(self.fallback.complete(prompt))
            extras = dict(getattr(fallback, "extras", None) or {})
            extras["llm_fallback"] = True
            extras["llm_retry_count"] = int(extras.get("llm_retry_count") or 0) + 1
            errors = list(extras.get("llm_http_errors") or [])
            errors.append({"error": type(exc).__name__, "fallback": True})
            extras["llm_http_errors"] = errors
            fallback.extras = extras
            return fallback
        return sanitize_llm_result(self.fallback.complete(prompt))

    def stream(self, prompt: PackedPrompt) -> Iterator[str]:
        from prototipo.generation.answer_format import sanitize_llm_result

        try:
            primary_stream = getattr(self.primary, "stream", None)
            if callable(primary_stream):
                for delta in primary_stream(prompt):
                    yield delta
                raw = getattr(self.primary, "last_stream_result", None)
                if raw is not None and (raw.text or "").strip():
                    self.last_stream_result = sanitize_llm_result(raw)
                    return
            else:
                result = self.primary.complete(prompt)
                if result and (result.text or "").strip():
                    cleaned = sanitize_llm_result(result)
                    self.last_stream_result = cleaned
                    for chunk in text_stream_chunks(cleaned.text):
                        yield chunk
                    return
        except Exception:
            _LOG.exception("LLM externo (stream) falló; se usa el contexto comprimido")

        fallback_stream = getattr(self.fallback, "stream", None)
        if callable(fallback_stream):
            for delta in fallback_stream(prompt):
                yield delta
            raw = getattr(self.fallback, "last_stream_result", None)
            self.last_stream_result = (
                sanitize_llm_result(raw) if raw is not None else None
            )
            return
        cleaned = sanitize_llm_result(self.fallback.complete(prompt))
        self.last_stream_result = cleaned
        for chunk in text_stream_chunks(cleaned.text):
            yield chunk


def iter_llm_text_chunks(llm: LlmClient, prompt: PackedPrompt) -> Iterator[str]:
    """Yield deltas de texto. Deja el LlmResult final en `llm.last_stream_result`."""
    stream_fn = getattr(llm, "stream", None)
    if callable(stream_fn):
        yield from stream_fn(prompt)
        return
    result = llm.complete(prompt)
    setattr(llm, "last_stream_result", result)
    for chunk in text_stream_chunks(result.text or ""):
        yield chunk


def last_llm_stream_result(
    llm: LlmClient, *, fallback_text: str = ""
) -> LlmResult:
    result = getattr(llm, "last_stream_result", None)
    if isinstance(result, LlmResult):
        return result
    text = fallback_text or ""
    return LlmResult(
        text=text,
        tokens_in=0,
        tokens_out=max(1, len(text) // 4) if text else 0,
        latency_ms=0,
        model=getattr(llm, "name", "") or "",
        provider="stream",
    )


def resolve_runtime_llm() -> LlmClient:
    if live_llm_blocked():
        return EchoLlmClient()
    if not live_llm_enabled():
        return ExtractiveLlmClient()
    global _LIVE_LLM
    with _LIVE_LLM_LOCK:
        if _LIVE_LLM is None:
            from prototipo.adapters.anthropic.llm import AnthropicClaudeClient

            _LIVE_LLM = ResilientLlmClient(
                AnthropicClaudeClient(), ExtractiveLlmClient()
            )
        return _LIVE_LLM


def runtime_llm_name() -> str:
    return getattr(resolve_runtime_llm(), "name", "echo")


def build_prompt(user_message, reduced, method_id: str, template: str | None = None):
    from prototipo.core.identity import ApproxTokenCounter
    from prototipo.generation.tramite_focus import focus_reduced_context

    chosen = template if template is not None else COMPARE_TEMPLATE
    header = COMPARE_CONTEXT_HEADER
    if chosen == DEFAULT_TEMPLATE:
        header = "Contexto de documentos:\n"
        focused = reduced
    else:
        focused = focus_reduced_context(reduced, user_message)
    return IdentityPromptBuilder().build(
        user_message,
        focused,
        chosen,
        method_id,
        ApproxTokenCounter(),
        context_header=header,
    )
