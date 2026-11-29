"""Backend Redis opcional. Si el servidor no responde, el factory cae a memoria."""

from __future__ import annotations

from typing import Any, Optional, Sequence


class RedisCache:
    def __init__(self, url: str) -> None:
        import redis  # type: ignore

        self._client = redis.Redis.from_url(url, decode_responses=True)
        self._client.ping()

    def backend_name(self) -> str:
        return "redis"

    def ping(self) -> bool:
        return bool(self._client.ping())

    def get(self, key: str) -> Optional[str]:
        value = self._client.get(key)
        return str(value) if value is not None else None

    def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        if ttl_seconds is not None and ttl_seconds > 0:
            self._client.set(key, value, ex=int(ttl_seconds))
            return
        self._client.set(key, value)

    def set_many(self, items: Sequence[tuple[str, str, Optional[int]]]) -> None:
        if not items:
            return
        pipe = self._client.pipeline(transaction=False)
        for key, value, ttl_seconds in items:
            if ttl_seconds is not None and ttl_seconds > 0:
                pipe.set(key, value, ex=int(ttl_seconds))
            else:
                pipe.set(key, value)
        pipe.execute()

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def incr(self, key: str, amount: int = 1) -> int:
        return int(self._client.incrby(key, amount))

    def keys(self, pattern: str) -> list[str]:
        # SCAN, nunca KEYS: no bloquea el servidor en prod.
        found: list[str] = []
        for raw in self._client.scan_iter(match=pattern, count=200):
            found.append(str(raw))
        return found

    def clear_prefix(self, prefix: str) -> None:
        """Borra por prefijo acotado (SCAN + DEL en lotes). Nunca FLUSHDB."""
        batch: list[Any] = []
        for key in self._client.scan_iter(match=f"{prefix}*", count=200):
            batch.append(key)
            if len(batch) >= 200:
                self._client.delete(*batch)
                batch = []
        if batch:
            self._client.delete(*batch)

    def info_stats(self) -> dict[str, Any]:
        """INFO stats (evicted_keys, keyspace_hits/misses). Best-effort."""
        try:
            raw = self._client.info("stats") or {}
            return dict(raw)
        except Exception:
            return {}
