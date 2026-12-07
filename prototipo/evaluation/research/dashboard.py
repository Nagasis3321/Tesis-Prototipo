"""Dashboard tesista: 5 vistas + filtros globales sobre lab_ragas_scores y traces."""

from __future__ import annotations

import os
from collections import defaultdict
from typing import Any, Optional

from prototipo.data.ledger import query_hash
from prototipo.evaluation.research.formulas import spearman_rho, weighted_ragas
from prototipo.evaluation.research.instance import derive_instance_metrics
from prototipo.evaluation.research.queries import (
    IDENTITY_ID,
    _load_score_dicts,
    _mean,
    _ms_to_s,
    _rank_desc,
    _session_scope,
)
from prototipo.evaluation.research.taxonomy import (
    TYPOLOGY_LABELS,
    classify,
    facets_catalog,
)

SCHEMA = "tesis.research.dashboard.v1"
HARDWARE_DEFAULT = (
    "Hostinger KVM8 · topología modular (API 1.6CPU/4g + workers S4×2/prune/LL/summ)"
)
DIVERGENCE_THRESHOLD = 0.35


def _hardware_label() -> str:
    return os.environ.get("TESIS_HARDWARE_LABEL", HARDWARE_DEFAULT).strip() or HARDWARE_DEFAULT


def _round(value: Optional[float], digits: int = 4) -> Optional[float]:
    if value is None:
        return None
    return round(float(value), digits)


def _parse_list(raw: Optional[str | list[str]]) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def _gold_index(gold_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in gold_rows:
        prompt = str(row.get("prompt") or "").strip()
        if prompt:
            out[query_hash(prompt)] = row
            out[prompt] = row
        gid = str(row.get("id") or row.get("gold_id") or "").strip()
        if gid:
            out[gid.upper()] = row
    return out


def _human_index(snapshot: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    """(query_hash, technique_id) → likert / winner."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for row in snapshot.get("traces") or []:
        question = str(row.get("query") or "").strip()
        technique = str(row.get("method_id") or IDENTITY_ID)
        if not question:
            continue
        key = (query_hash(question), technique)
        bucket = out.setdefault(key, {"question": question, "technique_id": technique})
        likert = row.get("likert") if isinstance(row.get("likert"), dict) else {}
        if likert:
            bucket["likert"] = likert
            util = likert.get("utilidad")
            comp = likert.get("completitud")
            if isinstance(util, (int, float)):
                bucket["likert_utilidad"] = float(util)
            if isinstance(comp, (int, float)):
                bucket["likert_completitud"] = float(comp)
            overall = likert.get("overall")
            if overall is None:
                nums = [n for n in (util, comp) if isinstance(n, (int, float))]
                overall = sum(nums) / len(nums) if nums else None
            bucket["likert_overall"] = overall
        winner = row.get("compare_winner_id")
        if winner:
            bucket["preferred"] = str(winner) == technique
            bucket["compare_choice"] = row.get("compare_choice")
        if row.get("query_id"):
            bucket["query_id"] = row.get("query_id")
    return out


def _win_rates(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    try:
        from prototipo.lab.stats import method_stats

        return {
            str(row.get("method_id")): row
            for row in method_stats(snapshot)
            if row.get("method_id")
        }
    except Exception:
        return {}


def _enrich_row(
    row: dict[str, Any],
    *,
    gold_rows: list[dict[str, Any]],
    gold_by: dict[str, dict[str, Any]],
    human: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, Any]:
    item = derive_instance_metrics(dict(row))
    question = str(item.get("question") or "")
    technique = str(item.get("technique_id") or IDENTITY_ID)
    qh = str(item.get("query_hash") or (query_hash(question) if question else ""))
    gold = gold_by.get(qh) or gold_by.get(question) or {}
    tax = classify(
        question,
        gold_id=str(item.get("query_id") or gold.get("id") or gold.get("gold_id") or ""),
        category=str(gold.get("category") or ""),
        difficulty=str(gold.get("difficulty") or ""),
        gold_rows=gold_rows,
    )
    item.update(tax)
    item["query_hash"] = qh
    hum = human.get((qh, technique), {})
    item["likert"] = hum.get("likert")
    item["likert_overall"] = hum.get("likert_overall")
    item["likert_utilidad"] = hum.get("likert_utilidad")
    item["likert_completitud"] = hum.get("likert_completitud")
    item["preferred"] = hum.get("preferred")
    if not item.get("query_id"):
        item["query_id"] = hum.get("query_id") or tax.get("gold_id")
    faith = item.get("faithfulness")
    relev = item.get("answer_relevancy")
    combo = None
    if isinstance(faith, (int, float)) and isinstance(relev, (int, float)):
        combo = (float(faith) + float(relev)) / 2.0
    elif isinstance(faith, (int, float)):
        combo = float(faith)
    item["ragas_combo"] = combo
    likert_n = item.get("likert_overall")
    if isinstance(likert_n, (int, float)) and combo is not None:
        item["divergence"] = round((float(likert_n) / 5.0) - float(combo), 4)
    else:
        item["divergence"] = None
    return item


def _apply_filters(
    rows: list[dict[str, Any]],
    *,
    organismos: list[str],
    complexities: list[str],
    techniques: list[str],
    likert_min: Optional[float],
    likert_max: Optional[float],
) -> list[dict[str, Any]]:
    org_set = {item.lower() for item in organismos}
    cpx_set = set(complexities)
    tech_set = set(techniques)
    out: list[dict[str, Any]] = []
    for row in rows:
        if org_set and str(row.get("organismo") or "").lower() not in org_set:
            continue
        if cpx_set and str(row.get("complexity") or "") not in cpx_set:
            continue
        if tech_set and str(row.get("technique_id") or "") not in tech_set:
            continue
        overall = row.get("likert_overall")
        if likert_min is not None or likert_max is not None:
            if not isinstance(overall, (int, float)):
                continue
            if likert_min is not None and float(overall) < float(likert_min):
                continue
            if likert_max is not None and float(overall) >= float(likert_max):
                continue
        out.append(row)
    return out


def _by_technique(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[str(row.get("technique_id") or IDENTITY_ID)].append(row)
    return dict(buckets)


def _norm_series(values: list[Optional[float]]) -> list[float]:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return [0.0 for _ in values]
    lo, hi = min(nums), max(nums)
    out: list[float] = []
    for value in values:
        if value is None:
            out.append(0.0)
        elif hi == lo:
            raw = float(value)
            out.append(round(raw if 0.0 <= raw <= 100.0 else 50.0, 2))
        else:
            out.append(round(100.0 * (float(value) - lo) / (hi - lo), 2))
    return out


def _speed_score(t_total_s: Optional[float]) -> Optional[float]:
    if t_total_s is None or t_total_s <= 0:
        return None
    return 1.0 / float(t_total_s)


def _technique_rollups(
    rows: list[dict[str, Any]],
    human_stats: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    buckets = _by_technique(rows)
    identity = buckets.get(IDENTITY_ID) or []
    id_t_total = _mean(
        [float(r["t_total_ms"]) for r in identity if r.get("t_total_ms") is not None]
    )
    ordered = [IDENTITY_ID] + sorted(k for k in buckets if k != IDENTITY_ID)
    if IDENTITY_ID not in buckets:
        ordered = sorted(buckets)
    out: list[dict[str, Any]] = []
    for tid in ordered:
        items = buckets.get(tid) or []
        stats = human_stats.get(tid) or {}
        t_comp = _mean([float(r["t_comp_ms"]) for r in items if r.get("t_comp_ms") is not None])
        t_inf = _mean([float(r["t_inf_ms"]) for r in items if r.get("t_inf_ms") is not None])
        t_total = _mean(
            [float(r["t_total_ms"]) for r in items if r.get("t_total_ms") is not None]
        )
        cr = _mean([float(r["cr_pct"]) for r in items if r.get("cr_pct") is not None])
        oh = _mean([float(r["oh_pct"]) for r in items if r.get("oh_pct") is not None])
        delta_c = _mean(
            [float(r["delta_cost_usd"]) for r in items if r.get("delta_cost_usd") is not None]
        )
        cost = _mean(
            [float(r["cost_claude_usd"]) for r in items if r.get("cost_claude_usd") is not None]
        )
        tokens_pre_mean = _mean(
            [float(r["tokens_pre"]) for r in items if r.get("tokens_pre") is not None]
        )
        tokens_post_mean = _mean(
            [float(r["tokens_post"]) for r in items if r.get("tokens_post") is not None]
        )
        # Histórico: tokens_in_mean ≈ tokens de contexto pre (misma fuente que la ficha).
        tokens_in = tokens_pre_mean

        def _tok_in(r: dict[str, Any]) -> float | None:
            for key in ("tokens_post", "tokens_in", "tokens_pre"):
                if r.get(key) is not None:
                    try:
                        return float(r[key])
                    except (TypeError, ValueError):
                        return None
            return None

        def _tok_out(r: dict[str, Any]) -> float | None:
            if r.get("tokens_out") is None:
                return None
            try:
                return float(r["tokens_out"])
            except (TypeError, ValueError):
                return None

        tokens_in_vals = [v for v in (_tok_in(r) for r in items) if v is not None]
        tokens_out_vals = [v for v in (_tok_out(r) for r in items) if v is not None]
        cost_vals = [
            float(r["cost_claude_usd"])
            for r in items
            if r.get("cost_claude_usd") is not None
        ]
        faith = _mean([float(r["faithfulness"]) for r in items if r.get("faithfulness") is not None])
        relev = _mean(
            [float(r["answer_relevancy"]) for r in items if r.get("answer_relevancy") is not None]
        )
        prec = _mean(
            [float(r["context_precision"]) for r in items if r.get("context_precision") is not None]
        )
        # Media del corte filtrado (todas las puntuaciones de la técnica), no el stats global.
        overall_vals = [
            float(r["likert_overall"]) for r in items if r.get("likert_overall") is not None
        ]
        util_vals = [
            float(r["likert_utilidad"]) for r in items if r.get("likert_utilidad") is not None
        ]
        comp_vals = [
            float(r["likert_completitud"]) for r in items if r.get("likert_completitud") is not None
        ]
        likert = _mean(overall_vals)
        if likert is None and stats.get("likert_mean") is not None:
            likert = float(stats["likert_mean"])
        likert_util = _mean(util_vals)
        if likert_util is None and stats.get("likert_utilidad_mean") is not None:
            likert_util = float(stats["likert_utilidad_mean"])
        likert_comp = _mean(comp_vals)
        if likert_comp is None and stats.get("likert_completitud_mean") is not None:
            likert_comp = float(stats["likert_completitud_mean"])
        n_likert = len(overall_vals) or int(stats.get("n_likert") or 0)
        n_selected = sum(1 for r in items if r.get("preferred"))
        # Fallback global del snapshot si el corte no trae preferred.
        if n_selected == 0 and stats.get("n_selections") is not None:
            try:
                n_selected = int(stats.get("n_selections") or 0)
            except (TypeError, ValueError):
                n_selected = 0
        win = stats.get("win_rate")
        select_rate = (n_selected / len(items)) if items else None
        if select_rate is None and isinstance(win, (int, float)):
            select_rate = float(win)
        t_comp_s = _ms_to_s(t_comp)
        t_inf_s = _ms_to_s(t_inf)
        t_total_s = _ms_to_s(t_total)
        delta_t = None
        if tid != IDENTITY_ID and id_t_total is not None and t_total is not None:
            delta_t = _ms_to_s(id_t_total - t_total)
        efficiency = None
        if isinstance(delta_c, (int, float)) and t_comp_s and t_comp_s > 0:
            efficiency = delta_c / t_comp_s
        if tid == IDENTITY_ID:
            cr = 0.0
            delta_c = 0.0
            delta_t = 0.0
        out.append(
            {
                "technique_id": tid,
                "pipeline": tid,
                "n": len(items),
                "tokens_in_mean": _round(tokens_in, 1),
                "tokens_pre_mean": _round(tokens_pre_mean, 1),
                "tokens_post_mean": _round(tokens_post_mean, 1),
                "tokens_in_sum": int(round(sum(tokens_in_vals))) if tokens_in_vals else 0,
                "tokens_out_sum": int(round(sum(tokens_out_vals))) if tokens_out_vals else 0,
                "cr_pct": _round(cr, 2),
                "t_comp_s": t_comp_s,
                "t_inf_s": t_inf_s,
                "t_total_s": t_total_s,
                "overhead_pct": _round(oh, 2),
                "delta_t_neto_s": delta_t,
                "delta_c_usd": _round(delta_c, 6),
                "delta_c_sum_usd": _round(
                    sum(
                        float(r["delta_cost_usd"])
                        for r in items
                        if r.get("delta_cost_usd") is not None
                    ),
                    6,
                ),
                "cost_claude_usd": _round(cost, 6),
                "cost_sum_usd": _round(sum(cost_vals), 6) if cost_vals else None,
                "cost_1k_usd": _round((cost or 0) * 1000, 4) if cost is not None else None,
                "faithfulness": _round(faith, 4),
                "answer_relevancy": _round(relev, 4),
                "context_precision": _round(prec, 4),
                "ragas_combo": _round(
                    (faith + relev) / 2.0 if faith is not None and relev is not None else faith,
                    4,
                ),
                "likert_mean": _round(float(likert), 3) if isinstance(likert, (int, float)) else None,
                "likert_utilidad_mean": (
                    _round(float(likert_util), 3) if isinstance(likert_util, (int, float)) else None
                ),
                "likert_completitud_mean": (
                    _round(float(likert_comp), 3) if isinstance(likert_comp, (int, float)) else None
                ),
                "n_likert": n_likert,
                "n_selected": int(n_selected),
                "select_rate": _round(float(select_rate), 4) if isinstance(select_rate, (int, float)) else None,
                "win_rate": _round(float(win), 4) if isinstance(win, (int, float)) else None,
                "efficiency_usd_per_s": _round(efficiency, 6),
                "speed": _speed_score(t_total_s),
            }
        )
    return out


def _view_likert(rows: list[dict[str, Any]], rollups: list[dict[str, Any]]) -> dict[str, Any]:
    """Análisis humano Likert: KPIs, ranking y series por técnica."""
    scored = [r for r in rows if r.get("likert_overall") is not None]
    overall_vals = [float(r["likert_overall"]) for r in scored]
    util_vals = [float(r["likert_utilidad"]) for r in scored if r.get("likert_utilidad") is not None]
    comp_vals = [
        float(r["likert_completitud"]) for r in scored if r.get("likert_completitud") is not None
    ]
    dist = {str(star): 0 for star in range(1, 6)}
    for value in overall_vals:
        star = max(1, min(5, int(round(value))))
        dist[str(star)] += 1

    techniques = []
    for row in rollups:
        techniques.append(
            {
                "technique_id": row["technique_id"],
                "n": row.get("n") or 0,
                "n_likert": row.get("n_likert") or 0,
                "likert_mean": row.get("likert_mean"),
                "likert_utilidad_mean": row.get("likert_utilidad_mean"),
                "likert_completitud_mean": row.get("likert_completitud_mean"),
                "win_rate": row.get("win_rate"),
            }
        )
    ranking = sorted(
        [t for t in techniques if t.get("likert_mean") is not None],
        key=lambda item: float(item["likert_mean"]),
        reverse=True,
    )
    best = ranking[0] if ranking else None
    worst = ranking[-1] if ranking else None
    return {
        "kpis": {
            "n_likert": len(scored),
            "mean_overall": _round(_mean(overall_vals), 3),
            "mean_utilidad": _round(_mean(util_vals), 3),
            "mean_completitud": _round(_mean(comp_vals), 3),
            "best_technique_id": best["technique_id"] if best else None,
            "best_likert_mean": best["likert_mean"] if best else None,
            "worst_technique_id": worst["technique_id"] if worst else None,
            "worst_likert_mean": worst["likert_mean"] if worst else None,
        },
        "distribution": [{"score": int(k), "n": v} for k, v in dist.items()],
        "techniques": techniques,
        "ranking": ranking,
    }


def _view1(rollups: list[dict[str, Any]]) -> dict[str, Any]:
    compressing = [row for row in rollups if row["technique_id"] != IDENTITY_ID]
    kpis = {
        "savings_usd": _round(sum(float(r["delta_c_sum_usd"] or 0) for r in compressing), 4),
        "mean_cr_pct": _round(_mean([float(r["cr_pct"]) for r in compressing if r.get("cr_pct") is not None]), 2),
        "mean_faithfulness": _round(
            _mean([float(r["faithfulness"]) for r in rollups if r.get("faithfulness") is not None]),
            4,
        ),
        "mean_win_rate": _round(
            _mean([float(r["win_rate"]) for r in compressing if r.get("win_rate") is not None]),
            4,
        ),
    }
    bubbles = [
        {
            "technique_id": row["technique_id"],
            "x_t_total_s": row["t_total_s"],
            "y_faithfulness": row["faithfulness"],
            "size_cr_pct": row["cr_pct"] or 0,
            "delta_c_usd": row["delta_c_usd"],
        }
        for row in rollups
    ]
    axes = [
        {"id": "tokens", "label": "Ahorro de tokens"},
        {"id": "speed", "label": "Velocidad (1/T_total)"},
        {"id": "faithfulness", "label": "Fidelidad RAGAS"},
        {"id": "relevancy", "label": "Relevancia de respuesta"},
        {"id": "preference", "label": "Preferencia tester"},
    ]
    cr_n = _norm_series([r.get("cr_pct") for r in rollups])
    speed_n = _norm_series([r.get("speed") for r in rollups])
    faith_n = _norm_series(
        [None if r.get("faithfulness") is None else 100 * float(r["faithfulness"]) for r in rollups]
    )
    relev_n = _norm_series(
        [
            None if r.get("answer_relevancy") is None else 100 * float(r["answer_relevancy"])
            for r in rollups
        ]
    )
    pref_n = _norm_series(
        [None if r.get("win_rate") is None else 100 * float(r["win_rate"]) for r in rollups]
    )
    radar = []
    for index, row in enumerate(rollups):
        radar.append(
            {
                "technique_id": row["technique_id"],
                "values": {
                    "tokens": cr_n[index],
                    "speed": speed_n[index],
                    "faithfulness": faith_n[index],
                    "relevancy": relev_n[index],
                    "preference": pref_n[index],
                },
            }
        )
    return {"kpis": kpis, "bubbles": bubbles, "radar_axes": axes, "radar": radar, "table": rollups}


def _view2(rows: list[dict[str, Any]], rollups: list[dict[str, Any]]) -> dict[str, Any]:
    trend: list[dict[str, Any]] = []
    for row in rows:
        if row.get("tokens_pre") is None or row.get("t_comp_ms") is None:
            continue
        trend.append(
            {
                "technique_id": row.get("technique_id"),
                "tokens_pre": row.get("tokens_pre"),
                "t_comp_s": _ms_to_s(row.get("t_comp_ms")),
            }
        )
    stacked = [
        {
            "technique_id": row["technique_id"],
            "t_comp_s": row["t_comp_s"] or 0,
            "t_inf_s": row["t_inf_s"] or 0,
            "t_total_s": row["t_total_s"] or 0,
        }
        for row in rollups
    ]
    profitability = [
        {
            "technique_id": row["technique_id"],
            "pipeline": row["technique_id"],
            "overhead_pct": row["overhead_pct"],
            "delta_t_neto_s": row["delta_t_neto_s"],
            "delta_c_usd": row["delta_c_usd"],
            "efficiency_usd_per_s": row["efficiency_usd_per_s"],
            "n": row["n"],
        }
        for row in rollups
    ]
    return {
        "hardware": _hardware_label(),
        "stacked": stacked,
        "trend": trend,
        "profitability": profitability,
    }


def _view3(rows: list[dict[str, Any]], rollups: list[dict[str, Any]]) -> dict[str, Any]:
    dual = [
        {
            "technique_id": row["technique_id"],
            "likert_mean": row["likert_mean"],
            "ragas_combo": row["ragas_combo"],
            "faithfulness": row["faithfulness"],
            "win_rate": row["win_rate"],
        }
        for row in rollups
    ]
    likert_ranks = _rank_desc([r.get("likert_mean") for r in rollups])
    ragas_ranks = _rank_desc([r.get("ragas_combo") for r in rollups])
    paired_l: list[float] = []
    paired_r: list[float] = []
    for left, right in zip(likert_ranks, ragas_ranks):
        if left is None or right is None:
            continue
        paired_l.append(float(left))
        paired_r.append(float(right))
    rho = spearman_rho(paired_l, paired_r)
    divergences: list[dict[str, Any]] = []
    for row in rows:
        delta = row.get("divergence")
        if delta is None:
            continue
        if abs(float(delta)) < DIVERGENCE_THRESHOLD:
            continue
        divergences.append(
            {
                "score_id": row.get("score_id"),
                "query_id": row.get("query_id") or row.get("query_hash"),
                "question": row.get("question"),
                "technique_id": row.get("technique_id"),
                "faithfulness": row.get("faithfulness"),
                "ragas_combo": row.get("ragas_combo"),
                "likert_overall": row.get("likert_overall"),
                "divergence": delta,
                "organismo": row.get("organismo"),
                "doc_typology_label": row.get("doc_typology_label"),
            }
        )
    divergences.sort(key=lambda item: abs(float(item["divergence"])), reverse=True)
    high_high = high_low = low_high = low_low = 0
    for row in rollups:
        if row.get("likert_mean") is None or row.get("ragas_combo") is None:
            continue
        human_hi = float(row["likert_mean"]) >= 3.5
        ragas_hi = float(row["ragas_combo"]) >= 0.7
        if human_hi and ragas_hi:
            high_high += 1
        elif human_hi and not ragas_hi:
            high_low += 1
        elif not human_hi and ragas_hi:
            low_high += 1
        else:
            low_low += 1
    agree = high_high + low_low
    disagree = high_low + low_high
    return {
        "spearman_rho": rho,
        "confusion": {
            "agree": agree,
            "disagree": disagree,
            "high_high": high_high,
            "high_low": high_low,
            "low_high": low_high,
            "low_low": low_low,
            "human_threshold": 3.5,
            "ragas_threshold": 0.7,
        },
        "dual_axis": dual,
        "divergences": divergences[:80],
    }


def _view4(rows: list[dict[str, Any]], techniques: list[str]) -> dict[str, Any]:
    tech_ids = techniques or sorted({str(r.get("technique_id") or IDENTITY_ID) for r in rows})
    cells: dict[tuple[str, str], list[float]] = defaultdict(list)
    for row in rows:
        faith = row.get("faithfulness")
        if faith is None:
            continue
        cells[(str(row.get("doc_typology") or "guias_narrativas"), str(row.get("technique_id")))].append(
            float(faith)
        )
    typologies = list(TYPOLOGY_LABELS.keys())
    matrix = []
    for typology in typologies:
        row_out: dict[str, Any] = {
            "doc_typology": typology,
            "label": TYPOLOGY_LABELS[typology],
            "values": {},
        }
        for tid in tech_ids:
            vals = cells.get((typology, tid)) or []
            row_out["values"][tid] = _round(_mean(vals), 3)
        matrix.append(row_out)
    questions: dict[str, dict[str, Any]] = {}
    for row in rows:
        qh = str(row.get("query_hash") or "")
        if not qh:
            continue
        bucket = questions.setdefault(
            qh,
            {
                "query_hash": qh,
                "query_id": row.get("query_id"),
                "question": row.get("question"),
                "organismo": row.get("organismo"),
                "doc_typology": row.get("doc_typology"),
                "doc_typology_label": row.get("doc_typology_label"),
                "n_techniques": 0,
            },
        )
        bucket["n_techniques"] += 1
    catalog = sorted(questions.values(), key=lambda item: str(item.get("question") or ""))
    return {"techniques": tech_ids, "heatmap": matrix, "queries": catalog[:200]}


def _best_for_typology(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        grouped[str(row.get("doc_typology") or "guias_narrativas")][
            str(row.get("technique_id") or IDENTITY_ID)
        ].append(row)
    rules = []
    for typology, by_tech in grouped.items():
        scored: list[tuple[float, str, dict[str, Any]]] = []
        for tid, items in by_tech.items():
            if tid == IDENTITY_ID and len(by_tech) > 1:
                continue
            faith = _mean([float(r["faithfulness"]) for r in items if r.get("faithfulness") is not None]) or 0.0
            cr = _mean([float(r["cr_pct"]) for r in items if r.get("cr_pct") is not None]) or 0.0
            score = 0.55 * faith + 0.45 * (cr / 100.0)
            scored.append((score, tid, {"faithfulness": faith, "cr_pct": cr, "n": len(items)}))
        if not scored:
            continue
        scored.sort(reverse=True)
        best_score, best_id, extra = scored[0]
        rules.append(
            {
                "when": {"doc_typology": typology, "label": TYPOLOGY_LABELS.get(typology, typology)},
                "technique_id": best_id,
                "score": _round(best_score, 4),
                "faithfulness": _round(extra["faithfulness"], 4),
                "cr_pct": _round(extra["cr_pct"], 2),
                "n": extra["n"],
            }
        )
    return rules


def _view5(
    rows: list[dict[str, Any]],
    rollups: list[dict[str, Any]],
    *,
    monthly_volume: int,
) -> dict[str, Any]:
    rules = _best_for_typology(rows)
    identity = next((r for r in rollups if r["technique_id"] == IDENTITY_ID), None)
    by_id = {r["technique_id"]: r for r in rollups}
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[str(row.get("doc_typology") or "guias_narrativas")] += 1
    total_n = sum(counts.values()) or 1
    identity_cost = (identity or {}).get("cost_claude_usd") or 0.0
    mixed_cost = 0.0
    for rule in rules:
        share = counts.get(rule["when"]["doc_typology"], 0) / total_n
        tech_cost = (by_id.get(rule["technique_id"]) or {}).get("cost_claude_usd") or identity_cost
        mixed_cost += share * float(tech_cost or 0)
    if not rules:
        best = max(
            (r for r in rollups if r["technique_id"] != IDENTITY_ID),
            key=lambda r: (r.get("faithfulness") or 0, r.get("cr_pct") or 0),
            default=identity,
        )
        mixed_cost = float((best or {}).get("cost_claude_usd") or identity_cost)
        default_id = (best or {}).get("technique_id") or IDENTITY_ID
    else:
        default_id = rules[0]["technique_id"]
    volume = max(1, int(monthly_volume or 50000))
    base_month = float(identity_cost) * volume
    opt_month = float(mixed_cost) * volume
    saved = base_month - opt_month
    overhead = _mean(
        [float(r["t_comp_s"]) for r in rollups if r["technique_id"] != IDENTITY_ID and r.get("t_comp_s")]
    )
    config = {
        "schema": "elmisio.pipeline_config.v1",
        "hardware": _hardware_label(),
        "default_technique": default_id,
        "routing": [
            {
                "when": rule["when"],
                "technique_id": rule["technique_id"],
                "reason": (
                    f"Mejor trade-off fidelidad/compresión "
                    f"(F={rule['faithfulness']}, CR={rule['cr_pct']}%)"
                ),
            }
            for rule in rules
        ],
    }
    return {
        "rules": rules,
        "pipeline_config": config,
        "projection": {
            "monthly_volume": volume,
            "cost_identity_usd": _round(base_month, 2),
            "cost_optimized_usd": _round(opt_month, 2),
            "savings_usd": _round(saved, 2),
            "savings_pct": _round((saved / base_month) * 100, 1) if base_month else None,
            "overhead_s": _round(overhead, 4),
        },
    }


def deleted_spans(original: str, compressed: str) -> list[str]:
    """Palabras del C_ret que no aparecen en C_comp (resalte de poda)."""
    orig = {token.lower() for token in (original or "").split() if token.strip()}
    keep = {token.lower() for token in (compressed or "").split() if token.strip()}
    return [token for token in (original or "").split() if token.lower() in orig - keep]


def dashboard(
    *,
    organismo: Optional[str | list[str]] = None,
    complexity: Optional[str | list[str]] = None,
    techniques: Optional[str | list[str]] = None,
    likert_min: Optional[float] = None,
    likert_max: Optional[float] = None,
    monthly_volume: int = 50000,
    session=None,
) -> dict[str, Any]:
    organismos = _parse_list(organismo)
    complexities = _parse_list(complexity)
    tech_filter = _parse_list(techniques)
    with _session_scope(session) as sess:
        raw = _load_score_dicts(sess, limit=20_000)
    snapshot: dict[str, Any] = {}
    try:
        from prototipo.lab.store import get_store

        snapshot = get_store().snapshot()
    except Exception:
        snapshot = {}
    gold_rows = list(snapshot.get("gold") or [])
    if not gold_rows:
        from prototipo.lab.seed import GOLD

        gold_rows = list(GOLD)
    gold_by = _gold_index(gold_rows)
    human = _human_index(snapshot)
    enriched = [
        _enrich_row(row, gold_rows=gold_rows, gold_by=gold_by, human=human) for row in raw
    ]
    filtered = _apply_filters(
        enriched,
        organismos=organismos,
        complexities=complexities,
        techniques=tech_filter,
        likert_min=likert_min,
        likert_max=likert_max,
    )
    human_stats = _win_rates(snapshot)
    rollups = _technique_rollups(filtered, human_stats)
    tech_ids = [row["technique_id"] for row in rollups]
    return {
        "schema": SCHEMA,
        "hardware": _hardware_label(),
        "filters": {
            "organismo": organismos,
            "complexity": complexities,
            "techniques": tech_filter,
            "likert_min": likert_min,
            "likert_max": likert_max,
        },
        "facets": {
            **facets_catalog(),
            "techniques": sorted({str(r.get("technique_id") or IDENTITY_ID) for r in enriched}),
            "organismos_present": sorted({str(r.get("organismo")) for r in enriched if r.get("organismo")}),
        },
        "n_instances": len(filtered),
        "n_total": len(enriched),
        "view1": _view1(rollups),
        "view2": _view2(filtered, rollups),
        "view_likert": _view_likert(filtered, rollups),
        "view3": _view3(filtered, rollups),
        "view4": _view4(filtered, tech_filter or tech_ids),
        "view5": _view5(filtered, rollups, monthly_volume=monthly_volume),
    }


def _context_blob(item: dict[str, Any]) -> tuple[str, str, str, list[str]]:
    """(retrieved, compressed_raw, compressed_sent, focus_warnings)."""
    original = ""
    cret = item.get("retrieved_context")
    if isinstance(cret, list):
        original = "\n\n".join(str(part) for part in cret if part)
    elif cret:
        original = str(cret)
    compressed = str(item.get("compressed_context") or "")
    extras = item.get("extras") if isinstance(item.get("extras"), dict) else {}
    context_raw = str(
        extras.get("context_raw")
        or item.get("compressed_context_raw")
        or ""
    )
    warnings = list(extras.get("focus_warnings") or item.get("focus_warnings") or [])
    return original, context_raw, compressed, [str(w) for w in warnings]


def _column_from_item(item: dict[str, Any]) -> dict[str, Any]:
    original, context_raw, compressed, warnings = _context_blob(item)
    return {
        "score_id": item.get("score_id"),
        "technique_id": item.get("technique_id"),
        "participant_id": item.get("participant_id"),
        "conversation_id": item.get("conversation_id"),
        "compare_run_id": item.get("compare_run_id"),
        "trace_id": item.get("trace_id"),
        "at": item.get("at"),
        "retrieved_context": original,
        "compressed_context_raw": context_raw,
        "compressed_context": compressed,
        "focus_warnings": warnings,
        "deleted_tokens": deleted_spans(original, compressed)[:80],
        "answer": item.get("answer"),
        "tokens_pre": item.get("tokens_pre"),
        "tokens_post": item.get("tokens_post"),
        "cr_pct": item.get("cr_pct"),
        "t_comp_ms": item.get("t_comp_ms"),
        "t_inf_ms": item.get("t_inf_ms"),
        "faithfulness": item.get("faithfulness"),
        "answer_relevancy": item.get("answer_relevancy"),
        "likert_overall": item.get("likert_overall"),
    }


def _at_sort_key(row: dict[str, Any]) -> str:
    return str(row.get("at") or "")


def side_by_side(
    query_hash_value: str,
    techniques: Optional[str | list[str]] = None,
    *,
    session=None,
) -> Optional[dict[str, Any]]:
    wanted = (query_hash_value or "").strip()
    if not wanted:
        return None
    tech = _parse_list(techniques)[:3]
    with _session_scope(session) as sess:
        raw = _load_score_dicts(sess, limit=20_000)
    snapshot = {}
    try:
        from prototipo.lab.store import get_store

        snapshot = get_store().snapshot()
    except Exception:
        snapshot = {}
    gold_rows = list(snapshot.get("gold") or [])
    gold_by = _gold_index(gold_rows)
    human = _human_index(snapshot)
    matches = []
    for row in raw:
        item = _enrich_row(row, gold_rows=gold_rows, gold_by=gold_by, human=human)
        if str(item.get("query_hash") or "") != wanted and str(item.get("query_id") or "") != wanted:
            continue
        if tech and item.get("technique_id") not in tech:
            continue
        matches.append(item)
    if not matches:
        return None
    # Todas las ocasiones (más reciente primero) — cada compare puede variar.
    occasions_src = sorted(matches, key=_at_sort_key, reverse=True)
    occasions = [_column_from_item(item) for item in occasions_src]

    # columns: una por técnica (sin duplicar nombres). Preferir la más reciente.
    by_tech: dict[str, dict[str, Any]] = {}
    for item in occasions_src:
        tid = str(item.get("technique_id") or IDENTITY_ID)
        if tid not in by_tech:
            by_tech[tid] = item
    if tech:
        ordered = [by_tech[tid] for tid in tech if tid in by_tech]
    else:
        ordered = sorted(
            by_tech.values(),
            key=lambda row: (
                0 if row.get("technique_id") == IDENTITY_ID else 1,
                str(row.get("technique_id") or ""),
            ),
        )[:3]
    columns = [_column_from_item(item) for item in ordered]
    technique_ids: list[str] = []
    for item in occasions_src:
        tid = str(item.get("technique_id") or "").strip()
        if tid and tid not in technique_ids:
            technique_ids.append(tid)

    first = occasions_src[0]
    return {
        "schema": "tesis.research.side_by_side.v1",
        "query_hash": wanted,
        "question": first.get("question"),
        "organismo": first.get("organismo"),
        "doc_typology_label": first.get("doc_typology_label"),
        "technique_ids": technique_ids,
        "occasions": occasions,
        "columns": columns,
    }


def inspect_instance(score_id: str, *, session=None) -> Optional[dict[str, Any]]:
    sid = (score_id or "").strip()
    if not sid:
        return None
    with _session_scope(session) as sess:
        from prototipo.data.db.models import LabRagasScore
        from prototipo.data.db.ragas_repo import score_out

        row = sess.get(LabRagasScore, sid)
        if row is None:
            return None
        raw = score_out(row)
    snapshot = {}
    try:
        from prototipo.lab.store import get_store

        snapshot = get_store().snapshot()
    except Exception:
        snapshot = {}
    gold_rows = list(snapshot.get("gold") or [])
    item = _enrich_row(
        raw,
        gold_rows=gold_rows,
        gold_by=_gold_index(gold_rows),
        human=_human_index(snapshot),
    )
    item["schema"] = "tesis.research.inspect.v1"
    extras = item.get("extras") if isinstance(item.get("extras"), dict) else {}
    cret = item.get("retrieved_context")
    if isinstance(cret, list):
        retrieved_joined = "\n\n".join(str(part) for part in cret if part)
    else:
        retrieved_joined = str(cret or "")
    item["context_layers"] = {
        "retrieved_context": retrieved_joined,
        "compressed_context_raw": str(
            extras.get("context_raw") or item.get("compressed_context_raw") or ""
        ),
        "compressed_context": str(item.get("compressed_context") or ""),
        "focus_warnings": list(
            extras.get("focus_warnings") or item.get("focus_warnings") or []
        ),
    }
    return item


def _consultation_id(item: dict[str, Any]) -> str:
    return str(
        item.get("compare_run_id")
        or item.get("run_id")
        or item.get("score_id")
        or ""
    ).strip()


def _retrieved_text(item: dict[str, Any]) -> str:
    original, _, _, _ = _context_blob(item)
    return original


def list_consultations(
    *,
    limit: int = 100,
    offset: int = 0,
    users_only: bool = False,
    session=None,
) -> dict[str, Any]:
    """Consultas recientes (compare/run), más nuevas primero."""
    lim = max(1, min(int(limit or 100), 500))
    off = max(0, int(offset or 0))
    with _session_scope(session) as sess:
        raw = _load_score_dicts(sess, limit=20_000)
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in raw:
        if users_only and not str(row.get("participant_id") or "").strip():
            continue
        cid = _consultation_id(row)
        if not cid:
            continue
        groups.setdefault(cid, []).append(row)
    stubs: list[dict[str, Any]] = []
    for cid, items in groups.items():
        items_sorted = sorted(items, key=_at_sort_key, reverse=True)
        first = items_sorted[0]
        tech_ids: list[str] = []
        has_s4 = False
        has_s5 = False
        for item in items_sorted:
            tid = str(item.get("technique_id") or "").strip()
            if tid and tid not in tech_ids:
                tech_ids.append(tid)
            if _retrieved_text(item).strip():
                has_s4 = True
            original, raw_ctx, sent, _ = _context_blob(item)
            if (raw_ctx or sent or original).strip() and tid != IDENTITY_ID:
                has_s5 = True
            elif (raw_ctx or sent).strip():
                has_s5 = True
        stubs.append(
            {
                "consultation_id": cid,
                "compare_run_id": first.get("compare_run_id") or None,
                "run_id": first.get("run_id") or None,
                "participant_id": first.get("participant_id") or None,
                "conversation_id": first.get("conversation_id") or None,
                "question": first.get("question") or "",
                "query_hash": first.get("query_hash") or "",
                "at": first.get("at") or "",
                "technique_ids": tech_ids,
                "n_techniques": len(tech_ids),
                "has_s4": has_s4,
                "has_s5": has_s5,
            }
        )
    stubs.sort(key=lambda row: str(row.get("at") or ""), reverse=True)
    page = stubs[off : off + lim]
    return {
        "schema": "tesis.research.consultations.v1",
        "n": len(stubs),
        "limit": lim,
        "offset": off,
        "users_only": bool(users_only),
        "rows": page,
    }


def consultation_contexts(
    consultation_id: str,
    *,
    session=None,
) -> Optional[dict[str, Any]]:
    """S4 (RAG) + S5 por técnica para una consulta de usuario (compare/run)."""
    wanted = (consultation_id or "").strip()
    if not wanted:
        return None
    with _session_scope(session) as sess:
        raw = _load_score_dicts(sess, limit=20_000)
    matches = [row for row in raw if _consultation_id(row) == wanted]
    if not matches:
        # Fallback: comparar solo por compare_run_id o run_id sueltos.
        matches = [
            row
            for row in raw
            if str(row.get("compare_run_id") or "").strip() == wanted
            or str(row.get("run_id") or "").strip() == wanted
        ]
    if not matches:
        return None
    matches.sort(
        key=lambda row: (
            0 if str(row.get("technique_id") or "") == IDENTITY_ID else 1,
            int(row.get("order_index") or 0),
            str(row.get("technique_id") or ""),
        )
    )
    first = max(matches, key=_at_sort_key)
    s4_text = ""
    s4_tokens_pre = None
    for item in matches:
        text = _retrieved_text(item)
        if text.strip():
            s4_text = text
            s4_tokens_pre = item.get("tokens_pre")
            break
    s4_passages: list[dict[str, Any]] = []
    s4_meta: dict[str, Any] = {}
    for item in matches:
        extras = item.get("extras") if isinstance(item.get("extras"), dict) else {}
        passages = extras.get("s4_passages")
        if isinstance(passages, list) and passages:
            s4_passages = [_s4_passage_out(p) for p in passages if isinstance(p, dict)]
            s4_meta = dict(extras.get("s4_meta") or {})
            break
    if not s4_passages:
        s4_passages = [
            _s4_passage_out({"text": text, "rank": i + 1})
            for i, text in enumerate(_retrieved_list(matches))
        ]
    techniques: list[dict[str, Any]] = []
    seen_tech: set[str] = set()
    for item in matches:
        tid = str(item.get("technique_id") or IDENTITY_ID)
        if tid in seen_tech:
            continue
        seen_tech.add(tid)
        col = _column_from_item(item)
        techniques.append(
            {
                "score_id": col.get("score_id"),
                "technique_id": tid,
                "participant_id": col.get("participant_id"),
                "at": col.get("at"),
                "answer": col.get("answer") or "",
                "compressed_context_raw": col.get("compressed_context_raw") or "",
                "compressed_context": col.get("compressed_context") or "",
                "focus_warnings": list(col.get("focus_warnings") or []),
                "deleted_tokens": list(col.get("deleted_tokens") or []),
                "tokens_pre": col.get("tokens_pre"),
                "tokens_post": col.get("tokens_post"),
                "cr_pct": col.get("cr_pct"),
                "t_comp_ms": col.get("t_comp_ms"),
                "t_inf_ms": col.get("t_inf_ms"),
                "faithfulness": col.get("faithfulness"),
                "answer_relevancy": col.get("answer_relevancy"),
                "timings": dict(extras_of(item).get("timings") or {}),
                "llm_provider": extras_of(item).get("llm_provider"),
                "llm_model": extras_of(item).get("llm_model"),
                "llm_fallback": extras_of(item).get("llm_fallback"),
                "judge_engine": extras_of(item).get("engine"),
            }
        )
    return {
        "schema": "tesis.research.consultation.v1",
        "consultation_id": wanted,
        "compare_run_id": first.get("compare_run_id") or None,
        "run_id": first.get("run_id") or None,
        "participant_id": first.get("participant_id") or None,
        "conversation_id": first.get("conversation_id") or None,
        "question": first.get("question") or "",
        "query_hash": first.get("query_hash") or "",
        "at": first.get("at") or "",
        "s4": {
            "retrieved_context": s4_text,
            "tokens_pre": s4_tokens_pre,
            "passages": s4_passages,
            "meta": s4_meta,
        },
        "techniques": techniques,
    }


def extras_of(item: dict[str, Any]) -> dict[str, Any]:
    extras = item.get("extras")
    return extras if isinstance(extras, dict) else {}


def _retrieved_list(matches: list[dict[str, Any]]) -> list[str]:
    for item in matches:
        ret = item.get("retrieved_context")
        if not isinstance(ret, list) or not ret:
            ret = extras_of(item).get("retrieved_context")
        if isinstance(ret, list) and ret:
            return [str(t) for t in ret if str(t or "").strip()]
    return []


def _s4_passage_out(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "rank": p.get("rank"),
        "text": str(p.get("text") or ""),
        "source": p.get("source") or p.get("category"),
        "section_title": p.get("section_title"),
        "section_score": p.get("section_score"),
        "matched_terms": list(p.get("matched_terms") or []),
        "doc_rank": p.get("doc_rank"),
        "rrf_score": p.get("rrf_score"),
        "lex_rank": p.get("lex_rank"),
        "vec_rank": p.get("vec_rank"),
        "truncated": bool(p.get("truncated")),
    }
