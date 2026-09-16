"""Cache en proceso con TTL y tope LRU. Fallback de tests y si Redis no está."""

from __future__ import annotations

import fnmatch
import threading
import time
from collections import OrderedDict
from typing import Optional, Sequence

_MAX_KEYS = 4096


class MemoryCache:
    def __init__(self, max_keys: int = _MAX_KEYS) -> None:
        self._max = max_keys
        self._data: OrderedDict[str, tuple[str, Optional[float]]] = OrderedDict()
        self._lock = threading.RLock()

    def backend_name(self) -> str:
        return "memory"

    def ping(self) -> bool:
        return True

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            value, expires = item
            if expires is not None and expires <= time.monotonic():
                self._data.pop(key, None)
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        expires = None
        if ttl_seconds is not None and ttl_seconds > 0:
            expires = time.monotonic() + ttl_seconds
        with self._lock:
            self._data[key] = (value, expires)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def set_many(self, items: Sequence[tuple[str, str, Optional[int]]]) -> None:
        for key, value, ttl in items:
            self.set(key, value, ttl)

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def incr(self, key: str, amount: int = 1) -> int:
        with self._lock:
            raw = self.get(key)
            current = int(raw) if raw and raw.lstrip("-").isdigit() else 0
            nxt = current + amount
            self.set(key, str(nxt))
            return nxt

    def keys(self, pattern: str) -> list[str]:
        with self._lock:
            now = time.monotonic()
            dead = [
                k
                for k, (_, expires) in self._data.items()
                if expires is not None and expires <= now
            ]
            for key in dead:
                self._data.pop(key, None)
            return [k for k in self._data if fnmatch.fnmatch(k, pattern)]

    def clear_prefix(self, prefix: str) -> None:
        with self._lock:
            dead = [k for k in self._data if k.startswith(prefix)]
            for key in dead:
                self._data.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
