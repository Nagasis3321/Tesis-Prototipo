"""Observer S7: cada corrida del pipeline alimenta al agente gestor."""

from __future__ import annotations

from prototipo.core.context import PipelineContext
from prototipo.core.events import PipelineEvent
from prototipo.data.agent import data_agent


class DataManagerObserver:
    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        if event != PipelineEvent.RUN_FINISHED:
            return
        try:
            data_agent().observe_run(ctx.to_run_record())
        except Exception:
            return
