"""Ensambla el payload tesis.decision.v1 para las 5 ventanas admin."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from prototipo.evaluation.decision.operability import (
    freeze_policy_ids,
    freeze_roles,
    operability_table,
)
from prototipo.evaluation.decision.scenarios import (
    DIGIT_MIN,
    FACT_MIN,
    classify_scenarios,
)

SCHEMA = "tesis.decision.v1"

_ROOT = Path(__file__).resolve().parents[2]
_SUMMARY = _ROOT / "evaluation" / "campaign_s5" / "results_summary.json"
_LATEST = _ROOT / "evaluation" / "campaign_s5" / "results" / "campaign_latest.json"


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def _campaign_ranking() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Preferir aggregates de campaign_latest; si no, results_summary.ranking."""
    latest = _load_json(_LATEST)
    meta: dict[str, Any] = {"path": None, "n_questions": None, "generated_at": None}
    if latest:
        per = latest.get("per_policy") or latest.get("aggregates") or []
        if isinstance(per, list) and per:
            meta.update(
                {
                    "path": "prototipo/evaluation/campaign_s5/results/campaign_latest.json",
                    "n_questions": latest.get("n_questions"),
                    "generated_at": latest.get("generated_at"),
                    "source": "campaign_latest",
                }
            )
            return per, meta
    summary = _load_json(_SUMMARY) or {}
    ranking = summary.get("ranking") or []
    meta.update(
        {
            "path": "prototipo/evaluation/campaign_s5/results_summary.json",
            "n_questions": summary.get("n_questions"),
            "generated_at": summary.get("generated_at"),
            "source": "results_summary",
            "identity_tokens_in_mean": summary.get("identity_tokens_in_mean"),
        }
    )
    return list(ranking), meta


def _norm_campaign_row(row: dict[str, Any]) -> dict[str, Any]:
    pid = str(row.get("id") or row.get("policy_id") or "")
    fact = row.get("fact_recall")
    if fact is None:
        fact = row.get("mean_fact_recall")
    digit = row.get("digit_recall")
    if digit is None:
        digit = row.get("mean_digit_recall")
    validity = row.get("validity")
    if validity is None:
        validity = row.get("mean_validity")
    reduction = row.get("reduction")
    if reduction is None:
        reduction = row.get("mean_reduction")
    tokens_out = row.get("tokens_out")
    if tokens_out is None:
        tokens_out = row.get("mean_tokens_out")
    cost_saved = row.get("cost_saved_vs_identity_usd")
    if cost_saved is None:
        cost_saved = row.get("mean_cost_saved_vs_identity_usd")
    return {
        "policy_id": pid,
        "fact_recall": _float(fact),
        "digit_recall": _float(digit),
        "validity": _float(validity),
        "reduction": _float(reduction),
        "tokens_out": _float(tokens_out),
        "cost_saved_vs_identity_usd": _float(cost_saved),
        "worth_compressing_share": _float(
            row.get("worth_compressing_share") or row.get("mean_worth_compressing_share")
        ),
    }


def _float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _lab_by_method(method_stats: list[dict[str, Any]] | None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in method_stats or []:
        mid = str(row.get("method_id") or "")
        if mid:
            out[mid] = row
    return out


def _estimate_saves(
    *,
    policy_id: str,
    reduction: float | None,
    cost_saved: float | None,
    tokens_out: float | None,
    identity_tokens: float | None,
) -> bool:
    if policy_id == "identity":
        return False
    if cost_saved is not None:
        return cost_saved > 0
    if reduction is not None and reduction > 0:
        return True
    if (
        tokens_out is not None
        and identity_tokens is not None
        and tokens_out < identity_tokens
    ):
        return True
    return False


def build_decision_dashboard(
    *,
    method_stats: list[dict[str, Any]] | None = None,
    policy_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Payload para GET /v1/lab/decision."""
    ids = policy_ids or freeze_policy_ids()
    roles = freeze_roles()
    ranking_raw, camp_meta = _campaign_ranking()
    camp_rows = {_norm_campaign_row(r)["policy_id"]: _norm_campaign_row(r) for r in ranking_raw}
    identity_tokens = _float(camp_meta.get("identity_tokens_in_mean"))
    if identity_tokens is None and "identity" in camp_rows:
        identity_tokens = camp_rows["identity"].get("tokens_out")

    lab = _lab_by_method(method_stats)

    fidelity_rows: list[dict[str, Any]] = []
    for pid in ids:
        c = camp_rows.get(pid, {"policy_id": pid})
        fact = c.get("fact_recall")
        digit = c.get("digit_recall")
        reduction = c.get("reduction")
        tokens_out = c.get("tokens_out")
        cost_saved = c.get("cost_saved_vs_identity_usd")
        # Completar reducción desde lab si campaña no la trae.
        lab_row = lab.get(pid, {})
        if reduction is None:
            recv = _float(lab_row.get("tokens_received_mean"))
            red_to = _float(lab_row.get("tokens_reduced_to_mean"))
            if recv and red_to is not None and recv > 0:
                reduction = max(0.0, 1.0 - (red_to / recv))
        if cost_saved is None:
            cost_saved = _float(lab_row.get("cost_saved_vs_identity_usd"))
        keeps_facts = fact is not None and fact >= FACT_MIN
        keeps_digits = digit is not None and digit >= DIGIT_MIN
        saves = _estimate_saves(
            policy_id=pid,
            reduction=reduction,
            cost_saved=cost_saved,
            tokens_out=tokens_out,
            identity_tokens=identity_tokens,
        )
        # Hard gate de producción: hechos + dígitos. El ahorro entra en worth_it (discusión).
        passes_gate = bool(keeps_facts and keeps_digits and pid != "identity")
        # Identity: referencia; se marca gate_anchor.
        if pid == "identity":
            passes_gate = False
        worth = bool(keeps_facts and keeps_digits and saves and pid != "identity")
        missing = []
        if fact is None:
            missing.append("fact_recall")
        if digit is None:
            missing.append("digit_recall")
        fidelity_rows.append(
            {
                "policy_id": pid,
                "rol": roles.get(pid, ""),
                "surface": "campaign_s5",
                "fact_recall": fact,
                "digit_recall": digit,
                "validity": c.get("validity"),
                "reduction": reduction,
                "tokens_out": tokens_out,
                "keeps_facts": keeps_facts,
                "keeps_digits": keeps_digits,
                "saves_vs_identity": saves,
                "worth_compressing": worth,
                "worth_compressing_share": c.get("worth_compressing_share"),
                "passes_gate": passes_gate,
                "gate_anchor": pid == "identity",
                "missing_fields": missing,
            }
        )

    human_rows: list[dict[str, Any]] = []
    for pid in ids:
        lab_row = lab.get(pid, {})
        n_compare = int(lab_row.get("n_compare") or 0)
        n_sel = int(lab_row.get("n_selections") or 0)
        human_rows.append(
            {
                "policy_id": pid,
                "rol": roles.get(pid, ""),
                "surface": "lab_live",
                "n_responses": lab_row.get("n_responses"),
                "n_likert": lab_row.get("n_likert"),
                "n_compare": n_compare,
                "n_selections": n_sel,
                "win_rate": _float(lab_row.get("win_rate")),
                "likert_mean": _float(lab_row.get("likert_mean")),
                "likert_utilidad_mean": _float(lab_row.get("likert_utilidad_mean")),
                "likert_completitud_mean": _float(lab_row.get("likert_completitud_mean")),
                "ragas_faithfulness_mean": _float(lab_row.get("ragas_faithfulness_mean")),
                "ragas_answer_relevancy_mean": _float(lab_row.get("ragas_answer_relevancy_mean")),
                "data_available": bool(lab_row),
            }
        )

    efficiency_rows: list[dict[str, Any]] = []
    for pid in ids:
        c = camp_rows.get(pid, {})
        lab_row = lab.get(pid, {})
        reduction = c.get("reduction")
        recv = _float(lab_row.get("tokens_received_mean"))
        red_to = _float(lab_row.get("tokens_reduced_to_mean"))
        if reduction is None and recv and red_to is not None and recv > 0:
            reduction = max(0.0, 1.0 - (red_to / recv))
        cost_saved = c.get("cost_saved_vs_identity_usd")
        if cost_saved is None:
            cost_saved = _float(lab_row.get("cost_saved_vs_identity_usd"))
        # Estimar ahorro de lab: identity cost - technique cost
        if cost_saved is None and lab:
            id_cost = _float((lab.get("identity") or {}).get("cost_claude_usd_mean"))
            my_cost = _float(lab_row.get("cost_claude_usd_mean"))
            if id_cost is not None and my_cost is not None and pid != "identity":
                cost_saved = round(id_cost - my_cost, 8)
        efficiency_rows.append(
            {
                "policy_id": pid,
                "rol": roles.get(pid, ""),
                "surface": "mixed",
                "reduction": reduction,
                "tokens_out_campaign": c.get("tokens_out"),
                "tokens_received_mean": recv,
                "tokens_reduced_to_mean": red_to,
                "tokens_cut_mean": _float(lab_row.get("tokens_cut_mean")),
                "cost_claude_usd_mean": _float(lab_row.get("cost_claude_usd_mean")),
                "cost_saved_vs_identity_usd": cost_saved,
                "reduce_ms_mean": _float(lab_row.get("reduce_ms_mean")),
                "llm_ms_mean": _float(lab_row.get("llm_ms_mean")),
                "answer_from_t0_ms_mean": _float(lab_row.get("answer_from_t0_ms_mean")),
                "latency_mean": _float(lab_row.get("latency_mean")),
            }
        )

    reduce_map = {
        r["policy_id"]: r.get("reduce_ms_mean") for r in efficiency_rows
    }
    operability_rows = operability_table(ids, reduce_ms_by_id=reduce_map)

    synthesis = classify_scenarios(
        fidelity_rows=fidelity_rows,
        human_rows=human_rows,
        efficiency_rows=efficiency_rows,
        operability_rows=operability_rows,
    )

    n_lab = sum(1 for r in human_rows if r.get("data_available"))
    return {
        "schema": SCHEMA,
        "thresholds": {
            "fact_recall_min": FACT_MIN,
            "digit_recall_min": DIGIT_MIN,
            "worth_it": {
                "fact_recall_min": FACT_MIN,
                "digit_recall_min": DIGIT_MIN,
                "cost_saved_gt": 0,
            },
        },
        "criteria_order": synthesis["criteria_applied"],
        "sources": {
            "campaign": camp_meta,
            "lab": {
                "surface": "method_stats",
                "n_techniques_with_data": n_lab,
                "n_method_stats": len(method_stats or []),
            },
            "freeze_policies": ids,
        },
        "windows": {
            "fidelity": {
                "id": "fidelity",
                "order": 1,
                "title": "Hard gate de fidelidad",
                "surface": "campaign_s5",
                "description": (
                    "fact_recall / digit_recall / validity de la campaña S5. "
                    "Sin pasar el gate no hay recomendación de producción."
                ),
                "rows": fidelity_rows,
            },
            "human": {
                "id": "human",
                "order": 2,
                "title": "Preferencia humana (ciega)",
                "surface": "lab_live",
                "description": (
                    "win_rate y Likert del laboratorio compare A/B/C. "
                    "Solo ranquea políticas que ya pasaron el hard gate."
                ),
                "rows": human_rows,
            },
            "efficiency": {
                "id": "efficiency",
                "order": 3,
                "title": "Eficiencia",
                "surface": "mixed",
                "description": (
                    "reduction y cost_saved_vs_identity_usd; luego latencia de pared "
                    "(answer_from_t0_ms)."
                ),
                "rows": efficiency_rows,
            },
            "operability": {
                "id": "operability",
                "order": 4,
                "title": "Operabilidad",
                "surface": "catalog+lab",
                "description": (
                    "Complejidad de despliegue, pasos YAML, deps auxiliares y reduce_ms."
                ),
                "rows": operability_rows,
            },
            "synthesis": {
                "id": "synthesis",
                "order": 5,
                "title": "Síntesis de escenario",
                "surface": "derived",
                "description": (
                    "Cruza las 4 ventanas, identifica escenarios activos y propone "
                    "recomendación bajo el criterio lexicográfico."
                ),
                **synthesis,
            },
        },
    }
