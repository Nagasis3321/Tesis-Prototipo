"""Observer RAGAS (S7). No toca el reducer ni el LLM de generación.

Los scores quedan en ctx.extras['ragas']. La persistencia canónica es
lab_ragas_scores vía compare/lab (no JSONL en el hot path).
"""

from __future__ import annotations

from prototipo.core.context import PipelineContext
from prototipo.core.events import PipelineEvent
from prototipo.evaluation.non_human.contract import skipped_ragas
from prototipo.evaluation.non_human.engine import resolve_engine
from prototipo.evaluation.non_human.service import NonHumanAnalysisService


class RagasObserver:
    def __init__(self, *, engine=None) -> None:
        self.engine = engine if engine is not None else resolve_engine()
        self.last_scores: dict = {}
        self._service = NonHumanAnalysisService(engine=self.engine, persist_jsonl=False)

    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        if event != PipelineEvent.RUN_FINISHED:
            return

        question = ""
        if ctx.query is not None:
            question = getattr(ctx.query, "text", "") or ""
        answer = ""
        if ctx.llm_result is not None:
            answer = getattr(ctx.llm_result, "text", "") or ""
        compressed = ""
        if ctx.reduced is not None:
            compressed = getattr(ctx.reduced, "text", None) or ""
            if not compressed:
                try:
                    compressed = ctx.reduced.as_text("ragas_observer")
                except Exception:
                    compressed = ""

        if ctx.candidates is not None:
            from prototipo.evaluation.research.instance import retrieved_texts

            ctx.extras["retrieved_context"] = retrieved_texts(ctx.candidates)

        if not question or not answer:
            self.last_scores = skipped_ragas("missing_question_or_answer")
            self.last_scores["method_id"] = ctx.method_id
            ctx.extras["ragas"] = dict(self.last_scores)
            return

        ragas = self._service.score_triplet(
            question=question,
            answer=answer,
            compressed_context=compressed,
            retrieved_context=ctx.extras.get("retrieved_context")
            if isinstance(ctx.extras.get("retrieved_context"), list)
            else None,
        )
        ragas = dict(ragas)
        ragas["method_id"] = ctx.method_id
        self.last_scores = ragas
        ctx.extras["ragas"] = ragas
