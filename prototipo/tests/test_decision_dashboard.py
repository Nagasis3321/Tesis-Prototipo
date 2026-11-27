"""Decisión lexicográfica: campaña S5 + method_stats → 5 ventanas."""

from __future__ import annotations

from prototipo.evaluation.decision import build_decision_dashboard
from prototipo.evaluation.decision.scenarios import classify_scenarios


def test_build_decision_dashboard_has_five_windows():
    payload = build_decision_dashboard(method_stats=[])
    assert payload["schema"] == "tesis.decision.v1"
    windows = payload["windows"]
    assert set(windows) == {"fidelity", "human", "efficiency", "operability", "synthesis"}
    assert len(windows["fidelity"]["rows"]) == 6
    assert payload["thresholds"]["fact_recall_min"] == 0.85
    assert payload["thresholds"]["digit_recall_min"] == 0.5
    # Campaña versionada debe alimentar fact/digit de freeze.
    by_id = {r["policy_id"]: r for r in windows["fidelity"]["rows"]}
    assert by_id["identity"]["fact_recall"] == 1.0
    assert by_id["identity"]["gate_anchor"] is True
    assert by_id["identity"]["passes_gate"] is False
    assert by_id["llmlingua2"]["keeps_digits"] is True
    assert by_id["truncate_chars"]["keeps_digits"] is False
    assert by_id["truncate_chars"]["passes_gate"] is False
    synth = windows["synthesis"]
    assert "active_scenarios" in synth
    assert "recommendation" in synth
    assert any(s["id"] == "baseline-malo" for s in synth["active_scenarios"])


def test_decision_merges_lab_human_stats():
    stats = [
        {
            "method_id": "llmlingua2",
            "n_responses": 10,
            "n_likert": 8,
            "n_compare": 5,
            "n_selections": 3,
            "win_rate": 0.4,
            "likert_mean": 4.1,
            "likert_utilidad_mean": 4.0,
            "likert_completitud_mean": 3.9,
            "reduce_ms_mean": 120.0,
            "answer_from_t0_ms_mean": 1800.0,
            "tokens_received_mean": 2000.0,
            "tokens_reduced_to_mean": 400.0,
            "tokens_cut_mean": 1600.0,
            "cost_claude_usd_mean": 0.002,
            "cost_saved_vs_identity_usd": 0.005,
            "latency_mean": 1900,
        },
        {
            "method_id": "identity",
            "n_responses": 10,
            "n_likert": 8,
            "n_compare": 5,
            "n_selections": 2,
            "win_rate": 0.25,
            "likert_mean": 4.5,
            "cost_claude_usd_mean": 0.007,
            "reduce_ms_mean": 0.0,
            "answer_from_t0_ms_mean": 2500.0,
        },
    ]
    payload = build_decision_dashboard(method_stats=stats)
    human = {r["policy_id"]: r for r in payload["windows"]["human"]["rows"]}
    assert human["llmlingua2"]["win_rate"] == 0.4
    assert human["llmlingua2"]["data_available"] is True
    eff = {r["policy_id"]: r for r in payload["windows"]["efficiency"]["rows"]}
    assert eff["llmlingua2"]["reduce_ms_mean"] == 120.0
    op = {r["policy_id"]: r for r in payload["windows"]["operability"]["rows"]}
    assert op["identity"]["n_steps"] == 1
    assert op["rerank_then_llmlingua2"]["n_steps"] == 2


def test_combo_nulo_scenario_from_campaign_parity():
    # Misma señal que results_summary: Lingua ≈ C-RL
    fidelity = [
        {
            "policy_id": "identity",
            "fact_recall": 1.0,
            "digit_recall": 1.0,
            "reduction": 0.0,
            "passes_gate": False,
        },
        {
            "policy_id": "llmlingua2",
            "fact_recall": 0.897,
            "digit_recall": 1.0,
            "reduction": 0.81,
            "passes_gate": True,
        },
        {
            "policy_id": "rerank_then_llmlingua2",
            "fact_recall": 0.897,
            "digit_recall": 1.0,
            "reduction": 0.81,
            "passes_gate": True,
        },
        {
            "policy_id": "truncate_chars",
            "fact_recall": 0.805,
            "digit_recall": 0.216,
            "reduction": 0.858,
            "passes_gate": False,
        },
        {
            "policy_id": "pruning",
            "fact_recall": 0.954,
            "digit_recall": 1.0,
            "reduction": 0.519,
            "passes_gate": True,
        },
        {
            "policy_id": "rerank_then_summarization",
            "fact_recall": 0.851,
            "digit_recall": 0.405,
            "reduction": 0.871,
            "passes_gate": False,
        },
    ]
    out = classify_scenarios(
        fidelity_rows=fidelity,
        human_rows=[{"policy_id": p["policy_id"]} for p in fidelity],
        efficiency_rows=[{"policy_id": p["policy_id"], "reduction": p["reduction"]} for p in fidelity],
        operability_rows=[
            {"policy_id": p["policy_id"], "operability_score": 2, "complexity": 2} for p in fidelity
        ],
    )
    by_id = {s["id"]: s for s in out["active_scenarios"]}
    assert "baseline-malo" in by_id
    assert "extractivo" in by_id
    assert "combo-nulo" in by_id
    assert "pareto" in by_id or "victoria" in by_id
    assert by_id["baseline-malo"].get("why_plain")
    assert by_id["baseline-malo"].get("rule_plain")
    assert by_id["baseline-malo"].get("implication")
