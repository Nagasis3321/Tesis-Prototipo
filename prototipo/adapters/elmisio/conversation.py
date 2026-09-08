"""S1 ConversationSource ElMisio: historial del payload HTTP/tests.

El prototipo no levanta Postgres. El front manda `history` en cada turno.
"""

from __future__ import annotations

from prototipo.core.context import ChatTurn, IncomingUserPayload


class ElMisioConversationSource:
    """Usa el historial del payload. Vacío en el primer turno es válido."""

    def __init__(self, history_limit: int = 5):
        self.history_limit = history_limit

    def load(self, inbound: IncomingUserPayload) -> list[ChatTurn]:
        history = list(inbound.history)
        if self.history_limit and len(history) > self.history_limit * 2:
            return history[-(self.history_limit * 2) :]
        return history
