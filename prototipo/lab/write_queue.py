"""Cola de escritura del lab: un worker serializa mutates sin bloquear el compare.

El reveal ciego (`put_blind`) sigue en el hilo HTTP. Persistencia Postgres
(`record_compare_runs`, RAGAS pending) corre en background. Choice espera
la Future de su conversation_id para no perder traces.

Importante: un solo worker FIFO (sin encadenar Future.result dentro del
mismo pool → deadlock).
"""

from __future__ import annotations

import logging
import os
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Callable, Optional

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_EXEC: ThreadPoolExecutor | None = None
_PENDING: dict[str, Future[Any]] = {}


def _env_flag(name: str, default: bool = True) -> bool:
    raw = (os.environ.get(name) or "").strip().lower()
    if not raw:
        return default
    return raw not in {"0", "false", "no", "off"}


def lab_defer_compare_persist() -> bool:
    """Default ON: saca mutate del wall del compare (VPS / carga)."""
    return _env_flag("TESIS_LAB_DEFER_COMPARE_PERSIST", default=True)


def _executor() -> ThreadPoolExecutor:
    global _EXEC
    with _LOCK:
        if _EXEC is None:
            # 1 worker FIFO: orden natural sin Future.result() anidado.
            _EXEC = ThreadPoolExecutor(
                max_workers=1, thread_name_prefix="lab-write"
            )
        return _EXEC


def enqueue_lab_write(
    *,
    key: str,
    fn: Callable[[], Any],
) -> Future[Any]:
    """Encola un write. Mismo key: el worker único preserva el orden de submit."""
    cid = str(key or "").strip() or "_anon"

    def _run() -> Any:
        try:
            return fn()
        except Exception:
            _LOG.exception("lab.write_queue: falló persist key=%s", cid)
            raise

    fut = _executor().submit(_run)
    with _LOCK:
        _PENDING[cid] = fut

    def _clear(_f: Future[Any], *, _cid: str = cid) -> None:
        with _LOCK:
            if _PENDING.get(_cid) is _f:
                _PENDING.pop(_cid, None)

    fut.add_done_callback(_clear)
    return fut


def wait_lab_write(key: Optional[str], *, timeout_s: float = 60.0) -> bool:
    """Espera el write pendiente de esa conversación. True si había algo."""
    cid = str(key or "").strip()
    if not cid:
        return False
    with _LOCK:
        fut = _PENDING.get(cid)
    if fut is None:
        return False
    fut.result(timeout=max(1.0, float(timeout_s)))
    return True


def pending_lab_writes() -> int:
    with _LOCK:
        return len(_PENDING)


def reset_lab_write_queue_for_tests() -> None:
    """Solo tests: drena y recrea el executor."""
    global _EXEC
    with _LOCK:
        futs = list(_PENDING.values())
        _PENDING.clear()
        ex = _EXEC
        _EXEC = None
    for fut in futs:
        try:
            fut.result(timeout=5.0)
        except Exception:
            pass
    if ex is not None:
        ex.shutdown(wait=False, cancel_futures=True)
    time.sleep(0.01)
