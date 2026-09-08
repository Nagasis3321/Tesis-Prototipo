"""Lenguaje compartido de S5.

Toda técnica —identity, truncate, rerank, pruning, RECOMP, LLMLingua-2,
LongLLMLingua, CompAct, EXIT, CPC— habla **este** idioma. El decorator
sigue llamando `compress(chunks, params, query) -> list[Chunk]`; el motor
interno no ve `CompressionState`.

No inventar DTOs por técnica. No importar `llmlingua` / transformers desde
`core/`. No mutar los chunks de entrada: clonar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Protocol, runtime_checkable

from prototipo.compression.offline.text import (
    clone_chunk,
    count_tokens,
    joined_text,
    param_float,
    param_int,
    query_text,
)
from prototipo.core.context import Chunk, UserMessage

FAMILY_CONTROL = "control"
FAMILY_TRUNCATE = "truncate"
FAMILY_RERANK = "rerank"
FAMILY_PRUNE = "prune"
FAMILY_SUMMARIZE = "summarize"
FAMILY_PROMPT = "prompt"
FAMILY_COMPACT = "compact"

UNIT_CHUNK = "chunk"
UNIT_SENTENCE = "sentence"
UNIT_TOKEN = "token"

BACKEND_OFFLINE = "offline"
BACKEND_LIBRARY = "library"

# Claves de metadata que **todas** las técnicas pueden leer/escribir.
# Una cadena YAML las usa para no re-tokenizar ni re-adivinar la familia.
META_FAMILY = "s5_family"
META_UNIT = "s5_unit"
META_BACKEND = "s5_backend"
META_EXTRACTIVE = "s5_extractive"
META_METHOD = "s5_method"


@dataclass(frozen=True)
class TechniqueInput:
    """Entrada canónica de un motor. Equivale a lo que arma el decorator."""

    method_id: str
    chunks: tuple[Chunk, ...]
    params: Mapping[str, Any]
    query: Optional[UserMessage] = None

    @classmethod
    def from_call(
        cls,
        method_id: str,
        chunks: list[Chunk],
        params: dict[str, Any] | None,
        query: Optional[UserMessage],
    ) -> "TechniqueInput":
        return cls(
            method_id=method_id,
            chunks=tuple(chunks),
            params=dict(params or {}),
            query=query,
        )

    @property
    def query_text(self) -> str:
        return query_text(self.query)

    @property
    def origin_text(self) -> str:
        return joined_text(self.chunks)

    def param_int(self, key: str, default: int) -> int:
        return param_int(dict(self.params), key, default)

    def param_float(self, key: str, default: float) -> float:
        return param_float(dict(self.params), key, default)

    def param_str(self, key: str, default: str) -> str:
        value = self.params.get(key, default)
        if value is None or value == "":
            return default
        return str(value)


@dataclass
class TechniqueOutput:
    """Salida canónica. El decorator solo toma `chunks`; warnings van al estado."""

    chunks: list[Chunk]
    warnings: list[str] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)

    def stamped(self, *, family: str, unit: str, extractive: bool, method_id: str, backend: str = BACKEND_OFFLINE) -> "TechniqueOutput":
        out_text = joined_text(self.chunks)
        if self.extras.get("tokens_in") is None:
            self.extras["tokens_in"] = int(self.extras.get("tokens_in_hint") or 0)
        self.extras.setdefault("tokens_out", count_tokens(out_text))
        self.extras.update(
            {
                "family": family,
                "unit": unit,
                "extractive": extractive,
                "backend": backend,
                "method_id": method_id,
            }
        )
        stamped_chunks = [
            clone_chunk(
                chunk,
                metadata={
                    **dict(chunk.metadata),
                    META_FAMILY: family,
                    META_UNIT: unit,
                    META_BACKEND: backend,
                    META_EXTRACTIVE: extractive,
                    META_METHOD: method_id,
                },
            )
            for chunk in self.chunks
        ]
        return TechniqueOutput(chunks=stamped_chunks, warnings=list(self.warnings), extras=dict(self.extras))


@runtime_checkable
class CompressionEngine(Protocol):
    """Puerto interno de un módulo de técnica. Una clase, un paper/familia."""

    method_id: str
    family: str
    unit: str
    extractive: bool

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        ...
