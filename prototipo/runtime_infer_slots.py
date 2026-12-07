"""Cupos de inferencia HF + pool de réplicas (canales) por familia.

Antes: familia con slots=N pero un solo modelo compartido → N threads pelean
los mismos pesos. Ahora cada cupo puede tomar una réplica exclusiva de un
pool (cola de cajas del supermercado).
"""

from __future__ import annotations

import os
import queue
import threading
from contextlib import contextmanager
from typing import Any, Callable, Iterator

_GUARD = threading.Lock()
_SEMS: dict[str, threading.BoundedSemaphore] = {}
_SEM_N: dict[str, int] = {}
_POOLS: dict[tuple[str, str], "_ReplicaPool"] = {}

_ENV_BY_FAMILY = {
    "llmlingua": "TESIS_S5_SLOTS_LLMLINGUA",
    "pruning": "TESIS_S5_SLOTS_PRUNING",
    "summarization": "TESIS_S5_SLOTS_SUMMARIZATION",
    "rerank": "TESIS_S5_SLOTS_RERANK",
}


def _env_slots(env_name: str, default: int = 1, *, hi: int = 16) -> int:
    raw = (os.environ.get(env_name) or "").strip()
    if not raw:
        return max(1, min(hi, default))
    try:
        return max(1, min(hi, int(raw)))
    except ValueError:
        return max(1, min(hi, default))


def infer_parallelism(family: str, *, default: int = 1) -> int:
    env_name = _ENV_BY_FAMILY.get(family)
    if not env_name:
        return max(1, default)
    # Defaults KVM8: sobre-suscribir canales (CPU headroom medido ~45%).
    defaults = {
        "llmlingua": 6,
        "summarization": 2,
        "pruning": 4,
        "rerank": 2,
    }
    return _env_slots(env_name, defaults.get(family, default))


def reset_infer_semaphores() -> None:
    """Solo tests: limpia semáforos y pools de réplicas."""
    with _GUARD:
        _SEMS.clear()
        _SEM_N.clear()
        _POOLS.clear()


def _semaphore(family: str) -> threading.BoundedSemaphore:
    n = infer_parallelism(family)
    with _GUARD:
        if family not in _SEMS or _SEM_N.get(family) != n:
            _SEMS[family] = threading.BoundedSemaphore(n)
            _SEM_N[family] = n
        return _SEMS[family]


@contextmanager
def acquire_infer_slot(family: str) -> Iterator[int]:
    """Adquiere un cupo de inferencia real para la familia. Yield = N configurado."""
    n = infer_parallelism(family)
    sem = _semaphore(family)
    sem.acquire()
    try:
        yield n
    finally:
        sem.release()


class _ReplicaPool:
    """Cola de réplicas: get bloquea hasta que haya caja libre."""

    def __init__(
        self,
        *,
        family: str,
        key: str,
        size: int,
        factory: Callable[[int], Any],
    ):
        self.family = family
        self.key = key
        self.size = max(1, int(size))
        self.factory = factory
        self._replicas: list[Any] = []
        self._free: queue.Queue[Any] = queue.Queue()
        self._lock = threading.Lock()

    def ensure_one(self) -> Any:
        """Crea la réplica 0 si el pool está vacío."""
        with self._lock:
            if self._replicas:
                return self._replicas[0]
            replica = self.factory(0)
            self._replicas.append(replica)
            self._free.put(replica)
            return replica

    def warm_all(self) -> list[Any]:
        """Materializa las N réplicas (warmup)."""
        with self._lock:
            while len(self._replicas) < self.size:
                idx = len(self._replicas)
                replica = self.factory(idx)
                self._replicas.append(replica)
                self._free.put(replica)
            return list(self._replicas)

    def _take(self) -> Any:
        while True:
            with self._lock:
                try:
                    return self._free.get_nowait()
                except queue.Empty:
                    if len(self._replicas) < self.size:
                        replica = self.factory(len(self._replicas))
                        self._replicas.append(replica)
                        return replica
            # Todas creadas y ocupadas: esperar caja libre.
            return self._free.get()

    @contextmanager
    def borrow(self) -> Iterator[Any]:
        replica = self._take()
        try:
            yield replica
        finally:
            self._free.put(replica)


def get_or_create_pool(
    family: str,
    pool_key: str,
    factory: Callable[[int], Any],
    *,
    size: int | None = None,
) -> _ReplicaPool:
    """Pool por (familia, clave de modelo). `size` default = infer_parallelism."""
    n = int(size) if size is not None else infer_parallelism(family)
    n = max(1, min(16, n))
    key = (family, str(pool_key))
    with _GUARD:
        pool = _POOLS.get(key)
        if pool is None or pool.size != n:
            pool = _ReplicaPool(family=family, key=str(pool_key), size=n, factory=factory)
            _POOLS[key] = pool
        return pool


@contextmanager
def acquire_infer_worker(
    family: str,
    pool_key: str,
    factory: Callable[[int], Any],
    *,
    size: int | None = None,
) -> Iterator[Any]:
    """Cupo de familia + réplica exclusiva del pool (canal dedicado)."""
    pool = get_or_create_pool(family, pool_key, factory, size=size)
    with acquire_infer_slot(family):
        with pool.borrow() as replica:
            yield replica
