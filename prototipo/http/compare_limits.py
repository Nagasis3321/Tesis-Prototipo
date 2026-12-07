"""Límite de compares: cupo S4 (retrieve) vs cupo CPU/S5 vs cupo LLM.

Flujo canónico:
  admit S4 → retrieve → admit S5 (CPU) → liberar S4 → comprimir →
  liberar S5 → admit LLM → Haiku/SSE.

S4 alto alimenta candidatos; S5 más chico evita saturar torch en pesados.
Compat: `TESIS_COMPARE_MAX_INFLIGHT` / `TESIS_COMPARE_CPU_INFLIGHT` = cupo S5.
`TESIS_COMPARE_S4_INFLIGHT` = cupo retrieve (default ≥ CPU).

Admisión (COMPARE_BUSY): cola llena en S4 o en CPU/S5 cuando `reject_when_full`.
La transición post-retrieve usa CPU sin reject: el cupo S4 ya hace backpressure.
"""

from __future__ import annotations

import contextvars
import logging
import os
import threading
import time
from contextlib import contextmanager
from typing import Callable, Iterator

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
# Callback del compare actual para liberar COMPARE_CPU durante wait Redis remoto.
_CPU_RELEASE_FOR_REMOTE: contextvars.ContextVar[Callable[[], None] | None] = (
    contextvars.ContextVar("tesis_cpu_release_for_remote", default=None)
)

_S4_SEM: threading.BoundedSemaphore | None = None
_S4_MAX: int | None = None
_S4_INFLIGHT = 0
_S4_WAITING = 0

_CPU_SEM: threading.BoundedSemaphore | None = None
_CPU_MAX: int | None = None
_CPU_INFLIGHT = 0
_CPU_WAITING = 0

_LLM_SEM: threading.BoundedSemaphore | None = None
_LLM_MAX: int | None = None
_LLM_INFLIGHT = 0


class CompareAdmitRejected(Exception):
    """Cola de admisión compare llena; el cliente debe reintentar más tarde."""


def _env_int(name: str, default: int, *, lo: int, hi: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default


def compare_cpu_max_inflight() -> int:
    """Cupos concurrentes en fase S5 (compresión). Alias histórico CPU."""
    if (os.environ.get("TESIS_COMPARE_CPU_INFLIGHT") or "").strip():
        return _env_int("TESIS_COMPARE_CPU_INFLIGHT", 2, lo=1, hi=32)
    return _env_int("TESIS_COMPARE_MAX_INFLIGHT", 2, lo=1, hi=32)


def compare_s4_max_inflight() -> int:
    """Cupos concurrentes en retrieve S4 (y espera de cupo S5).

    Default: max(8, cupo CPU) para que S4 pueda adelantar trabajo frente a S5.
    """
    if (os.environ.get("TESIS_COMPARE_S4_INFLIGHT") or "").strip():
        return _env_int("TESIS_COMPARE_S4_INFLIGHT", 8, lo=1, hi=32)
    return max(8, compare_cpu_max_inflight())


def compare_admit_queue() -> int:
    """Cuántos compares pueden esperar un cupo (S4 o CPU) antes de rechazar.

    0 = si no hay cupo libre, rechazo inmediato (sin cola de espera).
    """
    return _env_int("TESIS_COMPARE_ADMIT_QUEUE", 0, lo=0, hi=32)


def compare_llm_max_inflight() -> int:
    """Cupos concurrentes en fase Haiku/SSE (no retiene CPU)."""
    return _env_int("TESIS_COMPARE_LLM_INFLIGHT", 12, lo=1, hi=64)


def compare_max_inflight() -> int:
    """Alias histórico = cupo S5/CPU."""
    return compare_cpu_max_inflight()


def compare_retry_after_seconds() -> int:
    """Hint Retry-After cuando se rechaza por cola llena."""
    return _env_int("TESIS_COMPARE_RETRY_AFTER_S", 120, lo=30, hi=900)


def compare_inflight_status() -> dict[str, int]:
    """Cupo actual vs máximo (para metrics_json / ops)."""
    with _LOCK:
        return {
            "compare_inflight": int(_CPU_INFLIGHT),
            "compare_inflight_max": int(_CPU_MAX or compare_cpu_max_inflight()),
            "compare_s4_inflight": int(_S4_INFLIGHT),
            "compare_s4_inflight_max": int(_S4_MAX or compare_s4_max_inflight()),
            "compare_s4_waiting": int(_S4_WAITING),
            "compare_cpu_inflight": int(_CPU_INFLIGHT),
            "compare_cpu_inflight_max": int(_CPU_MAX or compare_cpu_max_inflight()),
            "compare_cpu_waiting": int(_CPU_WAITING),
            "compare_admit_queue_max": int(compare_admit_queue()),
            "compare_llm_inflight": int(_LLM_INFLIGHT),
            "compare_llm_inflight_max": int(_LLM_MAX or compare_llm_max_inflight()),
        }


def metrics_defer_recommended() -> bool:
    """True si conviene postergar RAGAS/métricas y dejar CPU/LLM al path de respuesta.

    Umbral: ≥50% cupo S4 u CPU, alguien esperando admisión, o cupo LLM ≥75%.
    """
    st = compare_inflight_status()
    s4 = int(st.get("compare_s4_inflight") or 0)
    s4_max = max(1, int(st.get("compare_s4_inflight_max") or 1))
    s4_waiting = int(st.get("compare_s4_waiting") or 0)
    cpu = int(st.get("compare_cpu_inflight") or 0)
    cpu_max = max(1, int(st.get("compare_cpu_inflight_max") or 1))
    waiting = int(st.get("compare_cpu_waiting") or 0)
    llm = int(st.get("compare_llm_inflight") or 0)
    llm_max = max(1, int(st.get("compare_llm_inflight_max") or 1))
    if waiting > 0 or s4_waiting > 0:
        return True
    if s4 * 2 >= s4_max:
        return True
    if cpu * 2 >= cpu_max:
        return True
    if llm * 4 >= llm_max * 3:
        return True
    return False


def _s4_semaphore() -> threading.BoundedSemaphore:
    global _S4_SEM, _S4_MAX
    n = compare_s4_max_inflight()
    with _LOCK:
        if _S4_SEM is None or _S4_MAX != n:
            _S4_SEM = threading.BoundedSemaphore(n)
            _S4_MAX = n
            _LOG.info("compare_limits: s4_inflight=%s", n)
        return _S4_SEM


def _cpu_semaphore() -> threading.BoundedSemaphore:
    global _CPU_SEM, _CPU_MAX
    n = compare_cpu_max_inflight()
    with _LOCK:
        if _CPU_SEM is None or _CPU_MAX != n:
            _CPU_SEM = threading.BoundedSemaphore(n)
            _CPU_MAX = n
            _LOG.info("compare_limits: cpu_inflight=%s (s5 phase)", n)
        return _CPU_SEM


def _llm_semaphore() -> threading.BoundedSemaphore:
    global _LLM_SEM, _LLM_MAX
    n = compare_llm_max_inflight()
    with _LOCK:
        if _LLM_SEM is None or _LLM_MAX != n:
            _LLM_SEM = threading.BoundedSemaphore(n)
            _LLM_MAX = n
            _LOG.info("compare_limits: llm_inflight=%s", n)
        return _LLM_SEM


def _begin_counted_slot(
    *,
    where: str,
    phase: str,
    sem: threading.BoundedSemaphore,
    get_inflight_max: Callable[[], int],
    reject_when_full: bool,
) -> tuple[dict[str, float], Callable[[], None]]:
    """Adquiere semáforo con contadores inflight/waiting compartidos por fase."""
    global _S4_INFLIGHT, _S4_WAITING, _CPU_INFLIGHT, _CPU_WAITING

    queue_max = compare_admit_queue()
    if phase not in {"s4", "cpu"}:
        raise ValueError(f"phase desconocida: {phase}")

    with _LOCK:
        if phase == "s4":
            inflight_max = int(_S4_MAX or get_inflight_max())
            cur_in = _S4_INFLIGHT
            cur_wait = _S4_WAITING
        else:
            inflight_max = int(_CPU_MAX or get_inflight_max())
            cur_in = _CPU_INFLIGHT
            cur_wait = _CPU_WAITING
        if reject_when_full and cur_in + cur_wait >= inflight_max + queue_max:
            _LOG.warning(
                "compare_limits: admit rejected phase=%s where=%s inflight=%s/%s waiting=%s/%s",
                phase,
                where,
                cur_in,
                inflight_max,
                cur_wait,
                queue_max,
            )
            raise CompareAdmitRejected(
                f"admit_full phase={phase} inflight={cur_in}/{inflight_max} "
                f"waiting={cur_wait}/{queue_max}"
            )
        if phase == "s4":
            _S4_WAITING += 1
        else:
            _CPU_WAITING += 1

    t0 = time.perf_counter()
    try:
        sem.acquire()
    except BaseException:
        with _LOCK:
            if phase == "s4":
                _S4_WAITING = max(0, _S4_WAITING - 1)
            else:
                _CPU_WAITING = max(0, _CPU_WAITING - 1)
        raise

    waited = max(0.0, (time.perf_counter() - t0) * 1000.0)
    if waited >= 50:
        _LOG.info(
            "compare_limits: %s_queue_wait_ms=%.0f where=%s",
            phase,
            waited,
            where,
        )
    with _LOCK:
        if phase == "s4":
            _S4_WAITING = max(0, _S4_WAITING - 1)
            _S4_INFLIGHT += 1
            inflight = _S4_INFLIGHT
            inflight_max = int(_S4_MAX or get_inflight_max())
            waiting = int(_S4_WAITING)
        else:
            _CPU_WAITING = max(0, _CPU_WAITING - 1)
            _CPU_INFLIGHT += 1
            inflight = _CPU_INFLIGHT
            inflight_max = int(_CPU_MAX or get_inflight_max())
            waiting = int(_CPU_WAITING)

    meta: dict[str, float] = {
        "queue_wait_ms": waited,
        f"{phase}_queue_wait_ms": waited,
        "compare_admit_queue_max": float(queue_max),
    }
    if phase == "s4":
        meta.update(
            {
                "s4_queue_wait_ms": waited,
                "compare_s4_inflight": float(inflight),
                "compare_s4_inflight_max": float(inflight_max),
                "compare_s4_waiting": float(waiting),
            }
        )
    else:
        meta.update(
            {
                "cpu_queue_wait_ms": waited,
                "s5_queue_wait_ms": waited,
                "compare_inflight": float(inflight),
                "compare_inflight_max": float(inflight_max),
                "compare_cpu_inflight": float(inflight),
                "compare_cpu_inflight_max": float(inflight_max),
                "compare_cpu_waiting": float(waiting),
                "cpu_slot_released_before_llm": 0.0,
            }
        )

    released = False

    def release() -> None:
        nonlocal released
        global _S4_INFLIGHT, _CPU_INFLIGHT
        if released:
            return
        released = True
        with _LOCK:
            if phase == "s4":
                _S4_INFLIGHT = max(0, _S4_INFLIGHT - 1)
            else:
                _CPU_INFLIGHT = max(0, _CPU_INFLIGHT - 1)
        sem.release()

    return meta, release


def begin_compare_s4_slot(
    *, where: str = "compare/s4"
) -> tuple[dict[str, float], Callable[[], None]]:
    """Adquiere cupo S4 (retrieve). Puerta de admisión COMPARE_BUSY."""
    return _begin_counted_slot(
        where=where,
        phase="s4",
        sem=_s4_semaphore(),
        get_inflight_max=compare_s4_max_inflight,
        reject_when_full=True,
    )


def begin_compare_cpu_slot(
    *,
    where: str = "compare",
    reject_when_full: bool = True,
) -> tuple[dict[str, float], Callable[[], None]]:
    """Adquiere cupo S5/CPU (compresión). Liberar antes de Haiku/SSE.

    `reject_when_full=False` en la transición post-retrieve (S4 ya limita).
    """
    return _begin_counted_slot(
        where=where,
        phase="cpu",
        sem=_cpu_semaphore(),
        get_inflight_max=compare_cpu_max_inflight,
        reject_when_full=reject_when_full,
    )


def begin_compare_llm_slot(
    *, where: str = "compare/llm"
) -> tuple[dict[str, float], Callable[[], None]]:
    """Adquiere cupo LLM (Haiku/SSE). No bloquea admisión CPU."""
    global _LLM_INFLIGHT
    sem = _llm_semaphore()
    t0 = time.perf_counter()
    sem.acquire()
    waited = max(0.0, (time.perf_counter() - t0) * 1000.0)
    if waited >= 50:
        _LOG.info("compare_limits: llm_queue_wait_ms=%.0f where=%s", waited, where)
    with _LOCK:
        _LLM_INFLIGHT += 1
        inflight = _LLM_INFLIGHT
        inflight_max = int(_LLM_MAX or compare_llm_max_inflight())
    meta = {
        "llm_queue_wait_ms": waited,
        "compare_llm_inflight": float(inflight),
        "compare_llm_inflight_max": float(inflight_max),
    }
    released = False

    def release() -> None:
        nonlocal released
        global _LLM_INFLIGHT
        if released:
            return
        released = True
        with _LOCK:
            _LLM_INFLIGHT = max(0, _LLM_INFLIGHT - 1)
        sem.release()

    return meta, release


def begin_compare_slot(*, where: str = "compare") -> tuple[dict[str, float], Callable[[], None]]:
    """Alias: cupo S5/CPU (compat stream endpoint / tests)."""
    return begin_compare_cpu_slot(where=where)


@contextmanager
def compare_slot(*, where: str = "compare") -> Iterator[dict[str, float]]:
    """Context manager del cupo S5/CPU."""
    meta, release = begin_compare_cpu_slot(where=where)
    try:
        yield meta
    finally:
        release()


@contextmanager
def compare_s4_slot(*, where: str = "compare/s4") -> Iterator[dict[str, float]]:
    meta, release = begin_compare_s4_slot(where=where)
    try:
        yield meta
    finally:
        release()


@contextmanager
def compare_llm_slot(*, where: str = "compare/llm") -> Iterator[dict[str, float]]:
    meta, release = begin_compare_llm_slot(where=where)
    try:
        yield meta
    finally:
        release()


@contextmanager
def bind_cpu_release_for_remote(release_fn: Callable[[], None]) -> Iterator[None]:
    """Permite que workers remotos liberen el cupo CPU local mientras esperan Redis."""
    token = _CPU_RELEASE_FOR_REMOTE.set(release_fn)
    try:
        yield
    finally:
        try:
            _CPU_RELEASE_FOR_REMOTE.reset(token)
        except ValueError:
            # Starlette/anyio puede iterar el generator en otro Context.
            _CPU_RELEASE_FOR_REMOTE.set(None)


def release_cpu_for_remote_wait() -> bool:
    """Si hay compare activo, libera COMPARE_CPU (idempotente). True si llamó release."""
    fn = _CPU_RELEASE_FOR_REMOTE.get()
    if fn is None:
        return False
    try:
        fn()
        return True
    except Exception as exc:  # noqa: BLE001
        _LOG.debug("release_cpu_for_remote_wait failed: %s", exc)
        return False


def reset_compare_limit_semaphores() -> None:
    """Solo tests: fuerza recreación de semáforos y contadores."""
    global _S4_SEM, _S4_MAX, _S4_INFLIGHT, _S4_WAITING
    global _CPU_SEM, _CPU_MAX, _CPU_INFLIGHT, _CPU_WAITING
    global _LLM_SEM, _LLM_MAX, _LLM_INFLIGHT
    with _LOCK:
        _S4_SEM = None
        _S4_MAX = None
        _S4_INFLIGHT = 0
        _S4_WAITING = 0
        _CPU_SEM = None
        _CPU_MAX = None
        _CPU_INFLIGHT = 0
        _CPU_WAITING = 0
        _LLM_SEM = None
        _LLM_MAX = None
        _LLM_INFLIGHT = 0
