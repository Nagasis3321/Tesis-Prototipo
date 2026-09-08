"""S6 LlmClient: ChatGroq. No se monta en /answer/; el producto sigue usando process_chain."""

from __future__ import annotations

import os
import time

from prototipo.core.context import ChatTurn, LlmResult, PackedPrompt
from prototipo.core.exceptions import UnsupportedRepresentationError


class ElMisioGroqClient:
    name = "groq_llama70b"
    accepts_embeddings = False

    def __init__(self, model: str = "llama-3.3-70b-versatile", temperature: float = 1.0):
        self.model = model
        self.temperature = temperature

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        from prototipo.adapters.elmisio.backend import ensure_backend_on_path

        ensure_backend_on_path()
        from langchain_groq import ChatGroq

        api_key = os.getenv("GROQ_API_KEY")
        client = ChatGroq(
            temperature=self.temperature, model=self.model, api_key=api_key
        )
        lc_messages = [_to_lc(turn) for turn in prompt.messages]
        t0 = time.perf_counter()
        response = client.invoke(lc_messages)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        usage = (
            getattr(response, "usage_metadata", None)
            or getattr(response, "response_metadata", None)
            or {}
        )
        tokens_in = usage.get("input_tokens") or usage.get("prompt_tokens")
        tokens_out = usage.get("output_tokens") or usage.get("completion_tokens")
        return LlmResult(
            text=getattr(response, "content", str(response)),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            model=self.model,
            provider="groq",
        )


def _to_lc(turn: ChatTurn):
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

    if turn.role == "system":
        return SystemMessage(content=turn.content)
    if turn.role == "assistant":
        return AIMessage(content=turn.content)
    return HumanMessage(content=turn.content)


def refuse_embeddings(kind: str) -> None:
    raise UnsupportedRepresentationError(kind, ElMisioGroqClient.name)
