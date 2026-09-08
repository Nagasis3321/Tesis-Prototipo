"""S6 PromptBuilder: replica el layout actual de process_chain (contexto como assistant)."""

from __future__ import annotations

from prototipo.adapters.elmisio.backend import load_system_template
from prototipo.core.context import ChatTurn, PackedPrompt, ReducedContext, UserMessage
from prototipo.core.ports import TokenCounter


class ElMisioPromptBuilder:
    """Preserva el contrato implícito del system prompt de ElMisio."""

    def __init__(self, template: str | None = None):
        self._template = template

    def build(
        self,
        query: UserMessage,
        reduced: ReducedContext,
        template: str,
        method_id: str,
        token_counter: TokenCounter,
    ) -> PackedPrompt:
        system = self._template or template or load_system_template()
        messages: list[ChatTurn] = [ChatTurn(role="system", content=system)]
        messages.extend(query.history)
        aliases = (query.extras or {}).get("aliases_for_api")
        if aliases:
            messages.append(
                ChatTurn(role="assistant", content=f"[Nota de alias]: {aliases}")
            )
        context_text = reduced.as_text("elmisio_prompt_builder")
        if context_text:
            messages.append(
                ChatTurn(
                    role="assistant",
                    content=(
                        "Contexto de documentos (no citar literalmente, "
                        "usar para fundamentar):\n"
                        + context_text
                    ),
                )
            )
        messages.append(query.current_turn())
        return PackedPrompt(
            messages=messages,
            method_id=method_id,
            token_estimate=token_counter.count_messages(messages),
        )
