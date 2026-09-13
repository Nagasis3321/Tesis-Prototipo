"""Agregados técnica × métrica RAGAS para stats, gráficos y UI."""

from __future__ import annotations

from typing import Any, Optional

from prototipo.evaluation.non_human.contract import METRIC_KEYS, is_ready, pick_metric
from prototipo.evaluation.non_human.persist import NonHumanRunStore


def _mean(xs: list[float]) -> Optional[float]:
    return round(sum(xs) / len(xs), 4) if xs else None


def _ragas_from_row(row: dict[str, Any]) -> Optional[dict[str, Any]]:
    if isinstance(row.get("ragas"), dict):
        return row["ragas"]
    metrics = row.get("metrics_json")
    if isinstance(metrics, dict) and isinstance(metrics.get("ragas"), dict):
        return metrics["ragas"]
    automated = row.get("automated_scores")
    if isinstance(automated, dict) and isinstance(automated.get("ragas"), dict):
        return automated["ragas"]
    return None


def aggregate_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Una fila por technique_id con medias de métricas ready."""
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in records:
        technique_id = str(row.get("technique_id") or row.get("method_id") or "identity")
        buckets.setdefault(technique_id, []).append(row)

    out: list[dict[str, Any]] = []
    for technique_id, rows in sorted(buckets.items()):
        ready_rows = [r for r in rows if is_ready(_ragas_from_row(r))]
        pending_n = sum(
            1
            for r in rows
            if (_ragas_from_row(r) or {}).get("status") == "pending"
        )
        skipped_n = sum(
            1
            for r in rows
            if (_ragas_from_row(r) or {}).get("status") == "skipped"
        )
        error_n = sum(
            1 for r in rows if (_ragas_from_row(r) or {}).get("status") == "error"
        )
        means: dict[str, Optional[float]] = {}
        for key in METRIC_KEYS:
            values = [v for v in (pick_metric(_ragas_from_row(r), key) for r in ready_rows) if v is not None]
            means[f"mean_{key}"] = _mean(values)
        out.append(
            {
                "technique_id": technique_id,
                "n_records": len(rows),
                "n_ready": len(ready_rows),
                "n_pending": pending_n,
                "n_skipped": skipped_n,
                "n_error": error_n,
                **means,
            }
        )
    return out


def aggregate_from_store(store: Optional[NonHumanRunStore] = None) -> dict[str, Any]:
    store = store or NonHumanRunStore()
    records = list(store.iter_records())
    return {
        "schema": "tesis.non_human.aggregate.v1",
        "n_records": len(records),
        "techniques": aggregate_records(records),
    }


def aggregate_from_lab_state(state: dict[str, Any]) -> dict[str, Any]:
    """Lee ragas embebido en traces / compare arms del lab."""
    records: list[dict[str, Any]] = []
    for row in state.get("traces") or []:
        ragas = _ragas_from_row(row)
        if ragas:
            records.append(
                {
                    "technique_id": row.get("method_id") or "identity",
                    "ragas": ragas,
                }
            )
    ledger = state.get("data_ledger") or {}
    for run in ledger.get("compare_runs") or []:
        for arm in run.get("arms") or []:
            ragas = _ragas_from_row(arm)
            if ragas:
                records.append(
                    {
                        "technique_id": arm.get("technique_id") or "identity",
                        "ragas": ragas,
                    }
                )
    return {
        "schema": "tesis.non_human.aggregate.v1",
        "source": "lab_state",
        "n_records": len(records),
        "techniques": aggregate_records(records),
    }


def technique_table_for_ui(
    store: Optional[NonHumanRunStore] = None,
    *,
    lab_state: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Tabla técnica × métrica lista para gráficos / panel admin."""
    from_store = aggregate_from_store(store)
    from_lab = aggregate_from_lab_state(lab_state or {})
    # Preferir store (canónico); completar técnicas que solo vivan en lab.
    by_id = {row["technique_id"]: row for row in from_store["techniques"]}
    for row in from_lab["techniques"]:
        by_id.setdefault(row["technique_id"], row)
    techniques = [by_id[k] for k in sorted(by_id)]
    return {
        "schema": "tesis.non_human.ui_table.v1",
        "n_records_store": from_store["n_records"],
        "n_records_lab": from_lab["n_records"],
        "techniques": techniques,
        "columns": ["technique_id", "n_ready", * [f"mean_{k}" for k in METRIC_KEYS]],
    }
