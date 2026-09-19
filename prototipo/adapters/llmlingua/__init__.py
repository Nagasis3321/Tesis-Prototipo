"""Adapter de la familia LLMLingua (Microsoft) al puerto ContextReducer."""

from prototipo.adapters.llmlingua.reducer import (
    DEFAULT_LLMLINGUA2_MODEL,
    LLMLingua2Reducer,
    get_prompt_compressor,
    reset_prompt_compressor_cache,
)

__all__ = [
    "DEFAULT_LLMLINGUA2_MODEL",
    "LLMLingua2Reducer",
    "get_prompt_compressor",
    "reset_prompt_compressor_cache",
]
