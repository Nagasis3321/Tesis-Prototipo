"""Adapter LLMLingua-2 → ContextReducer. El núcleo no importa llmlingua."""

from __future__ import annotations

import time
from typing import Optional

from prototipo.core.context import (
    CandidateSet,
    Query,
    ReducedContext,
    RepresentationKind,
)
from prototipo.core.exceptions import RequiresQueryError
from prototipo.core.ports import TokenCounter


class LLMLingua2Reducer:
    """Strategy S5. requires_query=True (question-aware / prompt compression)."""

    method_id = "llmlingua2"
    requires_query = True

    def __init__(self, target_tokens: int = 400, rate: Optional[float] = None):
        self.target_tokens = target_tokens
        self.rate = rate

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[Query],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        if query is None:
            raise RequiresQueryError("llmlingua2")
        try:
            from llmlingua import PromptCompressor  # type: ignore
        except ImportError as exc:
            raise ImportError(
                "LLMLingua no está instalado. Ver prototipo/docs/receta-adopcion-biblioteca.md"
            ) from exc

        t0 = time.perf_counter()
        context = [c.text for c in candidates.chunks]
        origin = "\n\n".join(context)
        tokens_in = token_counter.count(origin)
        compressor = PromptCompressor()
        target = budget if budget is not None else self.target_tokens
        kwargs = {"context": context, "question": query.text, "instruction": ""}
        if self.rate is not None:
            kwargs["rate"] = self.rate
        else:
            kwargs["target_token"] = target
        out = compressor.compress_prompt(**kwargs)
        compressed = out.get("compressed_prompt") or out.get("compressed_prompt_list") or ""
        if isinstance(compressed, list):
            compressed = "\n".join(str(x) for x in compressed)
        tokens_out = int(out.get("compressed_tokens") or token_counter.count(str(compressed)))
        origin_tokens = int(out.get("origin_tokens") or tokens_in)
        ratio = (tokens_out / origin_tokens) if origin_tokens else 1.0
        return ReducedContext(
            kind=RepresentationKind.TEXT,
            text=str(compressed),
            method_id=self.method_id,
            params={"target_tokens": target, "rate": self.rate},
            tokens_in=origin_tokens,
            tokens_out=tokens_out,
            ratio=ratio,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
