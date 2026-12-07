from prototipo.http.compare_limits import (
    compare_max_inflight,
    compare_s4_max_inflight,
    compare_slot,
    reset_compare_limit_semaphores,
)


def test_compare_max_inflight_default_and_clamp(monkeypatch):
    monkeypatch.delenv("TESIS_COMPARE_MAX_INFLIGHT", raising=False)
    monkeypatch.delenv("TESIS_COMPARE_CPU_INFLIGHT", raising=False)
    assert compare_max_inflight() == 2
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "4")
    assert compare_max_inflight() == 4
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "99")
    assert compare_max_inflight() == 32
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "0")
    assert compare_max_inflight() == 1


def test_compare_s4_max_inflight_default(monkeypatch):
    monkeypatch.delenv("TESIS_COMPARE_S4_INFLIGHT", raising=False)
    monkeypatch.delenv("TESIS_COMPARE_CPU_INFLIGHT", raising=False)
    monkeypatch.delenv("TESIS_COMPARE_MAX_INFLIGHT", raising=False)
    assert compare_s4_max_inflight() == 8


def test_compare_slot_reports_queue_wait(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "1")
    monkeypatch.delenv("TESIS_COMPARE_CPU_INFLIGHT", raising=False)
    reset_compare_limit_semaphores()
    with compare_slot(where="unit") as meta:
        assert "queue_wait_ms" in meta
        assert meta["queue_wait_ms"] >= 0.0
