"""Barrido periódico de RAGAS: no deja preguntas viejas ni nuevas sin métricas."""

from __future__ import annotations

from fastapi.testclient import TestClient

from prototipo.evaluation.non_human.contract import pending_ragas
from prototipo.evaluation.non_human.persist import build_record, new_run_id
from prototipo.evaluation.non_human.sweeper import (
    reset_ragas_sweeper_for_tests,
    start_ragas_sweeper,
    sweep_interval_s,
    sweep_once,
    sweeper_enabled,
    sweeper_status,
)
from prototipo.http.app import app
from prototipo.lab.service import LabService
from prototipo.lab.store import reset_store


def test_sweeper_disabled_inside_pytest():
    reset_ragas_sweeper_for_tests()
    assert sweeper_enabled() is False
    start_ragas_sweeper()
    status = sweeper_status()
    assert status["enabled"] is False
    assert status["state"] == "skipped"


def test_sweep_interval_clamped_to_five_eight_minutes(monkeypatch):
    monkeypatch.setenv("PROTOTIPO_RAGAS_SWEEP_S", "60")
    assert sweep_interval_s() == 300.0
    monkeypatch.setenv("PROTOTIPO_RAGAS_SWEEP_S", "9999")
    assert sweep_interval_s() == 480.0
    monkeypatch.setenv("PROTOTIPO_RAGAS_SWEEP_S", "360")
    assert sweep_interval_s() == 360.0
    monkeypatch.setenv("PROTOTIPO_RAGAS_SWEEP_S", "0")
    assert sweep_interval_s() == 0.0


def test_sweep_once_fills_old_pending_rows(tmp_path, monkeypatch):
    monkeypatch.setenv("TESIS_DISABLE_LIVE_LLM", "1")
    monkeypatch.setenv("PROTOTIPO_RAGAS_ENGINE", "skip")
    store = reset_store(tmp_path / "ragas_sweep.sqlite")
    lab = LabService(store)
    run_id = new_run_id("SWP")
    for index, tech in enumerate(("identity", "truncate_chars")):
        record = build_record(
            run_id=run_id,
            technique_id=tech,
            order=index,
            question="¿Cómo tramito el DNI?",
            answer="Sacá turno en RENAPER y llevá el DNI anterior.",
            compressed_context="RENAPER exige turno online para tramitar el DNI.",
            ragas=pending_ragas(reason="queued_after_compare"),
        )
        lab.save_ragas_scores([record], conversation_id=9, question=record["question"])

    before = store.ragas_rescore_candidates(run_id=run_id)
    assert len(before) == 2

    result = sweep_once(lab=lab, batch_limit=24)
    assert result.get("updated", 0) >= 2
    assert result.get("remaining_pending") == 0
    rows = store.list_ragas(run_id=run_id)
    assert rows
    assert all(row.get("status") in {"ready", "ready_fallback"} for row in rows)
    assert all(row.get("faithfulness") is not None for row in rows)


def test_sweep_once_scores_traces_without_ragas(tmp_path, monkeypatch):
    monkeypatch.setenv("TESIS_DISABLE_LIVE_LLM", "1")
    monkeypatch.setenv("PROTOTIPO_RAGAS_ENGINE", "skip")
    store = reset_store(tmp_path / "ragas_sweep_traces.sqlite")
    lab = LabService(store)

    def _seed(state: dict) -> dict:
        people = list(state.get("participants") or [])
        people.append(
            {
                "id": "P-SWP",
                "code": "T-SWP",
                "status": "active",
                "first_name": "Ana",
                "last_name": "Paz",
                "email": "ana-sweep@example.com",
                "dni": "40111999",
            }
        )
        traces = list(state.get("traces") or [])
        traces.append(
            {
                "id": "TR-SWP-1",
                "session_id": "S-SWP",
                "participant_id": "P-SWP",
                "query": "¿Dónde renuevo el DNI?",
                "answer": "En un centro de documentación de RENAPER con turno previo.",
                "method_id": "identity",
                "tokens_in": 100,
                "tokens_out": 20,
                "latency_ms": 50,
                "retrieved": 3,
                "eval_kind": "likert",
                "at": "2026-09-01T12:00:00Z",
                "compressed_context": "RENAPER emite y renueva DNI con turno.",
            }
        )
        state["participants"] = people
        state["traces"] = traces
        return state

    store.mutate(_seed)
    # Sin fila lab_ragas_scores, el barrido NO inventa ContentJudge en trazas.
    # Sembrar pending ligado al participante y sweep.
    from prototipo.evaluation.non_human.contract import pending_ragas
    from prototipo.evaluation.non_human.persist import build_record, new_run_id

    run_id = new_run_id("SWP")
    record = build_record(
        run_id=run_id,
        technique_id="identity",
        order=0,
        question="¿Dónde renuevo el DNI?",
        answer="En un centro de documentación de RENAPER con turno previo.",
        compressed_context="RENAPER emite y renueva DNI con turno.",
        ragas=pending_ragas(reason="queued_after_compare"),
    )
    lab.save_ragas_scores(
        [record],
        participant_id="P-SWP",
        conversation_id=1,
        question=record["question"],
    )
    result = sweep_once(lab=lab, batch_limit=24)
    assert int(result.get("updated") or 0) >= 1
    traces_stats = result.get("traces") or {}
    assert traces_stats.get("traces_updated", 0) >= 1
    snap = store.snapshot()
    row = next(t for t in snap["traces"] if t.get("id") == "TR-SWP-1")
    ragas = row.get("ragas") or (row.get("metrics_json") or {}).get("ragas") or {}
    assert ragas.get("status") in {"ready", "ready_fallback"}
    assert ragas.get("faithfulness") is not None
    db_rows = store.list_ragas(limit=50)
    assert db_rows
    assert any(r.get("status") in {"ready", "ready_fallback"} for r in db_rows)


def test_health_exposes_ragas_sweep():
    body = TestClient(app).get("/v1/health").json()
    assert "ragas_sweep" in body
    sweep = body["ragas_sweep"] or {}
    assert sweep.get("state") in {"idle", "skipped", "pending", "running", "error"}
    assert "interval_s" in sweep
    assert "cycles" in sweep
