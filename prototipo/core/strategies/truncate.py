"""Strategy genérico de S5: truncar por caracteres (comportamiento actual ElMisio).

Sync mínima con el motor canónico `TruncateEngine` (presupuesto global sobre
el concatenado con `\\n\\n`). `truncate_text` queda como util de string suelta
para callers legacy que no pasan por chunks.
"""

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
    """Corte ciego de un string suelto (sin ellipsis de presupuesto)."""
    if not text:
        return ""
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    return text[:max_chars]


class TruncateCharsReducer:
    """Reducer legacy: delega en TruncateEngine (mismo semántica S5)."""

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
        from prototipo.compression.contract import TechniqueInput
        from prototipo.compression.modules.truncate.engine import TruncateEngine

        t0 = time.perf_counter()
        limit = budget if budget is not None else self.max_chars
        original = "\n\n".join(c.text for c in candidates.chunks)
        tokens_in = token_counter.count(original)
        out = TruncateEngine().apply(
            TechniqueInput.from_call(
                self.method_id,
                list(candidates.chunks),
                {"max_chars": int(limit), "cut": "char"},
                None,
            )
        )
        new_chunks: list[Chunk] = list(out.chunks)
        joined = "\n\n".join(c.text for c in new_chunks if c.text)
        tokens_out = token_counter.count(joined)
        ratio = (tokens_out / tokens_in) if tokens_in else 1.0
        return ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=new_chunks,
            text=joined,
            method_id=self.method_id,
            params={"max_chars": limit, "cut": "char"},
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            ratio=ratio,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
