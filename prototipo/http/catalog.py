"""Catálogo público S5 + aplicación de una técnica o secuencia.

El frontend elige ids. Este módulo no conoce Angular.
"""

from __future__ import annotations

import time
from typing import Any, Literal, Optional

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import list_named_sequences, load_sequence
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.core.context import CandidateSet, ReducedContext
from prototipo.core.exceptions import UnknownMethodError
from prototipo.core.trials import MAX_PARALLEL_TECHNIQUES

EVAL_TYPES: list[dict[str, Any]] = [
    {
        "id": "likert",
        "title": "Likert (humano)",
        "summary": "Valorás una respuesta del 1 al 5, sin ver el nombre de la técnica.",
    },
    {
        "id": "compare",
        "title": "Comparación ciega",
        "summary": (
            "La misma pregunta, hasta 3 técnicas distintas. "
            "Elegís cuál respuesta te sirve más (A / B / C)."
        ),
    },
]

ANSWER_LABELS = ("A", "B", "C")


def catalog_payload() -> dict[str, Any]:
    catalog = MethodCatalog.from_file()
    techniques: list[dict[str, Any]] = []
    for method_id in catalog.known():
        spec = catalog.spec(method_id)
        techniques.append(
            {
                "id": spec.method_id,
                "kind": "technique",
                "label": spec.method_id,
                "description": spec.description,
                "requires_query": spec.requires_query,
            }
        )
    sequences: list[dict[str, Any]] = []
    for name in list_named_sequences():
        spec = load_sequence(name)
        sequences.append(
            {
                "id": spec.name,
                "kind": "sequence",
                "label": spec.name,
                "description": (spec.description or "").strip(),
                "steps": [step.method for step in spec.steps],
            }
        )
    return {
        "api_version": "v1",
        "max_parallel": MAX_PARALLEL_TECHNIQUES,
        "techniques": techniques,
        "sequences": sequences,
        "eval_types": list(EVAL_TYPES),
    }


def method_kind(method_id: str) -> Literal["technique", "sequence"]:
    name = (method_id or "").strip() or "identity"
    if name in set(list_named_sequences()):
        return "sequence"
    catalog = MethodCatalog.from_file()
    if name in catalog.known():
        return "technique"
    raise UnknownMethodError(name)


def apply_method(method_id: str, user_message, candidates) -> ReducedContext:
    """Aplica un id de catálogo o una secuencia YAML. Puerto compress estándar."""
    name = (method_id or "").strip() or "identity"
    catalog = MethodCatalog.from_file()
    started = time.perf_counter()
    if name in set(list_named_sequences()):
        reduced = run_compression_sequence(name, user_message, candidates, catalog=catalog)
    elif name not in catalog.known():
        raise UnknownMethodError(name)
    else:
        spec = catalog.spec(name)
        technique = catalog.build(name)
        chain = TechniqueDecorator(identity_chain, technique, spec.default_params)
        state = CompressionState(
            user_message=as_user_message(user_message),
            candidates=as_candidates(candidates),
            sequence_name=name,
        )
        reduced = chain(state).to_reduced_context()
    elapsed = max(0, int((time.perf_counter() - started) * 1000))
    reduced.latency_ms = max(int(reduced.latency_ms or 0), elapsed)
    _ensure_token_metrics(reduced, candidates)
    return reduced


def _ensure_token_metrics(reduced: ReducedContext, candidates) -> None:
    from prototipo.core.identity import ApproxTokenCounter

    counter = ApproxTokenCounter()
    if int(reduced.tokens_in or 0) <= 0:
        texts = []
        chunks = getattr(candidates, "chunks", None)
        if chunks:
            texts = [chunk.text for chunk in chunks if getattr(chunk, "text", None)]
        reduced.tokens_in = counter.count("\n\n".join(texts)) if texts else 0
    if int(reduced.tokens_out or 0) <= 0:
        try:
            text = reduced.as_text() or reduced.text or ""
        except Exception:
            text = reduced.text or ""
        reduced.tokens_out = counter.count(text)
    if reduced.tokens_in:
        reduced.ratio = (reduced.tokens_out / reduced.tokens_in) if reduced.tokens_in else 1.0


def candidates_as_dicts(candidates: Optional[CandidateSet]) -> list[dict[str, Any]]:
    if candidates is None:
        return []
    out: list[dict[str, Any]] = []
    for chunk in candidates.chunks:
        out.append(
            {
                "id": chunk.id,
                "text": chunk.text,
                "score": chunk.score,
                "metadata": dict(chunk.metadata or {}),
            }
        )
    return out
