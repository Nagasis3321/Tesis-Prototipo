"""Cola de escritura lab: defer sin perder el orden por conversation_id."""

from __future__ import annotations

import threading
import time

from prototipo.lab.write_queue import (
    enqueue_lab_write,
    lab_defer_compare_persist,
    pending_lab_writes,
    reset_lab_write_queue_for_tests,
    wait_lab_write,
)


def setup_function() -> None:
    reset_lab_write_queue_for_tests()


def teardown_function() -> None:
    reset_lab_write_queue_for_tests()


def test_lab_defer_default_on(monkeypatch) -> None:
    monkeypatch.delenv("TESIS_LAB_DEFER_COMPARE_PERSIST", raising=False)
    assert lab_defer_compare_persist() is True
    monkeypatch.setenv("TESIS_LAB_DEFER_COMPARE_PERSIST", "0")
    assert lab_defer_compare_persist() is False


def test_enqueue_and_wait_preserves_order() -> None:
    seen: list[int] = []
    lock = threading.Lock()

    def make_job(n: int):
        def _job() -> int:
            time.sleep(0.05)
            with lock:
                seen.append(n)
            return n

        return _job

    f1 = enqueue_lab_write(key="42", fn=make_job(1))
    f2 = enqueue_lab_write(key="42", fn=make_job(2))
    assert pending_lab_writes() >= 1
    assert wait_lab_write("42", timeout_s=5.0) is True
    assert f1.result(timeout=1) == 1
    assert f2.result(timeout=1) == 2
    assert seen == [1, 2]
    assert pending_lab_writes() == 0
