"""Contrato de scores RAGAS (análisis no humano / Fase 3).

Alineado a `AutomatedScores.ragas` y a `Bibliografia/.../datos-por-corrida.md`.
No inventa números: `pending` / `skipped` / `error` son estados legales.
"""

from __future__ import annotations

from typing import Any, Optional

SCHEMA_VERSION = "tesis.non_human.ragas.v1"
SOURCE_RAGAS = "es2024ragas"

STATUS_PENDING = "pending"
STATUS_READY = "ready"
STATUS_SKIPPED = "skipped"
STATUS_ERROR = "error"

METRIC_KEYS: tuple[str, ...] = (
    "faithfulness",
    "answer_relevancy",
    "context_precision",
)


def pending_ragas(*, reason: Optional[str] = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": STATUS_PENDING,
        "source": SOURCE_RAGAS,
        "schema": SCHEMA_VERSION,
        "faithfulness": None,
        "answer_relevancy": None,
        "context_precision": None,
        "judge_model": None,
    }
    if reason:
        payload["reason"] = reason
    return payload


def skipped_ragas(reason: str, *, judge_model: Optional[str] = None) -> dict[str, Any]:
    return {
        "status": STATUS_SKIPPED,
        "source": SOURCE_RAGAS,
        "schema": SCHEMA_VERSION,
        "faithfulness": None,
        "answer_relevancy": None,
        "context_precision": None,
        "judge_model": judge_model,
        "reason": reason,
    }


def error_ragas(reason: str, *, judge_model: Optional[str] = None) -> dict[str, Any]:
    return {
        "status": STATUS_ERROR,
        "source": SOURCE_RAGAS,
        "schema": SCHEMA_VERSION,
        "faithfulness": None,
        "answer_relevancy": None,
        "context_precision": None,
        "judge_model": judge_model,
        "reason": reason,
    }


def ready_ragas(
    *,
    faithfulness: Optional[float],
    answer_relevancy: Optional[float],
    context_precision: Optional[float],
    judge_model: Optional[str] = None,
    extras: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": STATUS_READY,
        "source": SOURCE_RAGAS,
        "schema": SCHEMA_VERSION,
        "faithfulness": _clip01(faithfulness),
        "answer_relevancy": _clip01(answer_relevancy),
        "context_precision": _clip01(context_precision),
        "judge_model": judge_model,
    }
    if extras:
        payload["extras"] = dict(extras)
    return payload


def _clip01(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return round(max(0.0, min(1.0, number)), 4)


def is_ready(ragas: Optional[dict[str, Any]]) -> bool:
    return isinstance(ragas, dict) and ragas.get("status") == STATUS_READY


def pick_metric(ragas: Optional[dict[str, Any]], key: str) -> Optional[float]:
    if not is_ready(ragas) or key not in METRIC_KEYS:
        return None
    value = ragas.get(key)
    if isinstance(value, (int, float)) and value == value:
        return float(value)
    return None
