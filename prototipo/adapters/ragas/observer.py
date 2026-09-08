"""Observer RAGAS (S7). No toca el reducer ni Groq."""

from __future__ import annotations

from prototipo.core.context import PipelineContext
from prototipo.core.events import PipelineEvent


class RagasObserver:
    def __init__(self) -> None:
        self.last_scores: dict = {}

    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        if event != PipelineEvent.RUN_FINISHED:
            return
        # C9: llamar ragas.evaluate sobre ctx.query / ctx.reduced / ctx.llm_result.
        # Aquí solo se reserva el gancho para no acoplar S6.
        self.last_scores = {
            "faithfulness": None,
            "answer_relevancy": None,
            "context_precision": None,
            "method_id": ctx.method_id,
        }
        ctx.extras.setdefault("ragas", self.last_scores)
