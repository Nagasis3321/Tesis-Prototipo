"""Reclamo ligero de RAM tras S5 pesado (torch/HF).

No cambia salidas: solo libera arenas/caches de inferencia entre compares.
"""

from __future__ import annotations

import gc
import logging
import os
import threading

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_LAST_TS = 0.0


def reclaim_inference_memory(*, force: bool = False) -> None:
    """gc + limpia caches de torch si pasaron ≥N s (default 8) o force=True."""
    global _LAST_TS
    import time

    min_gap = 8.0
    raw = (os.environ.get("TESIS_RECLAIM_MIN_GAP_S") or "").strip()
    if raw:
        try:
            min_gap = max(0.0, float(raw))
        except ValueError:
            pass
    now = time.monotonic()
    with _LOCK:
        if not force and (now - _LAST_TS) < min_gap:
            return
        _LAST_TS = now
    try:
        gc.collect()
    except Exception:
        pass
    try:
        import torch

        if hasattr(torch, "cuda") and torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception as exc:
        _LOG.debug("runtime_memory: torch reclaim skip: %s", exc)
