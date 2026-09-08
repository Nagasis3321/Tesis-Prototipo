"""Campaña S5: métricas puras y runner seed-only. Sin Groq ni S4."""

from prototipo.evaluation.campaign_s5.metrics import fact_recall, query_coverage
from prototipo.evaluation.campaign_s5.run_campaign import run


def test_fact_recall_accepts_numeric_yaml_keywords():
    original = "El horario es de 8 a 14. Arancel $3500."
    assert fact_recall([8, 14, 3500], original, "Horario 8 a 14, arancel 3500") == 1.0


def test_fact_recall_only_counts_keywords_present_in_original():
    original = "Trámite de DNI en RENAPER Posadas. Horario de 8 a 14."
    must_keep = ["dni", "renaper", "pasaporte"]
    good = "DNI en RENAPER. Horario de 8 a 14."
    assert fact_recall(must_keep, original, good) == 1.0
    missing = "Horario de 8 a 14 en Posadas."
    assert fact_recall(must_keep, original, missing) == 0.0
    assert fact_recall(["pasaporte"], original, good) is None


def test_query_coverage_is_one_when_all_terms_survive():
    query = "horario dni renaper"
    compressed = "El horario de DNI en RENAPER es de 8 a 14."
    assert query_coverage(query, compressed) == 1.0
    assert query_coverage(query, "impuesto inmobiliario municipal") < 1.0


def test_run_seed_only_limit_writes_json(tmp_path):
    payload = run(limit=2, seed_only=True, out_dir=tmp_path)
    out = tmp_path / "campaign_latest.json"
    assert out.is_file()
    assert payload["n_questions"] == 2
    assert payload["n_policies"] >= 17
    assert payload["retrieval_mode"] == "seed"
    assert payload["per_item"]
    assert payload["per_policy"]
    assert {row["id"] for row in payload["suggested_six"]} >= {"identity", "truncate_chars"}
    assert len(payload["suggested_six"]) == 6
    first = payload["per_item"][0]
    assert first["source"] == "seed"
    assert "preview" in first
    assert "validity" in first
    assert "reduction" in first
    assert "retrieve_ms" in first
    assert "reduce_ms" in first
    assert "reduce_done_from_t0_ms" in first
    assert "llm_ms" in first
    assert "answer_from_t0_ms" in first
    assert first["answer_from_t0_ms"] >= first["reduce_done_from_t0_ms"]
    assert "cost_claude_usd" in first
    assert "tokens_received" in first
    assert "tokens_cut" in first
    assert "processing_speed_tok_s" in first or first.get("reduce_ms") == 0
    assert "worth_it" in first
    assert payload.get("conclusions")
    agg = payload["per_policy"][0]
    assert "mean_reduce_ms" in agg
    assert "mean_llm_ms" in agg
    assert "mean_cost_claude_usd" in agg
    assert "mean_tokens_received" in agg
    assert "worth_compressing_share" in agg
