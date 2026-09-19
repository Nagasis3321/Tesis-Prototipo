"""Limita threads de BLAS/torch para no saturar CPU con 3 brazos compare.

Sin esto, LLMLingua-2 + pruning en paralelo pelean por núcleos y alargan
T_comp (paquete B/C de latencia). No cambia algoritmos ni salidas S5.
"""

from __future__ import annotations

import logging
import os

_LOG = logging.getLogger(__name__)
_APPLIED = False


def _thread_budget() -> int:
    raw = (os.environ.get("TESIS_TORCH_NUM_THREADS") or "").strip()
    if raw.isdigit():
        return max(1, min(int(raw), 8))
    # Default: 4 hilos. Con S5 pesado serializado (paquete C) un solo modelo
    # usa CPU sin pelear; 2 dejaba LLMLingua demasiado lento en inferencia.
    return 4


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
    _LOG.info("runtime_threads: OMP/torch num_threads=%s", n)
    return n
