"""Observers S7: métricas, debug, persistencia. Plug-and-play igual que las técnicas."""

from __future__ import annotations

from prototipo.core.context import PipelineContext
from prototipo.core.events import PipelineEvent


class RecordingObserver:
    """Observer de prueba: guarda eventos en orden."""

    def __init__(self) -> None:
        self.events: list[PipelineEvent] = []

    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        self.events.append(event)


class MetricsObserver:
    """Audita T_comp / T_inf / % compresión sobre el PipelineContext."""

    def __init__(self) -> None:
        self.last_metrics: dict = {}

    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        if event != PipelineEvent.RUN_FINISHED:
            return
        record = ctx.to_run_record()
        self.last_metrics = record.metrics.as_dict()
        self.last_metrics["method_id"] = record.method_id


class DebugPrintObserver:
    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled

    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        if not self.enabled:
            return
        extra = ""
        if event == PipelineEvent.CONTEXT_REDUCED and ctx.reduced:
            extra = f" method={ctx.reduced.method_id} ratio={ctx.reduced.ratio:.3f}"
        elif event == PipelineEvent.LLM_COMPLETED and ctx.llm_result:
            extra = f" provider={ctx.llm_result.provider}"
        print(f"[prototipo] {event.value}{extra}")
