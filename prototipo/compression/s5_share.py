"""Recursos compartidos por terna compare (BIBD variable).

Varias técnicas freeze pueden pedir el mismo prerrequisito (p. ej. rerank)
en paralelo. Este tablero calcula una sola vez por clave y reparte el
resultado a los demás brazos de la misma compare (`s5_share_id`).
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

_LOCK = threading.Lock()
_BOARDS: dict[str, "_ShareBoard"] = {}
_BOARD_TTL_S = 600.0


@dataclass
class _Slot:
    event: threading.Event = field(default_factory=threading.Event)
    value: Any = None
    error: BaseException | None = None
    leader: bool = False
    created_at: float = field(default_factory=time.monotonic)


class _ShareBoard:
    def __init__(self, share_id: str):
        self.share_id = share_id
        self.created_at = time.monotonic()
        self._slots: dict[str, _Slot] = {}
        self._guard = threading.Lock()

    def get_or_compute(
        self,
        key: str,
        factory: Callable[[], Any],
        *,
        timeout_s: float = 180.0,
    ) -> tuple[Any, bool]:
        """Devuelve (valor, from_share). from_share=True si este hilo esperó."""
        with self._guard:
            slot = self._slots.get(key)
            if slot is None:
                slot = _Slot(leader=True)
                self._slots[key] = slot
                is_leader = True
            else:
                is_leader = False
        if not is_leader:
            if not slot.event.wait(timeout=timeout_s):
                raise TimeoutError(f"s5_share wait timeout key={key[:48]}")
            if slot.error is not None:
                raise slot.error
            return slot.value, True
        try:
            value = factory()
        except BaseException as exc:  # noqa: BLE001 — se propaga a waiters
            slot.error = exc
            slot.event.set()
            raise
        slot.value = value
        slot.event.set()
        return value, False


def _purge_stale_locked(now: float) -> None:
    dead = [
        sid
        for sid, board in _BOARDS.items()
        if (now - board.created_at) > _BOARD_TTL_S
    ]
    for sid in dead:
        _BOARDS.pop(sid, None)


def board_for(share_id: str) -> _ShareBoard:
    sid = (share_id or "").strip() or "_anon"
    now = time.monotonic()
    with _LOCK:
        _purge_stale_locked(now)
        board = _BOARDS.get(sid)
        if board is None:
            board = _ShareBoard(sid)
            _BOARDS[sid] = board
        return board


def clear_share(share_id: str) -> None:
    sid = (share_id or "").strip()
    if not sid:
        return
    with _LOCK:
        _BOARDS.pop(sid, None)


def new_share_id(prefix: str = "cmp") -> str:
    import uuid

    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def share_id_from_query(query: Any) -> str:
    extras = getattr(query, "extras", None) or {}
    if isinstance(extras, dict):
        raw = extras.get("s5_share_id")
        if raw:
            return str(raw)
    return ""


def rerank_cache_key(
    *,
    query_text: str,
    chunk_ids: list[str],
    chunk_texts: list[str],
    top_n: int,
    backend: str,
    model: str,
    scorer: str,
) -> str:
    h = hashlib.sha256()
    h.update((query_text or "").encode("utf-8", errors="replace"))
    h.update(b"\0")
    h.update(str(int(top_n)).encode())
    h.update(b"\0")
    h.update((backend or "").encode())
    h.update(b"\0")
    h.update((model or "").encode())
    h.update(b"\0")
    h.update((scorer or "").encode())
    for cid, text in zip(chunk_ids, chunk_texts):
        h.update(b"\n")
        h.update((cid or "").encode("utf-8", errors="replace"))
        h.update(b"\t")
        h.update((text or "").encode("utf-8", errors="replace"))
    return h.hexdigest()


def get_or_compute_shared(
    share_id: str,
    key: str,
    factory: Callable[[], Any],
    *,
    timeout_s: float = 180.0,
) -> tuple[Any, bool]:
    if not (share_id or "").strip():
        return factory(), False
    return board_for(share_id).get_or_compute(key, factory, timeout_s=timeout_s)
