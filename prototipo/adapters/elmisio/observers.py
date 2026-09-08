"""Observer de persistencia ElMisio. S7 no vive dentro de Groq."""

from __future__ import annotations

from prototipo.adapters.elmisio.backend import ensure_backend_on_path
from prototipo.core.context import PipelineContext
from prototipo.core.events import PipelineEvent


class ElMisioPersistObserver:
    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        if event != PipelineEvent.RUN_FINISHED:
            return
        if not ctx.conversation_id or not ctx.llm_result:
            return
        if ctx.extras.get("gate_code"):
            return
        ensure_backend_on_path()
        from App.services.chat_history import save_message

        record = ctx.to_run_record()
        msg_id = save_message(
            conversation_id=ctx.conversation_id,
            message_text=ctx.raw_question,
            detected_category=ctx.extras.get("category"),
            response_text=record.answer,
            tokens_in=record.metrics.tokens_prompt,
            tokens_out=record.metrics.tokens_completion,
            latency_ms=record.metrics.t_total_ms,
        )
        ctx.extras["message_id"] = msg_id
