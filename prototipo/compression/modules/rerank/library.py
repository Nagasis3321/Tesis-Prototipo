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
from typing import Any

# Multilingual mMARCO: mejor para trámites en español que ms-marco EN.
DEFAULT_CROSS_ENCODER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

_logger = logging.getLogger(__name__)
_CACHE: dict[str, Any] = {}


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
        model = _get_or_load(name)
    except Exception as exc:  # noqa: BLE001 — fallback explícito para CI
        _logger.warning("CrossEncoder load failed (%s): %s", name, exc)
        return None, (
            f"rerank: no se pudo cargar CrossEncoder '{name}' ({type(exc).__name__}); "
            "se usa offline. No se fuerza descarga en CI "
            "(RERANK_ALLOW_DOWNLOAD=1 para permitirla)."
        )
    try:
        pairs = [(query, text) for text in passages]
        # batch_size explícito: mejor throughput CPU sin cambiar scores.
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


def _get_or_load(model_name: str) -> Any:
    if model_name in _CACHE:
        return _CACHE[model_name]
    from sentence_transformers import CrossEncoder  # type: ignore

    # Preferir caché local: evita colgar CI sin red / sin peso.
    # Si RERANK_ALLOW_DOWNLOAD=1, se permite bajar el modelo.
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
            # API sin local_files_only: no cargamos a ciegas (evitar download).
            raise RuntimeError(
                "CrossEncoder no aceptó local_files_only y "
                "RERANK_ALLOW_DOWNLOAD no está activo"
            )
    else:
        model = CrossEncoder(model_name)

    _CACHE[model_name] = model
    return model


def clear_cache() -> None:
    """Solo para tests."""
    _CACHE.clear()
