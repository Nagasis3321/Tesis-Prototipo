"""Ops telemetry + calidad S4 en metrics_json / export."""

from __future__ import annotations

from prototipo.core.context import Chunk
from prototipo.data.ops_metrics import capture_ops_bundle, merge_ops_into_run, pick_ops_flat
from prototipo.data.ragas_metrics import build_metrics_json
from prototipo.data.s4_quality import attach_rrf_to_chunks, summarize_s4_quality
from prototipo.evaluation.cost_model import cost_usd


def test_s4_quality_uses_rrf_and_gap():
    chunks = [
        Chunk(id="a", text="uno", score=0.0, metadata={"rrf_score": 0.04, "lex_rank": 1, "vec_rank": 2, "category_norm": "cat"}),
        Chunk(id="b", text="dos", score=0.0, metadata={"rrf_score": 0.03, "lex_rank": 3, "vec_rank": 1, "category_norm": "cat"}),
        Chunk(id="c", text="tres", score=0.0, metadata={"rrf_score": 0.01, "lex_rank": 5, "category_norm": "otra"}),
    ]
    summary = summarize_s4_quality(chunks)
    assert summary["n"] == 3
    assert summary["score_max"] == 0.04
    assert summary["score_gap_12"] == 0.01
    assert summary["n_categories"] == 2
    assert summary["has_rrf"] is True
    assert summary["chunks"][0]["lex_rank"] == 1


def test_attach_rrf_overwrites_zero_score():
    chunks = [Chunk(id="x", text="t", score=0.0, metadata={})]
    details = [{"chunk_id": "x", "rrf_score": 0.0123, "lex_rank": 2, "vec_rank": 4, "lex_score": 9.1, "vec_score": 0.4}]
    out = attach_rrf_to_chunks(chunks, details)
    assert out[0].score == 0.0123
    assert out[0].metadata["lex_score"] == 9.1


def test_build_metrics_json_keeps_ops_and_s4():
    run = {
        "retrieve_ms": 10,
        "reduce_ms": 20,
        "ttft_ms": 400,
        "host_cpu_pct": 33.5,
        "compare_inflight": 2,
        "compare_inflight_max": 4,
        "s4_quality": {"n": 3, "score_max": 0.05},
        "human_ragas": {"human_faithfulness": 4, "scale": "likert_1_5"},
    }
    out = build_metrics_json(run)
    assert out is not None
    assert out["ttft_ms"] == 400
    assert out["host_cpu_pct"] == 33.5
    assert out["compare_inflight"] == 2
    assert out["s4_quality"]["score_max"] == 0.05
    assert out["human_ragas"]["human_faithfulness"] == 4


def test_cost_usd_includes_cache_tokens():
    priced = cost_usd(
        1000,
        100,
        provider="claude_haiku",
        cache_creation_input_tokens=2000,
        cache_read_input_tokens=5000,
    )
    assert priced["usd_cache_write"] > 0
    assert priced["usd_cache_read"] > 0
    assert priced["usd_total"] > priced["usd_prompt"] + priced["usd_completion"] - 1e-12


def test_merge_ops_into_run_and_pick():
    run: dict = {"technique_id": "identity"}
    merge_ops_into_run(run, capture_ops_bundle(client_rtt_ms=120, dwell_ms=3500))
    flat = pick_ops_flat(run)
    assert flat.get("client_rtt_ms") == 120
    assert flat.get("dwell_ms") == 3500
    assert "ops" in run
