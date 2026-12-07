"""Admisión compare: cola llena → COMPARE_BUSY; métricas diferibles bajo carga."""

from __future__ import annotations

import threading

import pytest

from prototipo.http import compare_limits as cl


@pytest.fixture(autouse=True)
def _reset_compare_limits(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_CPU_INFLIGHT", "1")
    monkeypatch.setenv("TESIS_COMPARE_S4_INFLIGHT", "1")
    monkeypatch.setenv("TESIS_COMPARE_ADMIT_QUEUE", "0")
    monkeypatch.delenv("TESIS_COMPARE_MAX_INFLIGHT", raising=False)
    cl.reset_compare_limit_semaphores()
    yield
    cl.reset_compare_limit_semaphores()


def test_admit_rejects_when_full_and_queue_zero():
    meta, release = cl.begin_compare_cpu_slot(where="t1")
    assert meta["compare_cpu_inflight"] == 1.0
    with pytest.raises(cl.CompareAdmitRejected):
        cl.begin_compare_cpu_slot(where="t2")
    release()
    meta2, release2 = cl.begin_compare_cpu_slot(where="t3")
    assert meta2["queue_wait_ms"] >= 0
    release2()


def test_s4_admit_rejects_independently_of_cpu():
    s4_meta, release_s4 = cl.begin_compare_s4_slot(where="s4a")
    assert s4_meta["compare_s4_inflight"] == 1.0
    with pytest.raises(cl.CompareAdmitRejected):
        cl.begin_compare_s4_slot(where="s4b")
    # CPU libre aunque S4 esté lleno.
    cpu_meta, release_cpu = cl.begin_compare_cpu_slot(where="cpu")
    assert cpu_meta["compare_cpu_inflight"] == 1.0
    release_cpu()
    release_s4()


def test_s5_transition_waits_without_reject(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_CPU_INFLIGHT", "1")
    monkeypatch.setenv("TESIS_COMPARE_S4_INFLIGHT", "2")
    cl.reset_compare_limit_semaphores()

    _s4a, rel_s4a = cl.begin_compare_s4_slot(where="a")
    _s4b, rel_s4b = cl.begin_compare_s4_slot(where="b")
    cpu_holder, rel_cpu = cl.begin_compare_cpu_slot(where="holder")
    assert cpu_holder["compare_cpu_inflight"] == 1.0

    acquired = threading.Event()
    errors: list[BaseException] = []

    def waiter() -> None:
        try:
            _meta, rel = cl.begin_compare_cpu_slot(
                where="transition", reject_when_full=False
            )
            acquired.set()
            rel()
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t = threading.Thread(target=waiter, daemon=True)
    t.start()
    for _ in range(50):
        if int(cl.compare_inflight_status().get("compare_cpu_waiting") or 0) >= 1:
            break
        threading.Event().wait(0.05)
    assert int(cl.compare_inflight_status().get("compare_cpu_waiting") or 0) >= 1
    rel_cpu()
    assert acquired.wait(2.0)
    t.join(timeout=2.0)
    assert not errors
    rel_s4a()
    rel_s4b()


def test_admit_queue_allows_one_waiter(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_ADMIT_QUEUE", "1")
    cl.reset_compare_limit_semaphores()

    meta, release = cl.begin_compare_cpu_slot(where="holder")
    started = threading.Event()
    acquired = threading.Event()
    errors: list[BaseException] = []

    def waiter() -> None:
        try:
            started.set()
            _meta, rel = cl.begin_compare_cpu_slot(where="waiter")
            acquired.set()
            rel()
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t = threading.Thread(target=waiter, daemon=True)
    t.start()
    assert started.wait(2.0)
    # Esperar a que el waiter reserve ticket en la cola.
    for _ in range(50):
        st = cl.compare_inflight_status()
        if int(st.get("compare_cpu_waiting") or 0) >= 1:
            break
        threading.Event().wait(0.05)
    assert int(cl.compare_inflight_status().get("compare_cpu_waiting") or 0) >= 1
    # Con queue=1 el waiter está bloqueado; un tercero debe rechazarse.
    with pytest.raises(cl.CompareAdmitRejected):
        cl.begin_compare_cpu_slot(where="overflow")
    release()
    assert acquired.wait(2.0)
    t.join(timeout=2.0)
    assert not errors


def test_metrics_defer_when_cpu_half_full(monkeypatch):
    monkeypatch.setenv("TESIS_COMPARE_CPU_INFLIGHT", "2")
    monkeypatch.setenv("TESIS_COMPARE_S4_INFLIGHT", "8")
    cl.reset_compare_limit_semaphores()
    assert cl.metrics_defer_recommended() is False
    _m1, r1 = cl.begin_compare_cpu_slot(where="a")
    assert cl.metrics_defer_recommended() is True  # 1/2 → ≥50%
    r1()
    assert cl.metrics_defer_recommended() is False


def test_compare_s4_default_above_cpu(monkeypatch):
    monkeypatch.delenv("TESIS_COMPARE_S4_INFLIGHT", raising=False)
    monkeypatch.setenv("TESIS_COMPARE_CPU_INFLIGHT", "2")
    assert cl.compare_s4_max_inflight() == 8
    monkeypatch.setenv("TESIS_COMPARE_S4_INFLIGHT", "16")
    assert cl.compare_s4_max_inflight() == 16
