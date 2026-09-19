"""Contrato de métricas RAGAS dentro de `metrics_json` (lab_traces / lab_compare_arms)."""

from __future__ import annotations

from typing import Any, Optional

from prototipo.data.s5_metrics import pick_metrics
from prototipo.evaluation.non_human.contract import METRIC_KEYS, pending_ragas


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
    """S5 planas + rama `ragas` anidada. Compatible con dump_from_orm."""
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
