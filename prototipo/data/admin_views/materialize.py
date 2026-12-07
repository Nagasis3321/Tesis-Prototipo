"""Construye payloads livianos por vista admin (sin contextos masivos ni 20k scores)."""

from __future__ import annotations

from typing import Any, Callable

from prototipo.data.ledger import revision_of

ADMIN_VIEW_IDS = (
    "panel",
    "usuarios",
    "banco",
    "trazas",
    "contextos",
    "analisis",
    "hipotesis",
    "exportacion",
)


def _ragas_status(row: dict[str, Any]) -> str | None:
    ragas = row.get("ragas")
    if isinstance(ragas, dict) and ragas.get("status"):
        return str(ragas.get("status"))
    metrics = row.get("metrics_json")
    if isinstance(metrics, dict):
        nested = metrics.get("ragas")
        if isinstance(nested, dict) and nested.get("status"):
            return str(nested.get("status"))
    return None


def _stats():
    # Import diferido: evita ciclo lab.service ↔ admin_views ↔ lab.stats ↔ lab.__init__.
    from prototipo.lab import stats as lab_stats

    return lab_stats


def _slim_methods(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Agregados por técnica (ya livianos: ~6 filas). Sin textos de contexto."""
    return list(_stats().method_stats(state))


def _build_panel(state: dict[str, Any]) -> dict[str, Any]:
    s = _stats()
    return {
        "view": "panel",
        "revision": revision_of(state),
        "totals": s.totals(state),
        "methods": _slim_methods(state),
        "users": s.user_stats(state),
        "alerts": s.alerts(state),
    }


def _build_usuarios(state: dict[str, Any]) -> dict[str, Any]:
    people = []
    for p in state.get("participants") or []:
        if not isinstance(p, dict):
            continue
        assigned = p.get("assigned") or {}
        profile = p.get("profile") or {}
        people.append(
            {
                "id": p.get("id"),
                "code": p.get("code"),
                "status": p.get("status"),
                "first_name": p.get("first_name") or "",
                "last_name": p.get("last_name") or "",
                "email": p.get("email") or "",
                "dni": p.get("dni") or "",
                "consent_at": p.get("consent_at"),
                "exclude_reason": p.get("exclude_reason"),
                "role": profile.get("role") if isinstance(profile, dict) else None,
                "gold_done": int(assigned.get("current_query_index") or 0)
                if isinstance(assigned, dict)
                else 0,
                "gold_total": len(assigned.get("gold_query_ids") or [])
                if isinstance(assigned, dict)
                else 0,
            }
        )
    return {
        "view": "usuarios",
        "revision": revision_of(state),
        "participants": people,
        "user_stats": _stats().user_stats(state),
        "n": len(people),
    }


def _build_banco(state: dict[str, Any]) -> dict[str, Any]:
    gold = []
    for item in state.get("gold") or []:
        if not isinstance(item, dict):
            continue
        gold.append(
            {
                "id": item.get("id"),
                "category": item.get("category"),
                "difficulty": item.get("difficulty"),
                "prompt": item.get("prompt"),
                "expected_hint": item.get("expected_hint") or "",
                # gold_answer se omite del índice liviano; detalle vía mutación/export.
                "has_gold_answer": bool(str(item.get("gold_answer") or "").strip()),
            }
        )
    protocol = state.get("protocol") or {}
    return {
        "view": "banco",
        "revision": revision_of(state),
        "gold": gold,
        "n": len(gold),
        "protocol": {
            "version": protocol.get("version"),
            "n_target": protocol.get("n_target"),
            "gold_per_session": protocol.get("gold_per_session"),
            "seed": protocol.get("seed"),
            "frozen": protocol.get("frozen"),
        },
    }


def _build_trazas(state: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for t in _stats().valid_traces(state):
        if not isinstance(t, dict):
            continue
        rows.append(
            {
                "id": t.get("id"),
                "at": t.get("at"),
                "participant_id": t.get("participant_id"),
                "method_id": t.get("method_id"),
                "query_hash": t.get("query_hash"),
                "tokens_in": t.get("tokens_in"),
                "tokens_out": t.get("tokens_out"),
                "tokens_cut": t.get("tokens_cut"),
                "reduce_ms": t.get("reduce_ms"),
                "compare_choice": t.get("compare_choice"),
                "compare_winner_id": t.get("compare_winner_id"),
                "has_likert": bool(t.get("likert")),
                "ragas_status": _ragas_status(t),
            }
        )
    # Índice acotado: últimas 2000 por tiempo.
    rows = sorted(rows, key=lambda r: str(r.get("at") or ""), reverse=True)[:2000]
    return {
        "view": "trazas",
        "revision": revision_of(state),
        "traces": rows,
        "n": len(rows),
    }


def _build_contextos(state: dict[str, Any]) -> dict[str, Any]:
    seen: dict[str, dict[str, Any]] = {}
    for t in _stats().valid_traces(state):
        if not isinstance(t, dict):
            continue
        qh = str(t.get("query_hash") or "").strip()
        if not qh:
            continue
        mid = str(t.get("method_id") or "")
        key = f"{qh}:{mid}"
        if key in seen:
            continue
        question = str(t.get("question") or t.get("query") or "")[:240]
        seen[key] = {
            "query_hash": qh,
            "method_id": mid,
            "question": question,
            "organism": t.get("organism") or t.get("org") or "",
            "participant_id": t.get("participant_id"),
            "at": t.get("at"),
            "has_compressed_context": bool(t.get("compressed_context") or t.get("context_reduced")),
            "has_retrieved_context": bool(t.get("retrieved_context") or t.get("retrieved")),
        }
    rows = list(seen.values())[:2000]
    return {
        "view": "contextos",
        "revision": revision_of(state),
        "instances": rows,
        "n": len(rows),
    }


def _build_analisis(state: dict[str, Any], *, lab_service: Any | None = None) -> dict[str, Any]:
    from prototipo.evaluation.decision import build_decision_dashboard

    s = _stats()
    decision = build_decision_dashboard(method_stats=s.method_stats(state))
    non_human_table = None
    if lab_service is not None:
        try:
            non_human_table = lab_service.non_human_metrics().get("table")
        except Exception:
            non_human_table = None
    return {
        "view": "analisis",
        "revision": revision_of(state),
        "totals": s.totals(state),
        "techniques": _slim_methods(state),
        "decision": decision,
        "non_human": non_human_table,
    }


def _build_hipotesis(state: dict[str, Any], *, lab_service: Any | None = None) -> dict[str, Any]:
    """Slice BI agregado: conteos y técnicas, sin dump de scores."""
    aggregate = {}
    if lab_service is not None:
        try:
            aggregate = lab_service.store.ragas_aggregate() or {}
        except Exception:
            aggregate = {}
    s = _stats()
    return {
        "view": "hipotesis",
        "revision": revision_of(state),
        "totals": s.totals(state),
        "methods": _slim_methods(state),
        "ragas": {
            "n_records": aggregate.get("n_records") or 0,
            "techniques": aggregate.get("techniques") or [],
        },
        "note": "Detalle BI (side-by-side/inspect) bajo demanda; este slice es agregado.",
    }


def _build_exportacion(state: dict[str, Any], *, lab_service: Any | None = None) -> dict[str, Any]:
    tables: list[str] = []
    if lab_service is not None:
        try:
            tables = list(lab_service.export_table_names() or [])
        except Exception:
            tables = []
    snapshots = []
    for row in (state.get("snapshots") or [])[-50:]:
        if isinstance(row, dict):
            snapshots.append(
                {
                    "id": row.get("id"),
                    "at": row.get("at"),
                    "label": row.get("label") or row.get("name"),
                    "n_traces": row.get("n_traces"),
                }
            )
    return {
        "view": "exportacion",
        "revision": revision_of(state),
        "tables": tables,
        "snapshots": snapshots,
        "n_tables": len(tables),
        "n_snapshots": len(snapshots),
    }


_BUILDERS: dict[str, Callable[..., dict[str, Any]]] = {
    "panel": _build_panel,
    "usuarios": _build_usuarios,
    "banco": _build_banco,
    "trazas": _build_trazas,
    "contextos": _build_contextos,
    "analisis": _build_analisis,
    "hipotesis": _build_hipotesis,
    "exportacion": _build_exportacion,
}


def build_view_payload(
    view_id: str,
    state: dict[str, Any],
    *,
    lab_service: Any | None = None,
) -> dict[str, Any]:
    key = str(view_id or "").strip().lower()
    if key not in _BUILDERS:
        raise KeyError(f"vista admin desconocida: {view_id}")
    builder = _BUILDERS[key]
    if key in {"analisis", "hipotesis", "exportacion"}:
        return builder(state, lab_service=lab_service)
    return builder(state)
