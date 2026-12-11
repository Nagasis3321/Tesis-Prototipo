"""Elige el LLM de runtime para todos los brazos del compare.

Por defecto: Gemini (si hay clave). Anthropic quedó fuera del cascade.
Fallo externo → extractivo local.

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
_BALANCE_RR = 0
_BALANCE_RR_LOCK = threading.Lock()


class ResilientLlmClient:
    """Intenta el modelo externo; si falla, usa el contexto comprimido."""

    name = "gemini"
    accepts_embeddings = False

    def __init__(self, primary: LlmClient, fallback: LlmClient):
        self.primary = primary
        self.fallback = fallback
        self.name = getattr(primary, "name", "gemini")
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


class LoadAwareExternalLlmClient:
    """Gemini primero; bajo carga LLM alta, round-robin Gemini↔Anthropic.

    Si el primario falla o viene vacío, intenta el secundario. El extractivo
    local lo aporta `ResilientLlmClient` por fuera.
    """

    name = "gemini"
    accepts_embeddings = False

    def __init__(self, preferred: LlmClient, alternate: LlmClient):
        self.preferred = preferred
        self.alternate = alternate
        self.name = getattr(preferred, "name", "gemini")
        self.accepts_embeddings = bool(
            getattr(preferred, "accepts_embeddings", False)
        )
        self.last_stream_result: LlmResult | None = None

    def _high_load(self) -> bool:
        from prototipo.http.compare_limits import compare_inflight_status
        from prototipo.secrets import llm_balance_ratio

        st = compare_inflight_status()
        inflight = int(st.get("compare_llm_inflight") or 0)
        max_n = max(1, int(st.get("compare_llm_inflight_max") or 1))
        return inflight >= max(1, int(max_n * llm_balance_ratio()))

    def _pick_order(self) -> tuple[LlmClient, LlmClient, bool]:
        global _BALANCE_RR
        balanced = self._high_load()
        if not balanced:
            return self.preferred, self.alternate, False
        with _BALANCE_RR_LOCK:
            _BALANCE_RR += 1
            use_alt = (_BALANCE_RR % 2) == 0
        if use_alt:
            return self.alternate, self.preferred, True
        return self.preferred, self.alternate, True

    def complete(self, prompt):
        from prototipo.generation.answer_format import sanitize_llm_result

        primary, secondary, balanced = self._pick_order()
        self.name = getattr(primary, "name", self.name)
        try:
            result = primary.complete(prompt)
            if result and (result.text or "").strip():
                cleaned = sanitize_llm_result(result)
                extras = dict(getattr(cleaned, "extras", None) or {})
                extras["llm_route"] = getattr(primary, "name", "")
                extras["llm_load_balanced"] = balanced
                cleaned.extras = extras
                return cleaned
        except Exception as exc:
            _LOG.warning(
                "LLM primario (%s) falló; pruebo secundario (%s): %s",
                getattr(primary, "name", "?"),
                getattr(secondary, "name", "?"),
                type(exc).__name__,
            )
        result = secondary.complete(prompt)
        cleaned = sanitize_llm_result(result)
        extras = dict(getattr(cleaned, "extras", None) or {})
        extras["llm_route"] = getattr(secondary, "name", "")
        extras["llm_provider_failover"] = True
        extras["llm_load_balanced"] = balanced
        cleaned.extras = extras
        self.name = getattr(secondary, "name", self.name)
        return cleaned

    def stream(self, prompt: PackedPrompt) -> Iterator[str]:
        from prototipo.generation.answer_format import sanitize_llm_result

        primary, secondary, balanced = self._pick_order()
        self.name = getattr(primary, "name", self.name)
        try:
            primary_stream = getattr(primary, "stream", None)
            if callable(primary_stream):
                for delta in primary_stream(prompt):
                    yield delta
                raw = getattr(primary, "last_stream_result", None)
                if raw is not None and (raw.text or "").strip():
                    cleaned = sanitize_llm_result(raw)
                    extras = dict(getattr(cleaned, "extras", None) or {})
                    extras["llm_route"] = getattr(primary, "name", "")
                    extras["llm_load_balanced"] = balanced
                    cleaned.extras = extras
                    self.last_stream_result = cleaned
                    return
            else:
                result = primary.complete(prompt)
                if result and (result.text or "").strip():
                    cleaned = sanitize_llm_result(result)
                    extras = dict(getattr(cleaned, "extras", None) or {})
                    extras["llm_route"] = getattr(primary, "name", "")
                    extras["llm_load_balanced"] = balanced
                    cleaned.extras = extras
                    self.last_stream_result = cleaned
                    for chunk in text_stream_chunks(cleaned.text):
                        yield chunk
                    return
        except Exception:
            _LOG.exception(
                "LLM primario (%s) stream falló; pruebo secundario",
                getattr(primary, "name", "?"),
            )

        secondary_stream = getattr(secondary, "stream", None)
        if callable(secondary_stream):
            for delta in secondary_stream(prompt):
                yield delta
            raw = getattr(secondary, "last_stream_result", None)
            cleaned = sanitize_llm_result(raw) if raw is not None else None
            if cleaned is not None:
                extras = dict(getattr(cleaned, "extras", None) or {})
                extras["llm_route"] = getattr(secondary, "name", "")
                extras["llm_provider_failover"] = True
                extras["llm_load_balanced"] = balanced
                cleaned.extras = extras
            self.last_stream_result = cleaned
            self.name = getattr(secondary, "name", self.name)
            return
        cleaned = sanitize_llm_result(secondary.complete(prompt))
        extras = dict(getattr(cleaned, "extras", None) or {})
        extras["llm_route"] = getattr(secondary, "name", "")
        extras["llm_provider_failover"] = True
        extras["llm_load_balanced"] = balanced
        cleaned.extras = extras
        self.last_stream_result = cleaned
        self.name = getattr(secondary, "name", self.name)
        for chunk in text_stream_chunks(cleaned.text):
            yield chunk


def iter_llm_text_chunks(llm: LlmClient, prompt: PackedPrompt) -> Iterator[str]:
    """Yield deltas de texto. Deja el LlmResult final en `llm.last_stream_result`."""
    from prototipo.generation.answer_guard import guarded_complete, pre_llm_guard

    skipped = pre_llm_guard(prompt)
    if skipped is not None:
        setattr(llm, "last_stream_result", skipped)
        for chunk in text_stream_chunks(skipped.text or ""):
            yield chunk
        return
    stream_fn = getattr(llm, "stream", None)
    if callable(stream_fn):
        yield from stream_fn(prompt)
        return
    result = guarded_complete(llm, prompt)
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


def reset_runtime_llm_for_tests() -> None:
    """Limpia el singleton (solo tests)."""
    global _LIVE_LLM
    with _LIVE_LLM_LOCK:
        _LIVE_LLM = None


def _build_live_llm_chain() -> LlmClient:
    """Cascade: solo Gemini → extractivo local. Anthropic no se usa."""
    from prototipo.adapters.gemini.llm import GeminiClient
    from prototipo.secrets import gemini_api_key

    extractive = ExtractiveLlmClient()
    gemini = GeminiClient() if gemini_api_key() else None
    if gemini is None:
        return extractive
    return ResilientLlmClient(gemini, extractive)


def resolve_runtime_llm() -> LlmClient:
    if live_llm_blocked():
        return EchoLlmClient()
    if not live_llm_enabled():
        return ExtractiveLlmClient()
    global _LIVE_LLM
    with _LIVE_LLM_LOCK:
        if _LIVE_LLM is None:
            _LIVE_LLM = _build_live_llm_chain()
        return _LIVE_LLM


def runtime_llm_name() -> str:
    return getattr(resolve_runtime_llm(), "name", "echo")


def build_prompt(
    user_message,
    reduced,
    method_id: str,
    template: str | None = None,
):
    from prototipo.core.identity import ApproxTokenCounter
    from prototipo.generation.tramite_focus import prepare_context_for_llm

    chosen = template if template is not None else COMPARE_TEMPLATE
    header = COMPARE_CONTEXT_HEADER
    if chosen == DEFAULT_TEMPLATE:
        header = "Contexto de documentos:\n"
        prepared_reduced = reduced
    else:
        prepared = prepare_context_for_llm(
            reduced,
            user_message,
            technique_id=method_id,
            skip_focus=True,
        )
        prepared_reduced = prepared.reduced
    return IdentityPromptBuilder().build(
        user_message,
        prepared_reduced,
        chosen,
        method_id,
        ApproxTokenCounter(),
        context_header=header,
    )
