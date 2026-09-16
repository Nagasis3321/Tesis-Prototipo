"""Elige el LLM de runtime: un solo S6 (Haiku) para todos los brazos del compare.

Las técnicas de S5 (truncate, pruning, LLMLingua, DistilBART, …) siguen
usando sus motores locales. Este cliente solo genera la respuesta ciudadana.
"""

from __future__ import annotations

import logging
import threading

from prototipo.core.identity import (
    EchoLlmClient,
    ExtractiveLlmClient,
    IdentityPromptBuilder,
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

    def complete(self, prompt):
        from prototipo.generation.answer_format import sanitize_llm_result

        try:
            result = self.primary.complete(prompt)
            if result and (result.text or "").strip():
                return sanitize_llm_result(result)
        except Exception:
            _LOG.exception("LLM externo falló; se usa el contexto comprimido")
        return sanitize_llm_result(self.fallback.complete(prompt))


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
