"""Paralelismo real de inferencia HF alineado a TESIS_S5_SLOTS_*."""

from __future__ import annotations

import threading
import time

from prototipo.runtime_infer_slots import (
    acquire_infer_slot,
    infer_parallelism,
    reset_infer_semaphores,
)


def test_llmlingua_slots_default_and_env(monkeypatch):
    reset_infer_semaphores()
    monkeypatch.delenv("TESIS_S5_SLOTS_LLMLINGUA", raising=False)
    assert infer_parallelism("llmlingua") == 6
    monkeypatch.setenv("TESIS_S5_SLOTS_LLMLINGUA", "2")
    assert infer_parallelism("llmlingua") == 2


def test_llmlingua_infer_allows_n_parallel(monkeypatch):
    reset_infer_semaphores()
    monkeypatch.setenv("TESIS_S5_SLOTS_LLMLINGUA", "2")
    held = threading.Event()
    both = threading.Event()
    errors: list[BaseException] = []

    def _worker() -> None:
        try:
            with acquire_infer_slot("llmlingua"):
                if held.is_set():
                    both.set()
                else:
                    held.set()
                    both.wait(timeout=1.0)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=_worker)
    t2 = threading.Thread(target=_worker)
    t1.start()
    t2.start()
    assert held.wait(timeout=1.0)
    both.set()
    t1.join(timeout=2.0)
    t2.join(timeout=2.0)
    assert not errors
    assert both.is_set()


def test_infer_worker_gives_distinct_replicas(monkeypatch):
    reset_infer_semaphores()
    monkeypatch.setenv("TESIS_S5_SLOTS_LLMLINGUA", "3")
    from prototipo.runtime_infer_slots import acquire_infer_worker, get_or_create_pool

    def _factory(i: int) -> object:
        return object()

    pool = get_or_create_pool("llmlingua", "test-pool", _factory, size=3)
    assert len(pool.warm_all()) == 3
    seen: list[int] = []
    lock = threading.Lock()
    barrier = threading.Barrier(3)

    def _worker() -> None:
        with acquire_infer_worker("llmlingua", "test-pool", _factory, size=3) as rep:
            with lock:
                seen.append(id(rep))
            barrier.wait(timeout=2.0)

    threads = [threading.Thread(target=_worker) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=3.0)
    assert len(seen) == 3
    assert len(set(seen)) == 3


def test_llmlingua_infer_blocks_above_n(monkeypatch):
    reset_infer_semaphores()
    monkeypatch.setenv("TESIS_S5_SLOTS_LLMLINGUA", "1")
    release_first = threading.Event()
    second_in = threading.Event()

    def _first() -> None:
        with acquire_infer_slot("llmlingua"):
            release_first.wait(timeout=2.0)

    def _second() -> None:
        with acquire_infer_slot("llmlingua"):
            second_in.set()

    t1 = threading.Thread(target=_first)
    t2 = threading.Thread(target=_second)
    t1.start()
    time.sleep(0.05)
    t2.start()
    time.sleep(0.1)
    assert not second_in.is_set()
    release_first.set()
    t2.join(timeout=2.0)
    t1.join(timeout=2.0)
    assert second_in.is_set()
