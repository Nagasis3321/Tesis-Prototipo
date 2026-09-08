"""Gate de producto: indebidos, suspensión, cupo diario. No se mezcla con S5."""

from __future__ import annotations

from prototipo.adapters.elmisio.backend import ensure_backend_on_path
from prototipo.core.context import PipelineContext
from prototipo.core.exceptions import GateDeniedError


class ElMisioSecurityGate:
    def __init__(self, max_tokens_daily: int = 20000):
        self.max_tokens_daily = max_tokens_daily

    def check(self, ctx: PipelineContext) -> None:
        ensure_backend_on_path()
        from App.services.chat_history import get_tokens_used_in_last_day
        from App.services.user_suspension import (
            check_bad_message,
            is_user_suspended,
            suspend_user,
        )

        user_id = int(ctx.user_id or 0)
        question = ctx.raw_question or ""
        bad_message, severity, reason = check_bad_message(question)
        if bad_message:
            suspend_user(user_id, question, severity, reason)

        suspended, suspension_data = is_user_suspended(user_id)
        if suspended:
            why = (suspension_data or {}).get("reason") or "Mensaje indebido"
            end = (suspension_data or {}).get("effective_end") or (
                suspension_data or {}
            ).get("end_suspension")
            raise GateDeniedError(
                "901",
                f"Tu cuenta esta temporalmente suspendida, razon: {why}. "
                f"La suspension finaliza el {end}. 901",
            )

        daily = get_tokens_used_in_last_day(user_id=user_id)
        used = (daily.get("tokens_in") or 0) + (daily.get("tokens_out") or 0)
        if used >= self.max_tokens_daily:
            raise GateDeniedError(
                "900",
                "Ha llegado al limite de mensajes diarios permitidos con este Chatbot, "
                "intente de nuevo mas tarde. 900",
            )
