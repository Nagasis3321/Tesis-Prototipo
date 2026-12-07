"""Carga opcional de CrossEncoder (sentence-transformers) para `backend=library`.

Camino paper-faithful (nogueira2019passage): el modelo lee el par
`(query, pasaje)` y devuelve un score. No se importa en el hot path
offline: solo cuando el YAML/params piden `backend=library`.

Si faltan deps, el peso no está en caché o falla la inferencia, el caller
cae a offline con warning — CI no descarga modelos.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

# Multilingual mMARCO: mejor para trámites en español que ms-marco EN.
DEFAULT_CROSS_ENCODER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

_logger = logging.getLogger(__name__)
_CACHE: dict[str, Any] = {}
_CACHE_LOCK = threading.Lock()
_INFER_LOCKS: dict[str, threading.Lock] = {}


def resolve_model_name(requested: str | None = None) -> str:
    """Orden: param explícito → env → default multilingual."""
    if requested and str(requested).strip():
        return str(requested).strip()
    env = os.environ.get("RERANK_CROSS_ENCODER_MODEL", "").strip()
    if env:
        return env
    return DEFAULT_CROSS_ENCODER_MODEL


def sentence_transformers_available() -> bool:
    try:
        import importlib.util

        return importlib.util.find_spec("sentence_transformers") is not None
    except Exception:
        return False


def score_pairs_cross_encoder(
    query: str,
    passages: list[str],
    model_name: str | None = None,
) -> tuple[list[float] | None, str | None]:
    """Devuelve scores alineados a `passages`, o (None, warning) si no se pudo.

    No lanza: ImportError, OOM o red se traducen a warning para fallback offline.
    """
    name = resolve_model_name(model_name)
    if not passages:
        return [], None
    if not sentence_transformers_available():
        return None, (
            "rerank: backend=library pedido pero sentence-transformers no está "
            "instalado; se usa offline (overlap/bow). "
            "Para el camino paper: pip install sentence-transformers"
        )
    try:
        pairs = [(query, text) for text in passages]
        # Canal exclusivo: N CrossEncoder en pool (TESIS_S5_SLOTS_RERANK).
        from prototipo.runtime_infer_slots import acquire_infer_worker

        with acquire_infer_worker(
            "rerank",
            name,
            lambda _i: _build_cross_encoder(name),
        ) as model:
            try:
                raw = model.predict(pairs, batch_size=16, show_progress_bar=False)
            except TypeError:
                raw = model.predict(pairs)
        scores = [float(s) for s in raw]
        if len(scores) != len(passages):
            return None, (
                "rerank: CrossEncoder devolvió longitud distinta a los pasajes; "
                "se usa offline"
            )
        return scores, None
    except Exception as exc:  # noqa: BLE001
        _logger.warning("CrossEncoder predict failed: %s", exc)
        return None, (
            f"rerank: inferencia CrossEncoder falló ({type(exc).__name__}); "
            "se usa offline"
        )


def _allow_download() -> bool:
    return os.environ.get("RERANK_ALLOW_DOWNLOAD", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def _build_cross_encoder(model_name: str) -> Any:
    from sentence_transformers import CrossEncoder  # type: ignore

    # Preferir caché local: evita colgar CI sin red / sin peso.
    model = None
    last_err: Exception | None = None
    if not _allow_download():
        for kwargs in (
            {"local_files_only": True},
            {"automodel_args": {"local_files_only": True}},
        ):
            try:
                model = CrossEncoder(model_name, **kwargs)
                break
            except TypeError:
                continue
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                break
        if model is None and last_err is not None:
            raise last_err
        if model is None:
            raise RuntimeError(
                "CrossEncoder no aceptó local_files_only y "
                "RERANK_ALLOW_DOWNLOAD no está activo"
            )
    else:
        model = CrossEncoder(model_name)
    return model


def _get_or_load(model_name: str) -> Any:
    """Réplica 0 del pool (compat). Preferir acquire_infer_worker en hot path."""
    from prototipo.runtime_infer_slots import get_or_create_pool

    pool = get_or_create_pool(
        "rerank",
        model_name,
        lambda _i: _build_cross_encoder(model_name),
    )
    return pool.ensure_one()


def clear_cache() -> None:
    """Solo para tests."""
    with _CACHE_LOCK:
        _CACHE.clear()
        _INFER_LOCKS.clear()
    try:
        from prototipo.runtime_infer_slots import reset_infer_semaphores

        reset_infer_semaphores()
    except Exception:
        pass
