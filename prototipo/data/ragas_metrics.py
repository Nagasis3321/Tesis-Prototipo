"""Contrato de métricas RAGAS dentro de `metrics_json` (lab_traces / lab_compare_arms)."""

from __future__ import annotations

from typing import Any, Optional

from prototipo.data.ops_metrics import OPS_FLAT_KEYS, OPS_NESTED_KEYS, pick_ops_flat
from prototipo.data.s5_metrics import pick_metrics
from prototipo.evaluation.non_human.contract import METRIC_KEYS, pending_ragas

_PASSTHROUGH_KEYS: tuple[str, ...] = (
    "s4_from_cache",
    "s5_from_cache",
    "queue_wait_ms",
    "heavy_wait_ms",
    "reduce_ms_orig",
    "llm_fallback",
) + OPS_FLAT_KEYS + OPS_NESTED_KEYS


def pick_ragas(source: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    source = source or {}
    if isinstance(source.get("ragas"), dict):
        return dict(source["ragas"])
    automated = source.get("automated_scores")
    if isinstance(automated, dict) and isinstance(automated.get("ragas"), dict):
        return dict(automated["ragas"])
    metrics = source.get("metrics_json")
    if isinstance(metrics, dict) and isinstance(metrics.get("ragas"), dict):
        return dict(metrics["ragas"])
    return None


def build_metrics_json(source: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """S5 planas + rama `ragas` + ops/S4. Compatible con dump_from_orm."""
    source = source or {}
    out = pick_metrics(source)
    ragas = pick_ragas(source)
    if ragas is not None:
        out["ragas"] = ragas
    # Conservar contexto comprimido para re-score post-hoc si viene en el brazo.
    ctx = source.get("compressed_context")
    if isinstance(ctx, str) and ctx.strip():
        out["compressed_context"] = ctx
    label = source.get("compare_label")
    if isinstance(label, str) and label.strip():
        out["compare_label"] = label.strip()
    conv = source.get("conversation_id")
    if conv not in (None, ""):
        out["conversation_id"] = str(conv)
    # Ops planas (host/TTFT/retries/Redis/cliente/cupo).
    out.update(pick_ops_flat(source))
    # Bloques anidados de calidad S4 / ops / Likert↔RAGAS.
    for key in OPS_NESTED_KEYS:
        value = source.get(key)
        if value is None and isinstance(source.get("metrics_json"), dict):
            value = source["metrics_json"].get(key)
        if isinstance(value, dict) and value:
            out[key] = dict(value)
        elif isinstance(value, list) and value:
            out[key] = list(value)
    # Flags de validez (también en pick_metrics; refuerzo si vienen anidados).
    nested = source.get("metrics_json")
    if isinstance(nested, dict):
        for key in _PASSTHROUGH_KEYS:
            if key in nested and key not in out:
                out[key] = nested[key]
    else:
        for key in (
            "s4_from_cache",
            "s5_from_cache",
            "queue_wait_ms",
            "heavy_wait_ms",
            "reduce_ms_orig",
            "llm_fallback",
        ):
            if key in source and key not in out:
                out[key] = source[key]
    return out or None


def ragas_columns(ragas: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Aplana scores listos para CSV / agregados rápidos."""
    ragas = ragas or pending_ragas()
    out: dict[str, Any] = {
        "ragas_status": ragas.get("status"),
        "ragas_source": ragas.get("source"),
        "ragas_judge_model": ragas.get("judge_model"),
    }
    for key in METRIC_KEYS:
        out[f"ragas_{key}"] = ragas.get(key)
    return out
