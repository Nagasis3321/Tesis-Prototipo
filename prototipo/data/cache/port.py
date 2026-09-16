"""Puerto de cache tipo Redis: get/set/incr con TTL. Memory o Redis real."""

from __future__ import annotations

from typing import Optional, Protocol, Sequence, runtime_checkable


@runtime_checkable
class CachePort(Protocol):
    def backend_name(self) -> str:
        ...

    def ping(self) -> bool:
        ...

    def get(self, key: str) -> Optional[str]:
        ...

    def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        ...

    def delete(self, key: str) -> None:
        ...

    def incr(self, key: str, amount: int = 1) -> int:
        ...

    def keys(self, pattern: str) -> list[str]:
        ...

    def clear_prefix(self, prefix: str) -> None:
        ...

    def set_many(
        self,
        items: Sequence[tuple[str, str, Optional[int]]],
    ) -> None:
        """Escribe varias claves; Redis usa pipeline (transaction=False)."""
        ...
