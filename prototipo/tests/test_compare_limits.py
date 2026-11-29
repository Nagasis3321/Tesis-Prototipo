from prototipo.http.compare_limits import compare_max_inflight, compare_slot


def test_compare_max_inflight_default_and_clamp(monkeypatch):
    monkeypatch.delenv("TESIS_COMPARE_MAX_INFLIGHT", raising=False)
    assert compare_max_inflight() == 2
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "4")
    assert compare_max_inflight() == 4
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "99")
    assert compare_max_inflight() == 32
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "0")
    assert compare_max_inflight() == 1


def test_compare_slot_reports_queue_wait(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_MAX_INFLIGHT", "1")
    with compare_slot(where="unit") as meta:
        assert "queue_wait_ms" in meta
        assert meta["queue_wait_ms"] >= 0.0
