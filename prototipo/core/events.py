"""Eventos del pipeline. S7 y métricas se cuelgan como Observer, no dentro de S6."""

from __future__ import annotations

from enum import Enum

from prototipo.core.context import PipelineContext


class PipelineEvent(str, Enum):
    GATE_DENIED = "GateDenied"
    QUERY_NORMALIZED = "QueryNormalized"
    CONVERSATION_LOADED = "ConversationLoaded"
    DOCUMENTS_RETRIEVED = "DocumentsRetrieved"
    CONTEXT_REDUCED = "ContextReduced"
    PROMPT_PACKED = "PromptPacked"
    LLM_COMPLETED = "LlmCompleted"
    RUN_FINISHED = "RunFinished"


class EventBus:
    def __init__(self) -> None:
        self._observers: list = []

    def subscribe(self, observer) -> None:
        self._observers.append(observer)

    def emit(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        for observer in self._observers:
            try:
                observer.on_event(event, ctx)
            except Exception as exc:
                ctx.warnings.append(
                    f"observer {type(observer).__name__} falló en {event.value}: {exc}"
                )
