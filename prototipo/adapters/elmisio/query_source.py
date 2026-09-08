"""S1 QuerySource ElMisio: solo el texto del turno actual (historial = ConversationSource)."""

from __future__ import annotations

from prototipo.core.context import IncomingUserPayload, UserMessage


class ElMisioQuerySource:
    """Normaliza el shape del front (`question`) a `UserMessage`.

    El historial lo resuelve `ConversationSource`. Si el payload ya trae
    `history`, se copia para no romper tests que llaman a este adapter solo.
    """

    def load(self, inbound: IncomingUserPayload) -> UserMessage:
        user_id = inbound.user_id
        return UserMessage(
            text=(inbound.text or "").strip(),
            history=list(inbound.history),
            conversation_id=inbound.conversation_id,
            user_id=int(user_id) if user_id is not None else None,
            extras=dict(inbound.extras),
        )
