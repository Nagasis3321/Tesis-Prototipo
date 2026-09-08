"""Fachada S1–S4: mensaje, conversación, documentos. S5 vive en el catálogo."""

from __future__ import annotations

from typing import Optional

from prototipo.core.context import IncomingUserPayload, TurnS4Result
from prototipo.core.identity import (
    IdentityConversationSource,
    IdentityQuerySource,
    IdentityRetriever,
)
from prototipo.core.pipeline import Pipeline
from prototipo.core.ports import ConversationSource, QuerySource, Retriever


class ContextTurnManager:
    """Cuatro etapas visibles sin pasar por Groq ni por S5."""

    def __init__(
        self,
        *,
        query_source: Optional[QuerySource] = None,
        conversation_source: Optional[ConversationSource] = None,
        retriever: Optional[Retriever] = None,
        retrieve_k: int = 7,
        method_id: str = "s1_s4",
    ):
        self.pipeline = Pipeline(
            method_id=method_id,
            query_source=query_source or IdentityQuerySource(),
            conversation_source=conversation_source or IdentityConversationSource(),
            retriever=retriever or IdentityRetriever(),
            retrieve_k=retrieve_k,
        )

    def run_until_s4(
        self,
        inbound: IncomingUserPayload | str | dict,
        *,
        user_id: Optional[int] = None,
        conversation_id: Optional[int] = None,
        history: Optional[list] = None,
    ) -> TurnS4Result:
        return self.pipeline.run_until_s4(
            inbound,
            user_id=user_id,
            conversation_id=conversation_id,
            history=history,
        )


def elmisio_s4_manager(*, retrieve_k: int = 7) -> ContextTurnManager:
    """Manager local de tesis: ElMisio S1–S4, historial por payload, sin Groq."""
    from prototipo.adapters.elmisio.conversation import ElMisioConversationSource
    from prototipo.adapters.elmisio.query_source import ElMisioQuerySource
    from prototipo.adapters.elmisio.retriever import ElMisioHybridRetriever

    return ContextTurnManager(
        query_source=ElMisioQuerySource(),
        conversation_source=ElMisioConversationSource(),
        retriever=ElMisioHybridRetriever(),
        retrieve_k=retrieve_k,
        method_id="elmisio_s4",
    )
