"""Costo estimado de tokens (USD). No factura: sirve para comparar políticas.

Precios por millón de tokens, orden de magnitud 2026. Actualizar si cambia
el proveedor del experimento. El producto ElMisio usa Groq; el compare de
tesis usa Claude cuando hay secreto.

Concepto de cost_* vs reduce_ms: prototipo/evaluation/METRICAS.md.
"""

from __future__ import annotations

from typing import Any

# USD / 1M tokens. Fuentes: listados públicos Groq / Anthropic (aprox.).
PROVIDERS: dict[str, dict[str, Any]] = {
    "groq_llama70": {
        "label": "Groq Llama 3.3 70B (producto ElMisio)",
        "usd_per_m_input": 0.59,
        "usd_per_m_output": 0.79,
        "source": "groq.com/pricing (orden de magnitud)",
    },
    "claude_sonnet": {
        "label": "Anthropic Claude Sonnet (compare tesis)",
        "usd_per_m_input": 3.0,
        "usd_per_m_output": 15.0,
        # Prompt cache: write ~1.25× input, read ~0.1× input (orden de magnitud).
        "usd_per_m_cache_write": 3.75,
        "usd_per_m_cache_read": 0.30,
        "source": "anthropic.com/pricing (orden de magnitud)",
    },
    "claude_haiku": {
        "label": "Anthropic Claude Haiku (compare tesis)",
        "usd_per_m_input": 1.0,
        "usd_per_m_output": 5.0,
        "usd_per_m_cache_write": 1.25,
        "usd_per_m_cache_read": 0.10,
        "source": "anthropic.com/pricing (orden de magnitud)",
    },
}

DEFAULT_PROVIDER = "claude_sonnet"
DEFAULT_COMPLETION_TOKENS = 180


def cost_usd(
    tokens_in: int,
    tokens_out: int,
    *,
    provider: str = DEFAULT_PROVIDER,
    cache_creation_input_tokens: int = 0,
    cache_read_input_tokens: int = 0,
) -> dict[str, Any]:
    spec = PROVIDERS.get(provider) or PROVIDERS[DEFAULT_PROVIDER]
    tin = max(0, int(tokens_in or 0))
    tout = max(0, int(tokens_out or 0))
    cache_w = max(0, int(cache_creation_input_tokens or 0))
    cache_r = max(0, int(cache_read_input_tokens or 0))
    prompt = tin * float(spec["usd_per_m_input"]) / 1_000_000
    completion = tout * float(spec["usd_per_m_output"]) / 1_000_000
    write_rate = float(spec.get("usd_per_m_cache_write") or spec["usd_per_m_input"])
    read_rate = float(spec.get("usd_per_m_cache_read") or (0.1 * float(spec["usd_per_m_input"])))
    cache_write = cache_w * write_rate / 1_000_000
    cache_read = cache_r * read_rate / 1_000_000
    return {
        "provider": provider,
        "label": spec["label"],
        "source": spec["source"],
        "tokens_in": tin,
        "tokens_out": tout,
        "cache_creation_input_tokens": cache_w,
        "cache_read_input_tokens": cache_r,
        "usd_prompt": round(prompt, 8),
        "usd_completion": round(completion, 8),
        "usd_cache_write": round(cache_write, 8),
        "usd_cache_read": round(cache_read, 8),
        "usd_total": round(prompt + completion + cache_write + cache_read, 8),
    }


def estimate_turn_cost(
    tokens_prompt: int,
    *,
    tokens_completion: int = DEFAULT_COMPLETION_TOKENS,
    provider: str = DEFAULT_PROVIDER,
) -> dict[str, Any]:
    return cost_usd(tokens_prompt, tokens_completion, provider=provider)
