"""Límite de compares en vuelo (CPU S5 + cuota LLM).

Evita saturar el host cuando N testers disparan compare a la vez.
No cambia salidas S5/S6: solo encola. Medible vía wait en wall_ms.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from contextlib import contextmanager
from typing import Callable, Iterator

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_SEM: threading.BoundedSemaphore | None = None
_MAX: int | None = None
_INFLIGHT = 0


def compare_max_inflight() -> int:
    raw = (os.environ.get("TESIS_COMPARE_MAX_INFLIGHT") or "2").strip()
    try:
        return max(1, min(32, int(raw)))
    except ValueError:
        return 2


def compare_inflight_status() -> dict[str, int]:
    """Cupo actual vs máximo (para metrics_json / ops)."""
    with _LOCK:
        return {
            "compare_inflight": int(_INFLIGHT),
            "compare_inflight_max": int(_MAX or compare_max_inflight()),
        }


def _semaphore() -> threading.BoundedSemaphore:
    global _SEM, _MAX
    n = compare_max_inflight()
    with _LOCK:
        if _SEM is None or _MAX != n:
            _SEM = threading.BoundedSemaphore(n)
            _MAX = n
            _LOG.info("compare_limits: max_inflight=%s", n)
        return _SEM


def begin_compare_slot(*, where: str = "compare") -> tuple[dict[str, float], Callable[[], None]]:
    """Adquiere el cupo YA (antes de StreamingResponse) y devuelve (meta, release)."""
    global _INFLIGHT
    sem = _semaphore()
    t0 = time.perf_counter()
    sem.acquire()
    waited = max(0.0, (time.perf_counter() - t0) * 1000.0)
    if waited >= 50:
        _LOG.info("compare_limits: queue_wait_ms=%.0f where=%s", waited, where)
    with _LOCK:
        _INFLIGHT += 1
        inflight = _INFLIGHT
        inflight_max = int(_MAX or compare_max_inflight())
    meta = {
        "queue_wait_ms": waited,
        "compare_inflight": float(inflight),
        "compare_inflight_max": float(inflight_max),
    }
    released = False

    def release() -> None:
        nonlocal released
        global _INFLIGHT
        if released:
            return
        released = True
        with _LOCK:
            _INFLIGHT = max(0, _INFLIGHT - 1)
        sem.release()

    return meta, release


@contextmanager
def compare_slot(*, where: str = "compare") -> Iterator[dict[str, float]]:
    """Adquiere un slot; `queue_wait_ms` es tiempo esperando el semáforo."""
    meta, release = begin_compare_slot(where=where)
    try:
        yield meta
    finally:
        release()
