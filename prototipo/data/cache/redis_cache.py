"""Backend Redis opcional. Si el servidor no responde, el factory cae a memoria."""

from __future__ import annotations

from typing import Any, Optional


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

    def delete(self, key: str) -> None:
        self._client.delete(key)

    def incr(self, key: str, amount: int = 1) -> int:
        return int(self._client.incrby(key, amount))

    def keys(self, pattern: str) -> list[str]:
        found: list[str] = []
        for raw in self._client.scan_iter(match=pattern, count=200):
            found.append(str(raw))
        return found

    def clear_prefix(self, prefix: str) -> None:
        batch: list[Any] = []
        for key in self._client.scan_iter(match=f"{prefix}*", count=200):
            batch.append(key)
            if len(batch) >= 200:
                self._client.delete(*batch)
                batch = []
        if batch:
            self._client.delete(*batch)
