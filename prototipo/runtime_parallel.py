"""Paralelismo del proceso API: hilos anyio + pool S4 compartido.

Un solo worker uvicorn; la concurrencia real es threadpool (compares sync).
Subimos el límite anyio y reutilizamos un executor S4 para BM25∥FAISS /
historial sin crear pools por request.
"""

from __future__ import annotations

import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

_LOG = logging.getLogger(__name__)
_S4_POOL: ThreadPoolExecutor | None = None
_S4_LOCK = threading.Lock()
_ANYIO_APPLIED = False


def _env_int(name: str, default: int, *, lo: int, hi: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default


def anyio_thread_limit() -> int:
    """Hilos del threadpool anyio/Starlette para endpoints sync."""
    return _env_int("TESIS_ANYIO_THREADS", 64, lo=16, hi=256)


def s4_executor_workers() -> int:
    """Workers del pool compartido de retrieve (lex∥vec, historial)."""
    return _env_int("TESIS_S4_EXECUTOR_WORKERS", 8, lo=2, hi=32)


def apply_anyio_thread_limit() -> int:
    """Idempotente. Llamar en lifespan del API."""
    global _ANYIO_APPLIED
    n = anyio_thread_limit()
    if _ANYIO_APPLIED:
        return n
    try:
        import anyio

        limiter = anyio.to_thread.current_default_thread_limiter()
        limiter.total_tokens = n
        _ANYIO_APPLIED = True
        _LOG.info("runtime_parallel: anyio thread limiter=%s", n)
    except Exception as exc:
        _LOG.warning("runtime_parallel: no se pudo fijar anyio threads: %s", exc)
    return n


def s4_executor() -> ThreadPoolExecutor:
    """Pool de proceso para trabajo S4 (reutilizado)."""
    global _S4_POOL
    with _S4_LOCK:
        if _S4_POOL is None:
            workers = s4_executor_workers()
            _S4_POOL = ThreadPoolExecutor(
                max_workers=workers, thread_name_prefix="s4-pool"
            )
            _LOG.info("runtime_parallel: S4 executor workers=%s", workers)
        return _S4_POOL


def reset_s4_executor_for_tests() -> None:
    global _S4_POOL
    with _S4_LOCK:
        pool = _S4_POOL
        _S4_POOL = None
    if pool is not None:
        pool.shutdown(wait=False, cancel_futures=True)
