"""Compatibilidad: los motores viven en `compression/modules/<tecnica>/`.

Este módulo reexporta la firma vieja `(chunks, params, query) -> (chunks, warnings)`
para no romper imports. El lenguaje canónico es TechniqueInput/TechniqueOutput.
"""

from __future__ import annotations

from prototipo.compression.contract import TechniqueInput
from prototipo.compression.modules.compact.engine import CompactEngine
from prototipo.compression.modules.cpc.engine import CpcEngine
from prototipo.compression.modules.exit.engine import ExitEngine
from prototipo.compression.modules.llmlingua2.engine import (
    LLMLingua2Engine,
    drop_tokens_to_budget,
)
from prototipo.compression.modules.longllmlingua.engine import LongLLMLinguaEngine
from prototipo.compression.modules.pruning.engine import PruningEngine
from prototipo.compression.modules.recomp.engine import RecompEngine
from prototipo.compression.modules.rerank.engine import RerankEngine
from prototipo.compression.modules.truncate.engine import TruncateEngine
from prototipo.core.context import Chunk


def _run(engine, chunks, params, query=None, method_id: str | None = None):
    inp = TechniqueInput.from_call(
        method_id or engine.method_id, list(chunks), dict(params or {}), query
    )
    out = engine.apply(inp)
    return out.chunks, out.warnings


def truncate_by_chars(chunks: list[Chunk], params: dict) -> tuple[list[Chunk], list[str]]:
    return _run(TruncateEngine(), chunks, params)


def rerank_chunks(chunks: list[Chunk], params: dict, query) -> tuple[list[Chunk], list[str]]:
    return _run(RerankEngine(), chunks, params, query)


def prune_sentences(chunks: list[Chunk], params: dict, query) -> tuple[list[Chunk], list[str]]:
    return _run(PruningEngine(), chunks, params, query)


def extractive_summary(
    chunks: list[Chunk], params: dict, query, *, method_id: str = "recomp"
) -> tuple[list[Chunk], list[str]]:
    """Wrapper legacy del motor RECOMP extractivo (no el id abstractivo summarization)."""
    return _run(RecompEngine(), chunks, params, query, method_id=method_id)


def prompt_compress(
    chunks: list[Chunk], params: dict, query, *, method_id: str = "llmlingua2"
) -> tuple[list[Chunk], list[str]]:
    return _run(LLMLingua2Engine(), chunks, params, query, method_id=method_id)


def long_prompt_compress(chunks: list[Chunk], params: dict, query) -> tuple[list[Chunk], list[str]]:
    return _run(LongLLMLinguaEngine(), chunks, params, query)


def compact_iterative(chunks: list[Chunk], params: dict, query) -> tuple[list[Chunk], list[str]]:
    return _run(CompactEngine(), chunks, params, query)


def exit_keep_drop(chunks: list[Chunk], params: dict, query) -> tuple[list[Chunk], list[str]]:
    return _run(ExitEngine(), chunks, params, query)


def cpc_score_sentences(chunks: list[Chunk], params: dict, query) -> tuple[list[Chunk], list[str]]:
    return _run(CpcEngine(), chunks, params, query)


__all__ = [
    "compact_iterative",
    "cpc_score_sentences",
    "drop_tokens_to_budget",
    "exit_keep_drop",
    "extractive_summary",
    "long_prompt_compress",
    "prompt_compress",
    "prune_sentences",
    "rerank_chunks",
    "truncate_by_chars",
]
