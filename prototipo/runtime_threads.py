"""Limita threads de BLAS/torch para no saturar CPU con 3 brazos compare.

Sin esto, LLMLingua-2 + pruning en paralelo pelean por núcleos y alargan
T_comp (paquete B/C de latencia). No cambia algoritmos ni salidas S5.

Bajo el lock heavy (una sola S5 a la vez) se puede subir a
`TESIS_TORCH_HEAVY_THREADS` para aprovechar KVM8 sin pelear entre brazos.
"""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from typing import Iterator

_LOG = logging.getLogger(__name__)
_APPLIED = False


def _thread_budget() -> int:
    raw = (os.environ.get("TESIS_TORCH_NUM_THREADS") or "").strip()
    if raw.isdigit():
        return max(1, min(int(raw), 8))
    # Default 2: bajo N compares concurrentes, 4 hilos × 3 brazos pelean
    # núcleos y suben p95. Override TESIS_TORCH_NUM_THREADS=4 si es 1 usuario.
    return 2


def _heavy_thread_budget() -> int:
    """Hilos durante S5 pesado (lock global = sin pelea entre técnicas)."""
    raw = (os.environ.get("TESIS_TORCH_HEAVY_THREADS") or "").strip()
    base = _thread_budget()
    if raw.isdigit():
        return max(base, min(int(raw), 8))
    # Sin override: usar más núcleos si el host tiene holgura (KVM8).
    try:
        cpus = int(os.cpu_count() or base)
    except Exception:
        cpus = base
    # Deja 1–2 vCPU a Postgres/Redis/nginx; tope 6.
    return max(base, min(6, max(1, cpus - 2)))


def apply_inference_thread_limits() -> int:
    """Idempotente. Llama al arranque del API (antes de cargar modelos)."""
    global _APPLIED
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
    """Sube torch threads solo mientras corre S5 pesado (bajo lock)."""
    base = _thread_budget()
    heavy = _heavy_thread_budget()
    if heavy <= base:
        yield base
        return
    try:
        import torch

        torch.set_num_threads(heavy)
        _LOG.debug("runtime_threads: heavy boost %s→%s", base, heavy)
        yield heavy
    except Exception:
        yield base
    finally:
        try:
            import torch

            torch.set_num_threads(base)
        except Exception:
            pass
