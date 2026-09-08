"""Puente S5: una secuencia YAML entra al pipeline como ContextReducer.

El orquestador no conoce técnicas. El decorator arma cada llamado.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import load_sequence
from prototipo.core.context import CandidateSet, ReducedContext, UserMessage
from prototipo.core.exceptions import RequiresQueryError
from prototipo.core.ports import TokenCounter


class SequenceContextReducer:
    """ContextReducer que ejecuta `run_compression_sequence` (cadena de decoradores)."""

    def __init__(
        self,
        sequence: str = "rerank_then_truncate",
        *,
        catalog: MethodCatalog | None = None,
        sequences_dir: Path | None = None,
    ):
        self.catalog = catalog or MethodCatalog.from_file()
        self.sequences_dir = sequences_dir
        self.spec = load_sequence(sequence, sequences_dir=sequences_dir)
        self.method_id = self.spec.name
        self.requires_query = any(
            self.catalog.spec(step.method).requires_query for step in self.spec.steps
        )

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[UserMessage],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        if self.requires_query and not (query and (query.text or "").strip()):
            raise RequiresQueryError(self.method_id)

        reduced = run_compression_sequence(
            self.spec,
            user_message=query or "",
            candidates=candidates,
            catalog=self.catalog,
            sequences_dir=self.sequences_dir,
        )
        joined_in = "\n\n".join(c.text for c in candidates.chunks if c.text)
        joined_out = reduced.text or ""
        tokens_in = token_counter.count(joined_in)
        tokens_out = token_counter.count(joined_out)
        reduced.tokens_in = tokens_in
        reduced.tokens_out = tokens_out
        reduced.ratio = (tokens_out / tokens_in) if tokens_in else 1.0
        if budget is not None:
            reduced.params = {**dict(reduced.params), "budget": budget}
        return reduced
