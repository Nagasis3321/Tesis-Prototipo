"""Clasificador de escenarios futuros a partir de las 4 ventanas de decisión."""

from __future__ import annotations

from typing import Any

FACT_MIN = 0.85
DIGIT_MIN = 0.5
COMBO_EPS = 0.02

# Texto humano para la ventana 5 (síntesis). La evidencia numérica se completa al clasificar.
SCENARIO_COPY: dict[str, dict[str, str]] = {
    "baseline-malo": {
        "why_plain": (
            "El corte ciego del producto (truncate) tira números de horarios y montos. "
            "Otras técnicas extractivas los conservan."
        ),
        "rule_plain": f"digit_recall(truncate) < {DIGIT_MIN} y al menos un extractivo ≥ {DIGIT_MIN}",
        "implication": "No recomendar truncate solo como estrategia de producción.",
    },
    "extractivo": {
        "why_plain": (
            "En trámites con cifras, borrar o recortar texto (extractivo) es más seguro "
            "que resumir/reescribir (puede fusionar plazos)."
        ),
        "rule_plain": f"digit_recall(resumen) < {DIGIT_MIN} mientras pruning/Lingua ≥ {DIGIT_MIN}",
        "implication": "Preferir pruning o LLMLingua-2 frente a resumen abstractivo.",
    },
    "combo-nulo": {
        "why_plain": (
            "Agregar rerank antes de LLMLingua-2 no mejora hechos ni dígitos de forma medible. "
            "Suma pasos y deps sin premio claro."
        ),
        "rule_plain": f"|Δ fact| y |Δ digit| entre sola y combo < {COMBO_EPS}",
        "implication": "Elegir la técnica sola (más simple de operar).",
    },
    "combo-gana": {
        "why_plain": (
            "Filtrar documentos y después comprimir mejora la calidad del contexto "
            "respecto de comprimir solo."
        ),
        "rule_plain": f"combo mejora fact o digit vs sola por más de {COMBO_EPS}",
        "implication": "Recomendar la cascada rerank → LLMLingua-2.",
    },
    "divergencia": {
        "why_plain": (
            "Lo que conserva mejor el contexto automático no es lo que los testers eligen "
            "como mejor respuesta."
        ),
        "rule_plain": "mejor del hard gate ≠ mejor win_rate entre survivors",
        "implication": "Informar en dual-track: piso automático + ranking humano.",
    },
    "latencia": {
        "why_plain": (
            "Comprimir tarda tanto (o más) que el ahorro de tokens en la respuesta, "
            "así que la experiencia no mejora."
        ),
        "rule_plain": "reduce_ms alto y cost_saved ≤ 0",
        "implication": "Comprimir solo si el contexto es muy largo o el SLA lo tolera.",
    },
    "no-comprimir": {
        "why_plain": (
            "Sin comprimir (identity) gusta más a las personas, o nadie pasa el piso "
            "de fidelidad al comprimir."
        ),
        "rule_plain": "identity lidera win_rate, o no hay survivors del gate",
        "implication": "No forzar S5 por defecto; revisar retrieve / volumen real.",
    },
    "victoria": {
        "why_plain": (
            "Hay una política que no es superada en calidad y reducción a la vez "
            "(entre las que pasan el gate)."
        ),
        "rule_plain": "una survivor domina fact, digit y reduction (y el humano no la desmiente)",
        "implication": "Proponer esa política como candidata principal.",
    },
    "pareto": {
        "why_plain": (
            "Una técnica guarda mejor los hechos; otra ahorra más tokens. "
            "No hay un único campeón para todos los criterios."
        ),
        "rule_plain": "ninguna survivor domina calidad y reducción a la vez (o diverge del humano)",
        "implication": "Recomendar por perfil: calidad vs costo.",
    },
}


def _enrich_scenario(sc: dict[str, Any]) -> dict[str, Any]:
    meta = SCENARIO_COPY.get(str(sc.get("id") or ""), {})
    out = dict(sc)
    out.setdefault("why_plain", meta.get("why_plain", ""))
    out.setdefault("rule_plain", meta.get("rule_plain", ""))
    out.setdefault("implication", meta.get("implication", ""))
    return out


def _f(row: dict[str, Any], key: str) -> float | None:
    v = row.get(key)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _by_id(rows: list[dict[str, Any]], key: str = "policy_id") -> dict[str, dict[str, Any]]:
    return {str(r.get(key)): r for r in rows if r.get(key)}


def classify_scenarios(
    *,
    fidelity_rows: list[dict[str, Any]],
    human_rows: list[dict[str, Any]],
    efficiency_rows: list[dict[str, Any]],
    operability_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Devuelve escenarios activos, ranking lexicográfico y recomendación."""
    fid = _by_id(fidelity_rows)
    hum = _by_id(human_rows)
    eff = _by_id(efficiency_rows)
    op = _by_id(operability_rows)

    survivors = [
        pid
        for pid, row in fid.items()
        if row.get("passes_gate") and pid != "identity"
    ]
    # Identity nunca "pasa" como recomendación de compresión; se usa como ancla.
    scenarios: list[dict[str, Any]] = []

    truncate = fid.get("truncate_chars")
    extractives = [
        fid[p]
        for p in ("pruning", "llmlingua2", "rerank_then_llmlingua2")
        if p in fid
    ]
    if truncate and extractives:
        dig_t = _f(truncate, "digit_recall") or 0.0
        if dig_t < DIGIT_MIN and any(
            (_f(r, "digit_recall") or 0.0) >= DIGIT_MIN for r in extractives
        ):
            scenarios.append(
                {
                    "id": "baseline-malo",
                    "title": "El baseline de producto pierde fuerte",
                    "confidence": "high",
                    "evidence": (
                        f"truncate_chars digit_recall={dig_t:.3f} < {DIGIT_MIN}; "
                        "extractivos conservan dígitos."
                    ),
                }
            )

    summ = fid.get("rerank_then_summarization") or fid.get("summarization")
    if summ and extractives:
        dig_s = _f(summ, "digit_recall") or 0.0
        if dig_s < DIGIT_MIN and any(
            (_f(r, "digit_recall") or 0.0) >= DIGIT_MIN for r in extractives
        ):
            scenarios.append(
                {
                    "id": "extractivo",
                    "title": "Extractivo gana; abstractivo/resumen pierde en trámites",
                    "confidence": "high",
                    "evidence": (
                        f"{summ.get('policy_id')} digit_recall={dig_s:.3f}; "
                        "pruning/Lingua pasan el piso de dígitos."
                    ),
                }
            )

    solo = fid.get("llmlingua2")
    combo = fid.get("rerank_then_llmlingua2")
    if solo and combo:
        df = abs((_f(solo, "fact_recall") or 0) - (_f(combo, "fact_recall") or 0))
        dd = abs((_f(solo, "digit_recall") or 0) - (_f(combo, "digit_recall") or 0))
        if df < COMBO_EPS and dd < COMBO_EPS:
            scenarios.append(
                {
                    "id": "combo-nulo",
                    "title": "El rerank no aporta (combo ≈ sola)",
                    "confidence": "high",
                    "evidence": (
                        f"|Δ fact|={df:.3f}, |Δ digit|={dd:.3f} < {COMBO_EPS} "
                        "entre llmlingua2 y C-RL."
                    ),
                }
            )
        elif (_f(combo, "fact_recall") or 0) > (_f(solo, "fact_recall") or 0) + COMBO_EPS or (
            _f(combo, "digit_recall") or 0
        ) > (_f(solo, "digit_recall") or 0) + COMBO_EPS:
            scenarios.append(
                {
                    "id": "combo-gana",
                    "title": "La combinación supera a la técnica sola",
                    "confidence": "medium",
                    "evidence": "C-RL mejora fact o digit vs llmlingua2 a iso-familia.",
                }
            )

    # Divergencia humano vs gate
    if survivors and hum:
        human_ranked = sorted(
            [r for r in human_rows if r.get("policy_id") in survivors],
            key=lambda r: (
                -(_f(r, "win_rate") or -1),
                -(_f(r, "likert_mean") or -1),
            ),
        )
        gate_best = survivors[0]
        # Mejor survivor por fact+digit
        gate_best = max(
            survivors,
            key=lambda p: (
                (_f(fid[p], "fact_recall") or 0) + (_f(fid[p], "digit_recall") or 0)
            ),
        )
        if human_ranked:
            human_best = str(human_ranked[0].get("policy_id"))
            if human_best != gate_best and (_f(human_ranked[0], "win_rate") is not None):
                scenarios.append(
                    {
                        "id": "divergencia",
                        "title": "Humanos vs métricas automáticas divergen",
                        "confidence": "medium",
                        "evidence": (
                            f"Gate favorece {gate_best}; win_rate favorece {human_best}."
                        ),
                    }
                )

    # Latencia: reduce_ms alto con poco ahorro relativo
    for row in efficiency_rows:
        pid = str(row.get("policy_id") or "")
        if pid in ("identity", ""):
            continue
        red_ms = _f(row, "reduce_ms_mean")
        saved = _f(row, "cost_saved_vs_identity_usd")
        if red_ms is not None and red_ms > 250 and (saved is None or saved <= 0):
            scenarios.append(
                {
                    "id": "latencia",
                    "title": "El overhead de S5 cancela el ahorro",
                    "confidence": "low",
                    "evidence": f"{pid}: reduce_ms≈{red_ms:.0f} sin ahorro de costo.",
                }
            )
            break

    # No comprimir: identity lidera humano y survivors tienen win_rate bajo
    id_hum = hum.get("identity")
    if id_hum and survivors:
        id_wr = _f(id_hum, "win_rate")
        best_surv_wr = max((_f(hum.get(p, {}), "win_rate") or 0) for p in survivors)
        if id_wr is not None and id_wr >= best_surv_wr and id_wr > 0:
            scenarios.append(
                {
                    "id": "no-comprimir",
                    "title": "Comprimir no vale la pena (señal humana)",
                    "confidence": "low",
                    "evidence": (
                        f"identity win_rate={id_wr:.3f} ≥ mejor survivor ({best_surv_wr:.3f})."
                    ),
                }
            )

    # Victoria vs Pareto entre survivors
    if len(survivors) >= 2:
        # Dominancia: mejor fact, mejor digit y mejor reduction
        def better(a: str, b: str) -> bool:
            ra, rb = fid[a], fid[b]
            return (
                (_f(ra, "fact_recall") or 0) >= (_f(rb, "fact_recall") or 0)
                and (_f(ra, "digit_recall") or 0) >= (_f(rb, "digit_recall") or 0)
                and (_f(ra, "reduction") or 0) >= (_f(rb, "reduction") or 0)
                and (
                    (_f(ra, "fact_recall") or 0) > (_f(rb, "fact_recall") or 0)
                    or (_f(ra, "digit_recall") or 0) > (_f(rb, "digit_recall") or 0)
                    or (_f(ra, "reduction") or 0) > (_f(rb, "reduction") or 0)
                )
            )

        dominant = None
        for cand in survivors:
            if all(cand == other or better(cand, other) for other in survivors):
                dominant = cand
                break
        if dominant:
            # Confirmación humana si hay datos
            hum_ok = True
            if hum.get(dominant) and any(_f(hum.get(p, {}), "win_rate") is not None for p in survivors):
                wr_d = _f(hum[dominant], "win_rate") or 0
                wr_max = max(_f(hum.get(p, {}), "win_rate") or 0 for p in survivors)
                hum_ok = wr_d + 1e-9 >= wr_max
            if hum_ok:
                scenarios.append(
                    {
                        "id": "victoria",
                        "title": "Victoria dominante",
                        "confidence": "low",
                        "evidence": f"{dominant} no es dominada en calidad+reducción entre survivors.",
                    }
                )
            else:
                scenarios.append(
                    {
                        "id": "pareto",
                        "title": "Frontera de Pareto (sin único ganador)",
                        "confidence": "high",
                        "evidence": (
                            f"{dominant} domina métricas S5 pero no lidera win_rate humano."
                        ),
                    }
                )
        else:
            scenarios.append(
                {
                    "id": "pareto",
                    "title": "Frontera de Pareto (sin único ganador)",
                    "confidence": "high",
                    "evidence": "Ninguna política survivor domina calidad y reducción a la vez.",
                }
            )
    elif len(survivors) == 1:
        scenarios.append(
            {
                "id": "victoria",
                "title": "Victoria dominante",
                "confidence": "medium",
                "evidence": f"Única política que pasa el hard gate (excl. identity): {survivors[0]}.",
            }
        )
    elif not survivors:
        scenarios.append(
            {
                "id": "no-comprimir",
                "title": "Ninguna compresión pasa el hard gate",
                "confidence": "high",
                "evidence": "Ninguna política freeze (salvo identity) cumple fact≥0.85 y digit≥0.5 con ahorro.",
            }
        )

    # Dedup por id (primera evidencia gana) + texto humano
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for sc in scenarios:
        if sc["id"] in seen:
            continue
        seen.add(sc["id"])
        unique.append(_enrich_scenario(sc))

    ranking = _lexicographic_ranking(survivors, fid, hum, eff, op)
    recommendation = _recommendation(unique, ranking, survivors, fid)

    return {
        "active_scenarios": unique,
        "gate_survivors": survivors,
        "lexicographic_ranking": ranking,
        "recommendation": recommendation,
        "criteria_applied": [
            {
                "order": 1,
                "id": "fidelity_gate",
                "label": "Hard gate de fidelidad",
                "rule": f"fact_recall ≥ {FACT_MIN} y digit_recall ≥ {DIGIT_MIN} (worth_it). Identity es ancla, no candidata.",
            },
            {
                "order": 2,
                "id": "human_blind",
                "label": "Preferencia humana (ciega)",
                "rule": "Entre survivors: maximizar win_rate y luego likert_mean.",
            },
            {
                "order": 3,
                "id": "efficiency",
                "label": "Eficiencia",
                "rule": "Maximizar reduction / cost_saved; luego minimizar answer_from_t0_ms.",
            },
            {
                "order": 4,
                "id": "operability",
                "label": "Operabilidad",
                "rule": "Preferir menor complexity / n_steps / deps auxiliares.",
            },
        ],
    }


def _lexicographic_ranking(
    survivors: list[str],
    fid: dict[str, dict[str, Any]],
    hum: dict[str, dict[str, Any]],
    eff: dict[str, dict[str, Any]],
    op: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    def key(pid: str) -> tuple:
        h = hum.get(pid, {})
        e = eff.get(pid, {})
        o = op.get(pid, {})
        f = fid.get(pid, {})
        return (
            -(_f(h, "win_rate") if _f(h, "win_rate") is not None else -1.0),
            -(_f(h, "likert_mean") if _f(h, "likert_mean") is not None else -1.0),
            -(_f(e, "reduction") or _f(f, "reduction") or 0.0),
            -(_f(e, "cost_saved_vs_identity_usd") or 0.0),
            (_f(e, "answer_from_t0_ms_mean") if _f(e, "answer_from_t0_ms_mean") is not None else 1e12),
            int(o.get("operability_score") or o.get("complexity") or 5),
            -(_f(f, "fact_recall") or 0.0),
            -(_f(f, "digit_recall") or 0.0),
            pid,
        )

    ordered = sorted(survivors, key=key)
    out = []
    for i, pid in enumerate(ordered, start=1):
        out.append(
            {
                "rank": i,
                "policy_id": pid,
                "passes_gate": True,
                "win_rate": _f(hum.get(pid, {}), "win_rate"),
                "likert_mean": _f(hum.get(pid, {}), "likert_mean"),
                "reduction": _f(eff.get(pid, {}), "reduction") or _f(fid.get(pid, {}), "reduction"),
                "operability_score": (op.get(pid) or {}).get("operability_score"),
            }
        )
    return out


def _recommendation(
    scenarios: list[dict[str, Any]],
    ranking: list[dict[str, Any]],
    survivors: list[str],
    fid: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    ids = {s["id"] for s in scenarios}
    primary = ranking[0]["policy_id"] if ranking else None
    lines: list[str] = []

    if "baseline-malo" in ids:
        lines.append(
            "No usar truncate_chars solo como estrategia de producción: falla el piso de dígitos."
        )
    if "extractivo" in ids:
        lines.append(
            "Preferir extractivos (pruning / LLMLingua-2) frente a resumen para trámites con números."
        )
    if "combo-nulo" in ids and "llmlingua2" in survivors:
        lines.append(
            "C-RL empata a LLMLingua-2: preferir la técnica sola por operabilidad (Occam)."
        )
        if primary == "rerank_then_llmlingua2" and "llmlingua2" in survivors:
            primary = "llmlingua2"
    elif "combo-gana" in ids and "rerank_then_llmlingua2" in survivors:
        lines.append("Adoptar rerank → LLMLingua-2 cuando el retrieve sea ruidoso o multi-PDF.")
        primary = primary or "rerank_then_llmlingua2"

    if "pareto" in ids:
        lines.append(
            "No hay un único óptimo: elegir por perfil (calidad vs costo) entre survivors del gate."
        )
    if "victoria" in ids and primary:
        lines.append(f"Candidata principal bajo criterio lexicográfico: {primary}.")
    if "no-comprimir" in ids and not survivors:
        lines.append("Mantener identity / mejorar S4; ninguna política freeze pasa el hard gate.")
        primary = "identity"
    if "divergencia" in ids:
        lines.append(
            "Reportar dual-track: hard gate automático + ranking humano entre survivors (no mezclar columnas)."
        )

    if not lines:
        lines.append(
            "Aplicar orden lexicográfico: gate → humano → eficiencia → operabilidad sobre freeze_six."
        )

    return {
        "primary_policy_id": primary,
        "alternate_policy_ids": [r["policy_id"] for r in ranking[1:3]],
        "lines": lines,
        "scenario_ids": sorted(ids),
    }
