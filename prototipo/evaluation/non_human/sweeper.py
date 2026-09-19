"""Barrido periódico de métricas RAGAS faltantes.

Por qué hace falta
------------------
El compare puntúa RAGAS en el request (con timeout) y, si queda pending, encola
**un** rescore en segundo plano **solo de ese run_id**. `_fill_conversation_ragas`
solo corre al leer el radar de esa conversación. Si el hilo muere, la API
reinicia, o la pregunta es vieja (trazas sin fila en `lab_ragas_scores`), el
hueco **nunca** se vuelve a mirar.

Algoritmo (ciclo)
-----------------
Cada T segundos, T ∈ [300, 480] (5–8 min; default 360):

1. Si hay otro ciclo en curso → no solapar.
2. Huecos A: filas `lab_ragas_scores` pending/skipped/error (o ready sin notas),
   con pregunta+respuesta, orden `at` ASC (las más viejas primero).
   Lote ≤ `batch_limit` (default 24 ≈ 8 preguntas × 3 brazos).
   Agrupar por `run_id` y `ensure_ready_scores` (motor activo + ContentJudge).
3. Huecos B: trazas con pregunta+respuesta+técnica sin RAGAS ready
   (`backfill_ragas_onto_traces`: copia de DB o ContentJudge).
4. Contar restantes. Si aún hay pending → próximo ciclo en 45 s (drain).
   Si no hay huecos → dormir T.

Arranca en el lifespan de la API. Off en pytest o `PROTOTIPO_RAGAS_SWEEP=0`.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Optional

from prototipo.secrets import in_pytest

_LOG = logging.getLogger(__name__)

_MIN_INTERVAL_S = 300.0  # 5 min
_MAX_INTERVAL_S = 480.0  # 8 min
_DEFAULT_INTERVAL_S = 360.0  # 6 min
_CATCH_UP_S = 45.0
_FIRST_DELAY_S = 60.0
_DEFAULT_BATCH = 24

_STATUS: dict[str, Any] = {
    "enabled": False,
    "state": "idle",
    "interval_s": int(_DEFAULT_INTERVAL_S),
    "catch_up_s": int(_CATCH_UP_S),
    "cycles": 0,
    "last_at": None,
    "last_ms": 0,
    "last_updated": 0,
    "last_candidates": 0,
    "remaining_pending": None,
    "traces": {},
    "error": None,
}
_STARTED = False
_LOCK = threading.Lock()
_TICK_LOCK = threading.Lock()


def sweeper_enabled() -> bool:
    if in_pytest():
        return False
    flag = (os.environ.get("PROTOTIPO_RAGAS_SWEEP") or "1").strip().lower()
    if flag in {"0", "false", "no", "off"}:
        return False
    return sweep_interval_s() > 0


def sweep_interval_s() -> float:
    raw = (os.environ.get("PROTOTIPO_RAGAS_SWEEP_S") or "").strip()
    if raw.lower() in {"0", "off", "false", "no"}:
        return 0.0
    try:
        value = float(raw) if raw else _DEFAULT_INTERVAL_S
    except ValueError:
        value = _DEFAULT_INTERVAL_S
    if value <= 0:
        return 0.0
    return max(_MIN_INTERVAL_S, min(_MAX_INTERVAL_S, value))


def sweep_batch_limit() -> int:
    raw = (os.environ.get("PROTOTIPO_RAGAS_SWEEP_BATCH") or "").strip()
    try:
        value = int(raw) if raw else _DEFAULT_BATCH
    except ValueError:
        value = _DEFAULT_BATCH
    return max(1, min(value, 120))


def sweeper_status() -> dict[str, Any]:
    return dict(_STATUS)


def sweep_once(*, lab: Any = None, batch_limit: Optional[int] = None) -> dict[str, Any]:
    """Un ciclo del algoritmo. Idempotente. Tests pueden llamarlo sin el hilo."""
    if not _TICK_LOCK.acquire(blocking=False):
        return {"skipped": True, "reason": "in_progress"}
    t0 = time.perf_counter()
    _STATUS["state"] = "running"
    _STATUS["error"] = None
    try:
        if lab is None:
            from prototipo.lab.service import lab_service

            lab = lab_service()
        cap = sweep_batch_limit() if batch_limit is None else int(batch_limit)
        result = lab.sweep_missing_ragas(batch_limit=cap)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        traces = result.get("traces") if isinstance(result.get("traces"), dict) else {}
        _STATUS.update(
            {
                "state": "idle",
                "cycles": int(_STATUS.get("cycles") or 0) + 1,
                "last_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "last_ms": elapsed_ms,
                "last_updated": int(result.get("updated") or 0),
                "last_candidates": int(result.get("candidates") or 0),
                "remaining_pending": int(result.get("remaining_pending") or 0),
                "traces": traces,
                "error": None,
            }
        )
        _LOG.info(
            "ragas-sweeper: updated=%s candidates=%s remaining=%s traces_updated=%s ms=%s",
            result.get("updated"),
            result.get("candidates"),
            result.get("remaining_pending"),
            traces.get("traces_updated"),
            elapsed_ms,
        )
        return result
    except Exception as exc:
        _STATUS["state"] = "error"
        _STATUS["error"] = str(exc)
        _LOG.exception("ragas-sweeper: ciclo falló")
        return {"error": str(exc)}
    finally:
        if _STATUS.get("state") == "running":
            _STATUS["state"] = "idle"
        _TICK_LOCK.release()


def start_ragas_sweeper() -> None:
    """Arranca el hilo daemon. Idempotente. No-op en pytest."""
    global _STARTED
    if not sweeper_enabled():
        _STATUS["enabled"] = False
        _STATUS["state"] = "skipped"
        return
    with _LOCK:
        if _STARTED:
            return
        _STARTED = True
        interval = sweep_interval_s()
        _STATUS["enabled"] = True
        _STATUS["state"] = "pending"
        _STATUS["interval_s"] = int(interval)
        thread = threading.Thread(
            target=_run_loop,
            name="tesis-ragas-sweeper",
            daemon=True,
            args=(interval,),
        )
        thread.start()
        _LOG.info(
            "ragas-sweeper: cada %.0fs (rango 5–8 min), primer ciclo en %.0fs",
            interval,
            _FIRST_DELAY_S,
        )


def _run_loop(interval_s: float) -> None:
    time.sleep(max(5.0, _FIRST_DELAY_S))
    while True:
        result = sweep_once()
        remaining = 0
        if isinstance(result, dict):
            remaining = int(result.get("remaining_pending") or 0)
            if result.get("skipped"):
                time.sleep(_CATCH_UP_S)
                continue
        sleep_s = _CATCH_UP_S if remaining > 0 else interval_s
        time.sleep(max(5.0, sleep_s))


def reset_ragas_sweeper_for_tests() -> None:
    """Solo tests."""
    global _STARTED
    _STARTED = False
    _STATUS.update(
        {
            "enabled": False,
            "state": "idle",
            "interval_s": int(_DEFAULT_INTERVAL_S),
            "catch_up_s": int(_CATCH_UP_S),
            "cycles": 0,
            "last_at": None,
            "last_ms": 0,
            "last_updated": 0,
            "last_candidates": 0,
            "remaining_pending": None,
            "traces": {},
            "error": None,
        }
    )
