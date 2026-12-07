"""Limita threads de BLAS/torch para no saturar CPU con N brazos compare.

En modo paralelo (varios heavies), base y heavy deben ser iguales (p. ej. 2/2)
para no pelear `torch.set_num_threads` a nivel proceso. El boost solo aplica
si TESIS_TORCH_HEAVY_THREADS > base (perfil single-user).
"""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from typing import Iterator

_LOG = logging.getLogger(__name__)
_APPLIED = False
_CURRENT = 2


def _thread_budget() -> int:
    raw = (os.environ.get("TESIS_TORCH_NUM_THREADS") or "").strip()
    if raw.isdigit():
        return max(1, min(int(raw), 8))
    # Default 2: bajo N compares concurrentes, 4 hilos × 3 brazos pelean
    # núcleos y suben p95. Override TESIS_TORCH_NUM_THREADS=4 si es 1 usuario.
    return 2


def _heavy_thread_budget() -> int:
    """Hilos durante S5 pesado. Default = base (sin boost global agresivo)."""
    raw = (os.environ.get("TESIS_TORCH_HEAVY_THREADS") or "").strip()
    base = _thread_budget()
    if raw.isdigit():
        # Permite == base; no forzar max(base, …) que reintroduciría pelea.
        return max(1, min(int(raw), 8))
    return base


def effective_torch_threads() -> int:
    """Threads efectivos actuales (para metrics_json)."""
    return int(_CURRENT)


def apply_inference_thread_limits() -> int:
    """Idempotente. Llama al arranque del API (antes de cargar modelos)."""
    global _APPLIED, _CURRENT
    n = _thread_budget()
    if _APPLIED:
        return n
    os.environ.setdefault("OMP_NUM_THREADS", str(n))
    os.environ.setdefault("MKL_NUM_THREADS", str(n))
    os.environ.setdefault("OPENBLAS_NUM_THREADS", str(n))
    os.environ.setdefault("NUMEXPR_NUM_THREADS", str(n))
    try:
        import torch

        torch.set_num_threads(n)
        _CURRENT = n
        if hasattr(torch, "set_num_interop_threads"):
            try:
                torch.set_num_interop_threads(max(1, min(n, 2)))
            except RuntimeError:
                # Ya se crearon pools de interop: ignorar.
                pass
    except Exception as exc:
        _LOG.warning("runtime_threads: no se pudo fijar torch threads: %s", exc)
    _APPLIED = True
    _LOG.info(
        "runtime_threads: OMP/torch num_threads=%s heavy=%s",
        n,
        _heavy_thread_budget(),
    )
    return n


@contextmanager
def heavy_s5_thread_boost() -> Iterator[int]:
    """Sube torch threads solo si HEAVY > base (perfil 1 usuario)."""
    global _CURRENT
    base = _thread_budget()
    heavy = _heavy_thread_budget()
    if heavy <= base:
        _CURRENT = base
        yield base
        return
    try:
        import torch

        torch.set_num_threads(heavy)
        _CURRENT = heavy
        _LOG.debug("runtime_threads: heavy boost %s→%s", base, heavy)
        yield heavy
    except Exception:
        _CURRENT = base
        yield base
    finally:
        try:
            import torch

            torch.set_num_threads(base)
            _CURRENT = base
        except Exception:
            pass
