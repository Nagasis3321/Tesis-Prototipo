"""Decorador de técnica: único punto de llamado y de paso de variables.

Desacopla el módulo de definición de las técnicas concretas:

- El módulo de definición no sabe cómo habla cada técnica.
- Cada técnica no sabe de dónde salen los params ni si hay otras en la cadena.
- No hace falta un DTO nuevo por técnica: se reutilizan `Chunk` y `UserMessage`.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from prototipo.compression.state import CompressionState
from prototipo.compression.technique import TechniqueModule
from prototipo.core.context import CandidateSet, Chunk, UserMessage
from prototipo.core.exceptions import RequiresQueryError


def merge_params(technique: TechniqueModule, step_params: dict | None = None) -> dict[str, Any]:
    """Defaults del catálogo, pisados por el paso de la secuencia."""
    defaults = dict(getattr(technique, "default_params", {}) or {})
    return {**defaults, **dict(step_params or {})}


def prepare_variables(
    technique: TechniqueModule,
    state: CompressionState,
    step_params: dict | None = None,
) -> dict[str, Any]:
    """Arma los argumentos de `compress` a partir del estado.

    La técnica solo recibe este dict desempaquetado. No ve `CompressionState`.
    """
    needs_query = bool(getattr(technique, "requires_query", False))
    query: Optional[UserMessage] = state.user_message if needs_query else None
    if needs_query and not (query and (query.text or "").strip()):
        raise RequiresQueryError(technique.method_id)
    return {
        "chunks": list(state.candidates.chunks),
        "params": merge_params(technique, step_params),
        "query": query,
    }


class TechniqueDecorator:
    """Envuelve la cadena previa y una técnica.

    Al llamarse:

    1. Ejecuta el decorador interno (técnicas anteriores de la secuencia).
    2. Prepara chunks / params / query.
    3. Llama `technique.compress`.
    4. Escribe el resultado de vuelta en el estado, sin que la técnica lo toque.
    """

    def __init__(
        self,
        wrapped: Callable[[CompressionState], CompressionState],
        technique: TechniqueModule,
        step_params: dict | None = None,
    ):
        self.wrapped = wrapped
        self.technique = technique
        self.step_params = dict(step_params or {})

    def __call__(self, state: CompressionState) -> CompressionState:
        state = self.wrapped(state)
        variables = prepare_variables(self.technique, state, self.step_params)
        chunks = self.technique.compress(**variables)
        return apply_result(state, self.technique, variables["params"], chunks)


def apply_result(
    state: CompressionState,
    technique: TechniqueModule,
    params: dict[str, Any],
    chunks: list[Chunk],
) -> CompressionState:
    """El estado lo actualiza el decorador, no la técnica."""
    isolated = [
        Chunk(
            id=chunk.id,
            text=chunk.text,
            score=chunk.score,
            metadata=dict(chunk.metadata),
        )
        for chunk in chunks
    ]
    state.candidates = CandidateSet(
        chunks=isolated,
        route=state.candidates.route,
    )
    state.method_chain.append(technique.method_id)
    state.params_applied.append({technique.method_id: dict(params)})
    state.warnings.extend(list(getattr(technique, "last_warnings", []) or []))
    extras = dict(getattr(technique, "last_extras", {}) or {})
    if extras:
        state.extras[technique.method_id] = extras
        if "tokens_in" not in state.extras and extras.get("tokens_in") is not None:
            state.extras["tokens_in"] = extras["tokens_in"]
        if extras.get("tokens_out") is not None:
            state.extras["tokens_out"] = extras["tokens_out"]
        tokens_in = state.extras.get("tokens_in") or 0
        tokens_out = state.extras.get("tokens_out")
        if tokens_out is not None:
            state.extras["ratio"] = (tokens_out / tokens_in) if tokens_in else 1.0
    if hasattr(technique, "last_warnings"):
        technique.last_warnings = []
    return state


def identity_chain(state: CompressionState) -> CompressionState:
    return state


def build_decorator_chain(
    techniques_and_params: list[tuple[TechniqueModule, dict]],
) -> Callable[[CompressionState], CompressionState]:
    """API del módulo de definición: secuencia → cadena de decoradores.

    El primer paso queda adentro; el último envuelve afuera.
    """
    chain: Callable[[CompressionState], CompressionState] = identity_chain
    for technique, params in techniques_and_params:
        chain = TechniqueDecorator(chain, technique, params)
    return chain
