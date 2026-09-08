"""Puerto de una técnica de compresión.

La técnica no conoce a otras técnicas ni al estado de la secuencia.
Solo ve tipos que ya existen en el núcleo: `Chunk`, `UserMessage` y un dict de params.
El `TechniqueDecorator` es quien arma esa llamada.
"""

from __future__ import annotations

from typing import Any, Optional, Protocol, runtime_checkable

from prototipo.core.context import Chunk, UserMessage


@runtime_checkable
class TechniqueModule(Protocol):
    method_id: str
    requires_query: bool
    default_params: dict

    def compress(
        self,
        chunks: list[Chunk],
        params: dict[str, Any],
        query: Optional[UserMessage] = None,
    ) -> list[Chunk]:
        """Devolver los chunks resultantes. Identity no altera el texto."""
        ...


class ImplementedTechnique:
    """Base de técnicas reales. El warning de stub no aplica."""

    method_id = "identity"
    requires_query = False
    default_params: dict = {}

    def __init__(self) -> None:
        self.last_warnings: list[str] = []
        self.last_extras: dict[str, Any] = {}

    def compress(
        self,
        chunks: list[Chunk],
        params: dict[str, Any],
        query: Optional[UserMessage] = None,
    ) -> list[Chunk]:
        self.last_warnings = []
        self.last_extras = {}
        return self._compress(list(chunks), dict(params or {}), query)

    def _compress(
        self,
        chunks: list[Chunk],
        params: dict[str, Any],
        query: Optional[UserMessage] = None,
    ) -> list[Chunk]:
        return list(chunks)


class EngineTechnique(ImplementedTechnique):
    """Puente catálogo → motor. El YAML y el decorator no ven el paper; ven `compress`."""

    engine_cls: type | None = None

    def __init__(self) -> None:
        super().__init__()
        if self.engine_cls is None:
            raise TypeError(f"{type(self).__name__} no declaró engine_cls")
        self.engine = self.engine_cls()

    def _compress(
        self,
        chunks: list[Chunk],
        params: dict[str, Any],
        query: Optional[UserMessage] = None,
    ) -> list[Chunk]:
        from prototipo.compression.contract import TechniqueInput

        # El decorator sigue viendo compress(chunks, params, query).
        # El motor habla TechniqueInput → TechniqueOutput (proceso de la técnica).
        output = self.engine.apply(
            TechniqueInput.from_call(self.method_id, chunks, params, query)
        )
        self.last_warnings = list(output.warnings)
        self.last_extras = dict(output.extras)
        return list(output.chunks)


class StubTechnique:
    """Base de tests/probes: deja el contexto igual y avisa que es un stub."""

    method_id = "identity"
    requires_query = False
    default_params: dict = {}
    last_warnings: list[str] = []

    def compress(
        self,
        chunks: list[Chunk],
        params: dict[str, Any],
        query: Optional[UserMessage] = None,
    ) -> list[Chunk]:
        self.last_warnings = [
            f"{self.method_id}: lógica de compresión no aplicada (stub)"
        ]
        return list(chunks)
