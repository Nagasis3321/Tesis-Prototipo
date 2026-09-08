"""Estado interno de la cadena de decoradores.

Las técnicas no importan este módulo. Solo lo usan el decorador y el
módulo de definición (`runner`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from prototipo.core.context import (
    CandidateSet,
    Chunk,
    ReducedContext,
    RepresentationKind,
    UserMessage,
    coerce_inbound,
)


@dataclass
class CompressionState:
    user_message: UserMessage
    candidates: CandidateSet = field(default_factory=CandidateSet)
    method_chain: list[str] = field(default_factory=list)
    params_applied: list[dict[str, Any]] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    sequence_name: str = ""

    def to_reduced_context(self) -> ReducedContext:
        chunks = list(self.candidates.chunks)
        text = "\n\n".join(c.text for c in chunks if c.text)
        method_id = self.sequence_name or (
            "+".join(self.method_chain) if self.method_chain else "identity"
        )
        tokens_in = int(self.extras["tokens_in"]) if self.extras.get("tokens_in") is not None else 0
        tokens_out = int(self.extras["tokens_out"]) if self.extras.get("tokens_out") is not None else 0
        if self.extras.get("ratio") is not None:
            ratio = float(self.extras["ratio"])
        else:
            ratio = (tokens_out / tokens_in) if tokens_in else 1.0
        return ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=chunks,
            text=text,
            method_id=method_id,
            params={"steps": list(self.params_applied)},
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            ratio=ratio,
            warnings=list(self.warnings),
        )


def as_user_message(raw) -> UserMessage:
    """Reusa S1: el decorator no inventa otro DTO de mensaje."""
    if isinstance(raw, UserMessage):
        return raw
    from prototipo.core.identity import IdentityQuerySource

    return IdentityQuerySource().load(coerce_inbound(raw))


def as_candidates(raw) -> CandidateSet:
    if raw is None:
        return CandidateSet()
    if isinstance(raw, CandidateSet):
        return raw
    chunks: list[Chunk] = []
    if isinstance(raw, list):
        for i, item in enumerate(raw):
            if isinstance(item, Chunk):
                chunks.append(item)
            elif isinstance(item, str):
                chunks.append(Chunk(id=str(i), text=item))
            elif isinstance(item, dict):
                chunks.append(
                    Chunk(
                        id=str(item.get("id", i)),
                        text=str(item.get("text") or item.get("page_content") or ""),
                        score=float(item.get("score") or 0.0),
                        metadata=dict(item.get("metadata") or {}),
                    )
                )
    return CandidateSet(chunks=chunks)
