"""Contrato de métricas S5 persistidas en lab_traces y lab_compare_arms."""

from __future__ import annotations

from typing import Any, Optional

INT_KEYS: tuple[str, ...] = (
    "retrieve_ms",
    "reduce_ms",
    "reduce_done_from_t0_ms",
    "llm_send_from_t0_ms",
    "llm_ms",
    "answer_from_t0_ms",
    "tokens_received",
    "tokens_reduced_to",
    "tokens_cut",
    "queue_wait_ms",
    "heavy_wait_ms",
    "reduce_ms_orig",
)

FLOAT_KEYS: tuple[str, ...] = (
    "processing_speed_tok_s",
    "cost_claude_usd",
    "cost_groq_usd",
    "compression_ratio",
)

BOOL_KEYS: tuple[str, ...] = (
    "s4_from_cache",
    "s5_from_cache",
    "llm_fallback",
)

ALL_KEYS: tuple[str, ...] = INT_KEYS + FLOAT_KEYS + BOOL_KEYS


def _opt_int(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _opt_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def processing_speed(tokens_received: int, reduce_ms: int) -> Optional[float]:
    if int(reduce_ms or 0) > 0 and int(tokens_received or 0) > 0:
        return round(int(tokens_received) / (int(reduce_ms) / 1000.0), 2)
    return None


def _nested_usd(source: dict[str, Any], key: str) -> Optional[float]:
    nested = source.get(key)
    if isinstance(nested, dict) and nested.get("usd_total") is not None:
        return _opt_float(nested.get("usd_total"))
    return None


def pick_metrics(source: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Copia solo las claves S5 conocidas. Acepta `cost_claude.usd_total` anidado."""
    source = source or {}
    out: dict[str, Any] = {}
    for key in INT_KEYS:
        if key in source:
            out[key] = _opt_int(source.get(key))
    for key in FLOAT_KEYS:
        if key in source:
            value = source.get(key)
            if isinstance(value, dict) and "usd_total" in value:
                value = value.get("usd_total")
            out[key] = _opt_float(value)
    for key in BOOL_KEYS:
        if key in source:
            out[key] = bool(source.get(key))
    if out.get("cost_claude_usd") is None:
        usd = _nested_usd(source, "cost_claude")
        if usd is not None:
            out["cost_claude_usd"] = usd
    if out.get("cost_groq_usd") is None:
        usd = _nested_usd(source, "cost_groq")
        if usd is not None:
            out["cost_groq_usd"] = usd
    return out


def from_reduced(
    reduced: Any,
    *,
    retrieve_ms: int = 0,
    llm_ms: int = 0,
    wall_ms: int = 0,
) -> dict[str, Any]:
    """Métricas S5 a partir de un ReducedContext + timings de S4/S6."""
    tokens_received = int(getattr(reduced, "tokens_in", 0) or 0)
    tokens_reduced = int(getattr(reduced, "tokens_out", 0) or 0)
    reduce_ms = int(getattr(reduced, "latency_ms", 0) or 0)
    params = getattr(reduced, "params", None) or {}
    s5_from_cache = bool(params.get("s5_from_cache"))
    reduce_ms_orig = int(params.get("s5_reduce_ms_orig") or reduce_ms)
    ratio = getattr(reduced, "ratio", None)
    retrieve_ms = int(retrieve_ms or 0)
    llm_ms = int(llm_ms or 0)
    wall_ms = int(wall_ms or 0)
    reduce_done = retrieve_ms + reduce_ms
    if ratio is None:
        ratio = (tokens_reduced / tokens_received) if tokens_received else 1.0
    return {
        "retrieve_ms": retrieve_ms,
        "reduce_ms": reduce_ms,
        "reduce_done_from_t0_ms": reduce_done,
        "llm_send_from_t0_ms": reduce_done,
        "llm_ms": llm_ms,
        "answer_from_t0_ms": wall_ms or (reduce_done + llm_ms),
        "tokens_received": tokens_received,
        "tokens_reduced_to": tokens_reduced,
        "tokens_cut": max(0, tokens_received - tokens_reduced),
        "processing_speed_tok_s": processing_speed(tokens_received, reduce_ms),
        "compression_ratio": float(ratio) if ratio is not None else None,
        "s5_from_cache": s5_from_cache,
        "reduce_ms_orig": reduce_ms_orig,
    }


def merge_run(run: dict[str, Any]) -> dict[str, Any]:
    """Normaliza un brazo compare: identidad + métricas S5."""
    payload = dict(run)
    payload.update(pick_metrics(run))
    return payload


def apply_to_mapping(row: dict[str, Any], source: Optional[dict[str, Any]]) -> dict[str, Any]:
    row.update(pick_metrics(source if source is not None else row))
    return row


def apply_to_orm(row: Any, source: Optional[dict[str, Any]]) -> None:
    for key, value in pick_metrics(source).items():
        if hasattr(row, key):
            setattr(row, key, value)


def dump_from_orm(row: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ALL_KEYS:
        if hasattr(row, key):
            out[key] = getattr(row, key)
    extra = getattr(row, "metrics_json", None)
    if isinstance(extra, dict):
        for key, value in extra.items():
            out.setdefault(key, value)
    return out
