"""Agregados del corte: Likert, win-rate, IC, latencia, fallback S4."""

from __future__ import annotations

import math
import statistics
from typing import Any, Optional


from prototipo.evaluation.cost_model import DEFAULT_COMPLETION_TOKENS, cost_usd
from prototipo.evaluation.non_human.contract import METRIC_KEYS, pick_metric

INACTIVE_STATUSES = frozenset({"excluded", "deleted"})


def valid_traces(state: dict[str, Any]) -> list[dict[str, Any]]:
    excluded = {
        p["id"]
        for p in state.get("participants", [])
        if p.get("status") in INACTIVE_STATUSES
    }
    return [row for row in state.get("traces", []) if row.get("participant_id") not in excluded]


def _estimate_full_cost_usd(row: dict[str, Any]) -> Optional[float]:
    received = row.get("tokens_received")
    if not isinstance(received, (int, float)):
        received = row.get("tokens_in")
    if not isinstance(received, (int, float)):
        return None
    tokens_out = row.get("tokens_out")
    tout = int(tokens_out) if isinstance(tokens_out, (int, float)) else DEFAULT_COMPLETION_TOKENS
    return float(cost_usd(int(received), tout)["usd_total"])


def _nums(rows: list[dict[str, Any]], key: str) -> list[float]:
    out: list[float] = []
    for row in rows:
        value = row.get(key)
        if isinstance(value, (int, float)):
            out.append(float(value))
    return out


def _mean(xs: list[float]) -> Optional[float]:
    return round(sum(xs) / len(xs), 4) if xs else None


def _median(xs: list[float]) -> Optional[float]:
    return round(float(statistics.median(xs)), 4) if xs else None


def _ci(xs: list[float]) -> tuple[Optional[float], Optional[float]]:
    if len(xs) < 2:
        return None, None
    mean = sum(xs) / len(xs)
    sd = statistics.stdev(xs)
    se = sd / math.sqrt(len(xs))
    return round(mean - 1.96 * se, 4), round(mean + 1.96 * se, 4)


def _ragas_payload(row: dict[str, Any]) -> Optional[dict[str, Any]]:
    if isinstance(row.get("ragas"), dict):
        return row["ragas"]
    metrics = row.get("metrics_json")
    if isinstance(metrics, dict) and isinstance(metrics.get("ragas"), dict):
        return metrics["ragas"]
    return None


def _ragas_means(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ready = [r for r in rows if (_ragas_payload(r) or {}).get("status") == "ready"]
    out: dict[str, Any] = {
        "ragas_n_ready": len(ready),
        "ragas_n_pending": sum(
            1 for r in rows if (_ragas_payload(r) or {}).get("status") == "pending"
        ),
        "ragas_n_skipped": sum(
            1 for r in rows if (_ragas_payload(r) or {}).get("status") == "skipped"
        ),
    }
    for key in METRIC_KEYS:
        values = [
            v
            for v in (pick_metric(_ragas_payload(r), key) for r in ready)
            if v is not None
        ]
        out[f"ragas_mean_{key}"] = _mean(values)
    return out


def method_stats(state: dict[str, Any]) -> list[dict[str, Any]]:
    traces = valid_traces(state)
    by_method: dict[str, list[dict[str, Any]]] = {}
    for row in traces:
        by_method.setdefault(row.get("method_id") or "identity", []).append(row)
    compare_wins = [
        row
        for row in traces
        if row.get("compare_winner_id")
    ]
    stats: list[dict[str, Any]] = []
    for method_id, rows in sorted(by_method.items()):
        likert_rows = [r for r in rows if r.get("likert")]
        overall = [
            float(r["likert"]["overall"])
            for r in likert_rows
            if isinstance(r.get("likert"), dict) and r["likert"].get("overall") is not None
        ]
        utilidad = [
            float(r["likert"]["utilidad"])
            for r in likert_rows
            if isinstance(r.get("likert"), dict) and r["likert"].get("utilidad") is not None
        ]
        completitud = [
            float(r["likert"]["completitud"])
            for r in likert_rows
            if isinstance(r.get("likert"), dict) and r["likert"].get("completitud") is not None
        ]
        compare = [r for r in rows if r.get("compare_choice") or r.get("eval_kind") == "compare"]
        selections = sum(1 for w in compare_wins if w.get("compare_winner_id") == method_id)
        tokens_in = _nums(rows, "tokens_in")
        tokens_out = _nums(rows, "tokens_out")
        tokens_received = _nums(rows, "tokens_received")
        tokens_reduced = _nums(rows, "tokens_reduced_to")
        tokens_cut = _nums(rows, "tokens_cut")
        reduce_ms = _nums(rows, "reduce_ms")
        retrieve_ms = _nums(rows, "retrieve_ms")
        llm_ms = _nums(rows, "llm_ms")
        answer_t0 = _nums(rows, "answer_from_t0_ms")
        speed = _nums(rows, "processing_speed_tok_s")
        cost_claude = _nums(rows, "cost_claude_usd")
        cost_groq = _nums(rows, "cost_groq_usd")
        fallback_n = sum(1 for r in rows if r.get("s4_fallback"))
        low, high = _ci(overall)
        ragas_block = _ragas_means(rows)
        full_costs = [v for v in (_estimate_full_cost_usd(r) for r in rows) if v is not None]
        # Solo cuando esta técnica fue la elegida del compare (no todos los brazos A/B/C).
        selected_rows = [
            r for r in rows if str(r.get("compare_winner_id") or "") == str(method_id)
        ]
        sel_cut = _nums(selected_rows, "tokens_cut")
        sel_received = _nums(selected_rows, "tokens_received")
        sel_reduced = _nums(selected_rows, "tokens_reduced_to")
        sel_cost = _nums(selected_rows, "cost_claude_usd")
        sel_full = [
            v for v in (_estimate_full_cost_usd(r) for r in selected_rows) if v is not None
        ]
        sel_latency = _nums(selected_rows, "latency_ms")
        stats.append(
            {
                "method_id": method_id,
                "n_responses": len(rows),
                "n_likert": len(likert_rows),
                "n_compare": len(compare),
                "n_selections": selections,
                "likert_mean": _mean(overall),
                "likert_median": _median(overall),
                "likert_ci_low": low,
                "likert_ci_high": high,
                "likert_utilidad_mean": _mean(utilidad),
                "likert_completitud_mean": _mean(completitud),
                "win_rate": round(selections / len(compare_wins), 4) if compare_wins else None,
                "latency_mean": round(sum(_nums(rows, "latency_ms")) / len(rows)) if rows else 0,
                "retrieve_ms_mean": _mean(retrieve_ms),
                "reduce_ms_mean": _mean(reduce_ms),
                "llm_ms_mean": _mean(llm_ms),
                "answer_from_t0_ms_mean": _mean(answer_t0),
                "processing_speed_tok_s_mean": _mean(speed),
                "tokens_in_total": int(sum(tokens_in)),
                "tokens_out_total": int(sum(tokens_out)),
                "tokens_in_mean": round(sum(tokens_in) / len(tokens_in)) if tokens_in else None,
                "tokens_out_mean": round(sum(tokens_out) / len(tokens_out)) if tokens_out else None,
                "tokens_received_mean": _mean(tokens_received),
                "tokens_reduced_to_mean": _mean(tokens_reduced),
                "tokens_cut_mean": _mean(tokens_cut),
                "tokens_cut_total": int(sum(tokens_cut)) if tokens_cut else 0,
                "cost_claude_usd_mean": _mean(cost_claude),
                "cost_claude_usd_total": round(sum(cost_claude), 6) if cost_claude else None,
                "cost_full_usd_mean": _mean(full_costs),
                "cost_full_usd_total": round(sum(full_costs), 6) if full_costs else None,
                "cost_groq_usd_mean": _mean(cost_groq),
                "fallback_rate": round(fallback_n / len(rows), 4) if rows else None,
                "tokens_received_selected_total": int(sum(sel_received)) if sel_received else 0,
                "tokens_reduced_to_selected_total": int(sum(sel_reduced)) if sel_reduced else 0,
                "tokens_cut_selected_total": int(sum(sel_cut)) if sel_cut else 0,
                "cost_claude_usd_selected_total": round(sum(sel_cost), 6) if sel_cost else None,
                "cost_full_usd_selected_total": round(sum(sel_full), 6) if sel_full else None,
                "latency_selected_mean": (
                    round(sum(sel_latency) / len(sel_latency)) if sel_latency else None
                ),
                **ragas_block,
            }
        )
    identity = next((row for row in stats if row.get("method_id") == "identity"), None)
    identity_mean = (identity or {}).get("cost_claude_usd_mean")
    if identity_mean is not None:
        for row in stats:
            if row.get("method_id") == "identity":
                row["cost_full_usd_mean"] = identity_mean
                row["cost_full_usd_total"] = row.get("cost_claude_usd_total")
            elif row.get("cost_full_usd_mean") is None:
                row["cost_full_usd_mean"] = identity_mean
    return stats


def user_stats(state: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for participant in state.get("participants", []):
        rows = [t for t in state.get("traces", []) if t.get("participant_id") == participant["id"]]
        tokens_in = _nums(rows, "tokens_in")
        tokens_out = _nums(rows, "tokens_out")
        last = rows[-1] if rows else None
        profile = participant.get("profile") or {}
        out.append(
            {
                "id": participant["id"],
                "code": participant["code"],
                "status": participant.get("status"),
                "first_name": participant.get("first_name") or "",
                "last_name": participant.get("last_name") or "",
                "email": participant.get("email") or "",
                "dni": participant.get("dni") or "",
                "role": profile.get("role") or "—",
                "n_responses": len(rows),
                "n_selections": sum(1 for r in rows if r.get("compare_choice")),
                "tokens_in_total": int(sum(tokens_in)),
                "tokens_out_total": int(sum(tokens_out)),
                "reduce_ms_mean": _mean(_nums(rows, "reduce_ms")),
                "tokens_cut_mean": _mean(_nums(rows, "tokens_cut")),
                "tokens_received_mean": _mean(_nums(rows, "tokens_received")),
                "cost_claude_usd_total": round(sum(_nums(rows, "cost_claude_usd")), 6)
                if _nums(rows, "cost_claude_usd")
                else None,
                "last_at": (last or {}).get("at") or participant.get("consent_at"),
                "exclude_reason": participant.get("exclude_reason"),
            }
        )
    return out


def totals(state: dict[str, Any]) -> dict[str, Any]:
    traces = valid_traces(state)
    people = state.get("participants", [])
    protocol = state.get("protocol") or {}
    n_complete = sum(1 for p in people if p.get("status") == "complete")
    n_target = int(protocol.get("n_target") or 0)
    n_likert = sum(1 for t in traces if t.get("likert"))
    n_compare = sum(1 for t in traces if t.get("compare_choice"))
    # Totales del corte sobre respuestas elegidas (una por compare ganado).
    selected = [t for t in traces if t.get("compare_winner_id")]
    sel_cut = _nums(selected, "tokens_cut")
    sel_received = _nums(selected, "tokens_received")
    sel_reduced = _nums(selected, "tokens_reduced_to")
    sel_cost = _nums(selected, "cost_claude_usd")
    sel_full = [v for v in (_estimate_full_cost_usd(r) for r in selected) if v is not None]
    return {
        "n_users": len(people),
        "n_registered": sum(1 for p in people if p.get("consent_at")),
        "n_complete": n_complete,
        "n_invited": sum(1 for p in people if p.get("status") == "invited"),
        "n_in_progress": sum(1 for p in people if p.get("status") == "in_progress"),
        "n_incomplete": sum(1 for p in people if p.get("status") == "incomplete"),
        "n_excluded": sum(1 for p in people if p.get("status") == "excluded"),
        "n_deleted": sum(1 for p in people if p.get("status") == "deleted"),
        "n_responses": len(traces),
        "n_selections": sum(1 for t in traces if t.get("compare_choice")),
        "n_likert": n_likert,
        "n_compare": n_compare,
        "tokens_in_total": int(sum(_nums(traces, "tokens_in"))),
        "tokens_out_total": int(sum(_nums(traces, "tokens_out"))),
        "n_target": n_target,
        "coverage_pct": round(100 * n_complete / n_target, 1) if n_target else None,
        "tokens_received_selected_total": int(sum(sel_received)) if sel_received else 0,
        "tokens_reduced_to_selected_total": int(sum(sel_reduced)) if sel_reduced else 0,
        "tokens_cut_selected_total": int(sum(sel_cut)) if sel_cut else 0,
        "cost_claude_usd_selected_total": round(sum(sel_cost), 6) if sel_cost else None,
        "cost_full_usd_selected_total": round(sum(sel_full), 6) if sel_full else None,
    }


def alerts(state: dict[str, Any]) -> list[str]:
    out: list[str] = []
    t = totals(state)
    protocol = state.get("protocol") or {}
    if t["n_complete"] < int(protocol.get("n_target") or 0):
        out.append(
            f"Muestra incompleta: {t['n_complete']} / {protocol.get('n_target')} sesiones cerradas."
        )
    assigned = [
        p
        for p in state.get("participants", [])
        if p.get("status") not in INACTIVE_STATUSES and p.get("assigned")
    ]
    n_gold_people = sum(
        1
        for p in assigned
        if int((p.get("assigned") or {}).get("current_query_index") or 0)
        >= len((p.get("assigned") or {}).get("gold_query_ids") or [])
        and (p.get("assigned") or {}).get("gold_query_ids")
    )
    if n_gold_people < t["n_complete"] and t["n_complete"]:
        out.append("Hay sesiones cerradas sin completar el bloque gold.")
    for method in method_stats(state):
        if method["n_responses"] < 3:
            out.append(f"{method['method_id']}: solo {method['n_responses']} respuesta(s).")
    fps = {row.get("kb_fingerprint") for row in valid_traces(state) if row.get("kb_fingerprint")}
    if len(fps) > 1:
        out.append("Hay más de un fingerprint de KB en las trazas.")
    live = protocol.get("kb_fingerprint")
    if live and fps and live not in fps:
        out.append("El fingerprint vivo de la KB no coincide con el de las trazas.")
    if t["n_complete"] >= int(protocol.get("n_target") or 0) and t["n_complete"]:
        out.append("Se alcanzó n objetivo: se puede cortar el reclutamiento.")
    return out
