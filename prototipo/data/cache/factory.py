"""Elige Redis si hay URL y el ping funciona; si no, memoria."""

from __future__ import annotations

import logging
import os
from typing import Optional

from prototipo.data.cache.memory import MemoryCache
from prototipo.data.cache.port import CachePort

_LOG = logging.getLogger(__name__)
_cache: Optional[CachePort] = None


def redis_url() -> str:
    return os.environ.get("TESIS_REDIS_URL", "").strip()


def build_cache(url: Optional[str] = None) -> CachePort:
    target = (url if url is not None else redis_url()).strip()
    if not target:
        return MemoryCache()
    try:
        from prototipo.data.cache.redis_cache import RedisCache

        cache = RedisCache(target)
        _LOG.info("data-gestor: cache Redis en %s", target.split("@")[-1])
        return cache
    except Exception:
        _LOG.warning("data-gestor: Redis no disponible, se usa memoria", exc_info=True)
        return MemoryCache()


def get_cache() -> CachePort:
    global _cache
    if _cache is None:
        _cache = build_cache()
    return _cache


def reset_cache(url: Optional[str] = None) -> CachePort:
    global _cache
    current = _cache
    if current is not None:
        if hasattr(current, "clear_prefix"):
            try:
                current.clear_prefix("tesis:")
            except Exception:
                _LOG.debug("data-gestor: no se pudo limpiar prefijo tesis:", exc_info=True)
        elif hasattr(current, "clear"):
            current.clear()
    _cache = build_cache(url if url is not None else "")
    return _cache
