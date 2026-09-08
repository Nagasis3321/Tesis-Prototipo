"""Utilidades offline. Los wrappers de engines se cargan lazy para no ciclar con contract."""

from prototipo.compression.offline.text import (
    clone_chunk,
    count_tokens,
    joined_text,
    overlap_score,
    query_text,
    split_sentences,
    tokenize,
)

_ENGINE_EXPORTS = {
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
}

__all__ = [
    "clone_chunk",
    "compact_iterative",
    "count_tokens",
    "cpc_score_sentences",
    "drop_tokens_to_budget",
    "exit_keep_drop",
    "extractive_summary",
    "joined_text",
    "long_prompt_compress",
    "overlap_score",
    "prompt_compress",
    "prune_sentences",
    "query_text",
    "rerank_chunks",
    "split_sentences",
    "tokenize",
    "truncate_by_chars",
]


def __getattr__(name: str):
    if name in _ENGINE_EXPORTS:
        from prototipo.compression.offline import engines

        return getattr(engines, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
