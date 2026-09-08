"""Strategy genérico de S5: truncar por caracteres (comportamiento actual ElMisio)."""

from __future__ import annotations

import time
from typing import Optional

from prototipo.core.context import (
    CandidateSet,
    Chunk,
    Query,
    ReducedContext,
    RepresentationKind,
)
from prototipo.core.ports import TokenCounter


def truncate_text(text: str, max_chars: int) -> str:
    if not text:
        return ""
    if max_chars <= 0 or len(text) <= max_chars:
        return text
    return text[:max_chars] + "…"


class TruncateCharsReducer:
    """Primer reducer real: no es Identity. ElMisio hoy usa max_chars=1200."""

    method_id = "truncate_chars"
    requires_query = False

    def __init__(self, max_chars: int = 1200):
        self.max_chars = max_chars

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[Query],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        t0 = time.perf_counter()
        limit = budget if budget is not None else self.max_chars
        original = "\n\n".join(c.text for c in candidates.chunks)
        tokens_in = token_counter.count(original)
        new_chunks: list[Chunk] = []
        for chunk in candidates.chunks:
            new_chunks.append(
                Chunk(
                    id=chunk.id,
                    text=truncate_text(chunk.text, limit),
                    score=chunk.score,
                    metadata=dict(chunk.metadata),
                )
            )
        joined = "\n\n".join(c.text for c in new_chunks)
        tokens_out = token_counter.count(joined)
        ratio = (tokens_out / tokens_in) if tokens_in else 1.0
        return ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=new_chunks,
            text=joined,
            method_id=self.method_id,
            params={"max_chars": limit},
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            ratio=ratio,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
