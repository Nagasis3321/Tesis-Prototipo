"""Cupo global por llamada a Anthropic (Haiku) + helpers de reintento 429.

El semáforo de compare (`TESIS_COMPARE_LLM_INFLIGHT`) cuenta requests HTTP.
Este módulo cuenta cada `messages.create` para no explotar en 3×N ráfagas.
"""

from __future__ import annotations

import logging
import os
import random
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_SEM: threading.BoundedSemaphore | None = None
_SEM_N: int | None = None
_INFLIGHT = 0


def _env_int(name: str, default: int, *, lo: int, hi: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default


def anthropic_max_inflight() -> int:
    """Máx llamadas Anthropic concurrentes (por `llm.complete` / stream)."""
    return _env_int("TESIS_ANTHROPIC_MAX_INFLIGHT", 10, lo=1, hi=32)


def anthropic_max_retries() -> int:
    """Reintentos adicionales ante 429/5xx (además del primer intento)."""
    return _env_int("TESIS_ANTHROPIC_MAX_RETRIES", 5, lo=0, hi=10)


def anthropic_inflight_status() -> dict[str, int]:
    with _LOCK:
        return {
            "anthropic_inflight": int(_INFLIGHT),
            "anthropic_inflight_max": int(_SEM_N or anthropic_max_inflight()),
        }


def reset_anthropic_call_semaphores() -> None:
    """Solo tests."""
    global _SEM, _SEM_N, _INFLIGHT
    with _LOCK:
        _SEM = None
        _SEM_N = None
        _INFLIGHT = 0


def _semaphore() -> threading.BoundedSemaphore:
    global _SEM, _SEM_N
    n = anthropic_max_inflight()
    with _LOCK:
        if _SEM is None or _SEM_N != n:
            _SEM = threading.BoundedSemaphore(n)
            _SEM_N = n
            _LOG.info("anthropic_limits: max_inflight=%s", n)
        return _SEM


@contextmanager
def anthropic_call_slot(*, where: str = "llm.complete") -> Iterator[dict[str, float]]:
    """Adquiere un cupo por llamada HTTP a Anthropic."""
    global _INFLIGHT
    sem = _semaphore()
    t0 = time.perf_counter()
    sem.acquire()
    waited = max(0.0, (time.perf_counter() - t0) * 1000.0)
    if waited >= 50:
        _LOG.info("anthropic_limits: queue_wait_ms=%.0f where=%s", waited, where)
    with _LOCK:
        _INFLIGHT += 1
        inflight = _INFLIGHT
        inflight_max = int(_SEM_N or anthropic_max_inflight())
    meta = {
        "anthropic_queue_wait_ms": waited,
        "anthropic_inflight": float(inflight),
        "anthropic_inflight_max": float(inflight_max),
    }
    try:
        yield meta
    finally:
        with _LOCK:
            _INFLIGHT = max(0, _INFLIGHT - 1)
        sem.release()


def retry_after_seconds(exc: BaseException) -> float | None:
    """Lee Retry-After (segundos) de la excepción Anthropic/httpx si existe."""
    headers = None
    response = getattr(exc, "response", None)
    if response is not None:
        headers = getattr(response, "headers", None)
    if headers is None:
        headers = getattr(exc, "headers", None)
    if not headers:
        return None
    try:
        raw = headers.get("retry-after") or headers.get("Retry-After")
    except Exception:
        raw = None
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except (TypeError, ValueError):
        return None


def retry_backoff_seconds(attempt: int, exc: BaseException | None = None) -> float:
    """Backoff con jitter; respeta Retry-After si viene en el error."""
    if exc is not None:
        ra = retry_after_seconds(exc)
        if ra is not None:
            return min(30.0, ra) + random.uniform(0.0, 0.35)
    base = min(16.0, 0.5 * (2 ** max(0, attempt)))
    return base + random.uniform(0.0, 0.4 * base)


def http_status(exc: BaseException) -> int | None:
    for attr in ("status_code", "status"):
        value = getattr(exc, attr, None)
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                pass
    response = getattr(exc, "response", None)
    if response is not None:
        value = getattr(response, "status_code", None)
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                pass
    text = str(exc)
    for code in (429, 500, 502, 503, 504):
        if str(code) in text:
            return code
    return None


def is_rate_or_server_error(exc: BaseException) -> bool:
    status = http_status(exc)
    if status in {429, 500, 502, 503, 504}:
        return True
    text = str(exc).lower()
    return "rate_limit" in text or "overloaded" in text or "timeout" in text
