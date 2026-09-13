"""Fórmulas e instancias de investigación P1/P2/P3 (sin HTTP)."""

from __future__ import annotations

from prototipo.core.context import CandidateSet, Chunk
from prototipo.evaluation.cost_model import PROVIDERS
from prototipo.evaluation.research.formulas import (
    compression_rate_pct,
    delta_cost_usd,
    overhead_pct,
    semantic_retention_index,
    spearman_rho,
    t_total_ms,
)
from prototipo.evaluation.research.instance import (
    derive_instance_metrics,
    lookup_gold_answer,
    retrieved_texts,
)
from prototipo.lab.seed import GOLD
from prototipo.lab.store import reset_store


def test_compression_rate_identity_and_half():
    assert compression_rate_pct(100, 100) == 0.0
    assert compression_rate_pct(100, 50) == 50.0
    assert compression_rate_pct(0, 10) is None
    assert compression_rate_pct(None, 10) is None


def test_overhead_pct():
    assert overhead_pct(20, 100) == 20.0
    assert overhead_pct(10, 0) is None
    assert abs(overhead_pct(5, 45) - (5 / 45 * 100)) < 1e-9


def test_irs_identity_and_zero():
    assert semantic_retention_index(0.9, 0.9) == 1.0
    assert semantic_retention_index(0.45, 0.9) == 0.5
    assert semantic_retention_index(0.9, 0) is None
    assert semantic_retention_index(0.9, None) is None


def test_delta_cost_positive_when_input_compressed():
    pin = float(PROVIDERS["claude_sonnet"]["usd_per_m_input"])
    pout = float(PROVIDERS["claude_sonnet"]["usd_per_m_output"])
    delta = delta_cost_usd(
        tokens_base=1000,
        tokens_comp=400,
        tokens_out=100,
        usd_per_m_in=pin,
        usd_per_m_out=pout,
    )
    assert delta is not None
    assert delta > 0


def test_spearman_perfect_inverted_and_min_n():
    assert spearman_rho([1, 2, 3], [1, 2, 3]) == 1.0
    assert spearman_rho([1, 2, 3], [3, 2, 1]) == -1.0
    assert spearman_rho([1], [1]) is None
    assert spearman_rho([1, 2], [1, 2]) == 1.0
    assert spearman_rho([1, 2], [2, 1]) == -1.0


def test_derive_instance_metrics_fills_cr_and_t_total():
    record = {
        "tokens_pre": 100,
        "tokens_post": 50,
        "t_comp_ms": 10,
        "t_inf_ms": 40,
        "tokens_out": 20,
        "faithfulness": 0.8,
    }
    out = derive_instance_metrics(record)
    assert out["cr_pct"] == 50.0
    assert out["t_total_ms"] == t_total_ms(10, 40) == 50
    assert out["oh_pct"] == 20.0
    assert out["faithfulness"] == 0.8
    assert out["remaining_ratio"] == 0.5


def test_retrieved_texts_accepts_shapes():
    chunks = [Chunk(id="1", text="alpha"), Chunk(id="2", text="beta")]
    assert retrieved_texts(CandidateSet(chunks=chunks)) == ["alpha", "beta"]
    assert retrieved_texts(chunks) == ["alpha", "beta"]
    assert retrieved_texts([{"text": "gamma"}]) == ["gamma"]
    assert retrieved_texts(["delta"]) == ["delta"]


def test_lookup_gold_answer_finds_g01():
    found = lookup_gold_answer("¿Cómo tramito el DNI en RENAPER?", GOLD)
    assert found
    assert "RENAPER" in found
    assert found == GOLD[0]["gold_answer"]
    by_id = lookup_gold_answer("G01", GOLD)
    assert by_id == GOLD[0]["gold_answer"]


def test_persist_retrieved_context_and_gold_via_upsert(tmp_path):
    store = reset_store(tmp_path / "research.sqlite")
    gold = GOLD[0]["gold_answer"]
    saved = store.upsert_ragas_scores(
        [
            {
                "run_id": "run-research-1",
                "technique_id": "truncate_chars",
                "question": GOLD[0]["prompt"],
                "answer": "Sacá turno en RENAPER.",
                "compressed_context": "ctx comprimido",
                "retrieved_context": ["chunk A RENAPER", "chunk B turno"],
                "gold_answer": gold,
                "tokens_pre": 100,
                "tokens_post": 50,
                "t_comp_ms": 12,
                "t_inf_ms": 38,
                "tokens_out": 20,
                "status": "ready",
                "faithfulness": 0.8,
                "answer_relevancy": 0.7,
                "context_precision": 0.6,
            }
        ]
    )
    assert saved == 1
    rows = store.list_ragas(run_id="run-research-1")
    assert len(rows) == 1
    row = rows[0]
    assert row["retrieved_context"] == ["chunk A RENAPER", "chunk B turno"]
    assert row["gold_answer"] == gold
    assert row["cr_pct"] == 50.0
    assert row["t_total_ms"] == 50
    assert row["oh_pct"] == 24.0


def test_p1_irs_pairs_identity_same_query_hash(tmp_path):
    store = reset_store(tmp_path / "research-p1.sqlite")
    q = GOLD[0]["prompt"]
    store.upsert_ragas_scores(
        [
            {
                "run_id": "run-p1",
                "technique_id": "identity",
                "question": q,
                "answer": "id",
                "compressed_context": "full",
                "tokens_pre": 100,
                "tokens_post": 100,
                "t_comp_ms": 1,
                "t_inf_ms": 40,
                "tokens_out": 20,
                "status": "ready",
                "faithfulness": 0.9,
                "answer_relevancy": 0.8,
                "context_precision": 0.7,
            },
            {
                "run_id": "run-p1",
                "technique_id": "truncate_chars",
                "question": q,
                "answer": "tr",
                "compressed_context": "short",
                "tokens_pre": 100,
                "tokens_post": 50,
                "t_comp_ms": 8,
                "t_inf_ms": 30,
                "tokens_out": 20,
                "status": "ready",
                "faithfulness": 0.9,
                "answer_relevancy": 0.7,
                "context_precision": 0.6,
            },
        ]
    )
    payload = store.research_p1()
    by_tech = {row["technique_id"]: row for row in payload["by_technique"]}
    assert by_tech["truncate_chars"]["mean_irs"] == 1.0
    point = next(p for p in payload["points"] if p["technique_id"] == "truncate_chars")
    assert point["irs"] == 1.0
    assert point["cr_pct"] == 50.0
    assert payload["identity_baseline"]["n"] >= 1


def test_p2_table_includes_identity_baseline(tmp_path):
    store = reset_store(tmp_path / "research-p2.sqlite")
    q = GOLD[0]["prompt"]
    store.upsert_ragas_scores(
        [
            {
                "run_id": "run-p2",
                "technique_id": "identity",
                "question": q,
                "answer": "id",
                "compressed_context": "full",
                "tokens_pre": 200,
                "tokens_post": 200,
                "t_comp_ms": 2,
                "t_inf_ms": 80,
                "tokens_out": 30,
                "status": "pending",
            },
            {
                "run_id": "run-p2",
                "technique_id": "llmlingua2",
                "question": q,
                "answer": "comp",
                "compressed_context": "short",
                "tokens_pre": 200,
                "tokens_post": 80,
                "t_comp_ms": 20,
                "t_inf_ms": 50,
                "tokens_out": 30,
                "status": "pending",
            },
        ]
    )
    table = store.research_p2()
    assert table["identity_id"] == "identity"
    pipelines = {row["pipeline"]: row for row in table["rows"]}
    assert "identity" in pipelines
    assert pipelines["identity"]["cr_pct"] == 0.0
    assert pipelines["identity"]["delta_c_usd"] == 0.0
    assert pipelines["identity"]["delta_t_neto_s"] == 0.0
    assert pipelines["identity"]["n"] >= 1
    assert "llmlingua2" in pipelines
