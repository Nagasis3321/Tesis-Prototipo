"""Single-flight + cupo para rescore RAGAS (evita 429 y trabajo duplicado)."""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from typing import TypeVar

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_INFLIGHT: set[str] = set()
_SEM: threading.BoundedSemaphore | None = None
_SEM_N: int | None = None

T = TypeVar("T")


def _max_judges() -> int:
    raw = (os.environ.get("TESIS_RAGAS_MAX_INFLIGHT") or "3").strip()
    try:
        return max(1, min(8, int(raw)))
    except ValueError:
        return 3


def _semaphore() -> threading.BoundedSemaphore:
    global _SEM, _SEM_N
    n = _max_judges()
    with _LOCK:
        if _SEM is None or _SEM_N != n:
            _SEM = threading.BoundedSemaphore(n)
            _SEM_N = n
            _LOG.info("ragas_singleflight: max_inflight=%s", n)
        return _SEM


def run_once(run_id: str, job: Callable[[], T]) -> tuple[bool, T | None]:
    """Ejecuta `job` si no hay otro en vuelo para el mismo run_id.

    Returns (ran, result). Si ya había vuelo, (False, None).
    """
    key = str(run_id or "").strip()
    if not key:
        return False, None
    with _LOCK:
        if key in _INFLIGHT:
            _LOG.debug("ragas_singleflight: skip duplicate run_id=%s", key)
            return False, None
        _INFLIGHT.add(key)
    sem = _semaphore()
    sem.acquire()
    try:
        return True, job()
    finally:
        sem.release()
        with _LOCK:
            _INFLIGHT.discard(key)
