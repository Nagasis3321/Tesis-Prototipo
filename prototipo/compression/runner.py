"""Módulo de definición: catálogo + secuencia → cadena de TechniqueDecorator.

No llama a las técnicas directo. `build_decorator_chain` arma el llamado y
el paso de variables (chunks, params, query) para cada paso.
"""

from __future__ import annotations

from pathlib import Path

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import build_decorator_chain
from prototipo.compression.sequence import CompressionSequence, load_sequence
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.core.context import ReducedContext


def run_compression_sequence(
    sequence: str | Path | CompressionSequence | dict,
    user_message,
    candidates=None,
    *,
    catalog: MethodCatalog | None = None,
    sequences_dir: Path | None = None,
) -> ReducedContext:
    """Aplica la secuencia nombrada al mensaje del usuario.

    `sequence`: nombre del archivo (`rerank_then_truncate`), path, o mapping.
    Cada paso se ejecuta a través de `TechniqueDecorator`. Las técnicas del
    catálogo comprimen con motores extractivos offline.
    """
    catalog = catalog or MethodCatalog.from_file()
    if isinstance(sequence, CompressionSequence):
        spec = sequence
    elif isinstance(sequence, dict):
        spec = CompressionSequence.from_mapping(sequence)
    else:
        spec = load_sequence(sequence, sequences_dir=sequences_dir)

    pairs = []
    for step in spec.steps:
        technique = catalog.build(step.method)
        pairs.append((technique, step.params))
    chain = build_decorator_chain(pairs)

    state = CompressionState(
        user_message=as_user_message(user_message),
        candidates=as_candidates(candidates),
        sequence_name=spec.name,
    )
    state = chain(state)
    return state.to_reduced_context()
