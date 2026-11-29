"""Tests del plan mejora VPS (integridad + métricas + cupo)."""

from __future__ import annotations

from prototipo.data.s5_metrics import from_reduced, pick_metrics
from prototipo.http.compare_limits import begin_compare_slot, compare_max_inflight
from prototipo.orchestration.orchestrator import is_heavy_s5_technique


def test_heavy_includes_summarization():
    assert is_heavy_s5_technique("rerank_then_summarization")


def test_s5_from_cache_in_from_reduced():
    class _R:
        tokens_in = 100
        tokens_out = 40
        latency_ms = 0
        ratio = 0.4
        params = {"s5_from_cache": True, "s5_reduce_ms_orig": 850}

    metrics = from_reduced(_R(), retrieve_ms=10, llm_ms=20, wall_ms=30)
    assert metrics["s5_from_cache"] is True
    assert metrics["reduce_ms_orig"] == 850
    assert metrics["reduce_ms"] == 0


def test_pick_metrics_flags():
    out = pick_metrics(
        {
            "queue_wait_ms": 12,
            "heavy_wait_ms": 34,
            "s4_from_cache": True,
            "s5_from_cache": False,
            "llm_fallback": False,
        }
    )
    assert out["queue_wait_ms"] == 12
    assert out["heavy_wait_ms"] == 34
    assert out["s4_from_cache"] is True
    assert out["s5_from_cache"] is False


def test_apply_ragas_update_does_not_overwrite_ready(tmp_path, monkeypatch):
    monkeypatch.setenv("TESIS_DATABASE_URL", f"sqlite:///{tmp_path / 'lab.db'}")
    from prototipo.data.db.engine import make_engine, make_session_factory
    from prototipo.data.db.migrate import ensure_columns
    from prototipo.data.db.models import Base, LabRagasScore
    from prototipo.data.db.ragas_repo import apply_ragas_update

    engine = make_engine(f"sqlite:///{tmp_path / 'lab.db'}")
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        session.add(
            LabRagasScore(
                score_id="s1",
                run_id="r1",
                technique_id="identity",
                question="q",
                answer="a",
                status="ready",
                source="es2024ragas",
                faithfulness=0.9,
            )
        )
        session.commit()
        out = apply_ragas_update(
            session,
            "s1",
            {
                "status": "ready_fallback",
                "source": "content_reference_free",
                "faithfulness": 0.1,
            },
        )
        session.commit()
        assert out is not None
        assert out["status"] == "ready"
        assert float(out["faithfulness"]) == 0.9


def test_begin_compare_slot_release(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "1")
    assert compare_max_inflight() == 1
    meta, release = begin_compare_slot(where="unit")
    assert meta["queue_wait_ms"] >= 0
    release()
    release()  # idempotent
