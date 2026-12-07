"""Índice Redis: punteros livianos a archivos de vistas admin (nunca el payload)."""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from prototipo.data import keys
from prototipo.data.admin_views.store import AdminViewStore
from prototipo.data.agent import data_agent
from prototipo.data.ledger import revision_of

_LOG = logging.getLogger(__name__)
_POINTER_TTL = 300
_index: Optional["AdminViewIndex"] = None
_INDEX_LOCK = threading.Lock()

Compute = Callable[[], dict[str, Any]]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class AdminViewIndex:
    """get_or_rebuild: Redis puntero → disco; miss → materializa → SET puntero."""

    def __init__(self, store: AdminViewStore | None = None) -> None:
        self.store = store or AdminViewStore()

    def put_pointer(
        self,
        view_id: str,
        revision: int,
        *,
        path: str,
        sha256: str,
        bytes_: int,
    ) -> dict[str, Any]:
        pointer = {
            "view": view_id,
            "revision": int(revision),
            "path": path,
            "sha256": sha256,
            "bytes": int(bytes_),
            "updated_at": _utc_now(),
        }
        agent = data_agent()
        agent.cache.set(
            keys.admin_view(view_id, revision),
            json.dumps(pointer, ensure_ascii=False, separators=(",", ":")),
            _POINTER_TTL,
        )
        return pointer

    def get_pointer(self, view_id: str, revision: int) -> dict[str, Any] | None:
        raw = data_agent().cache.get(keys.admin_view(view_id, revision))
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None

    def put_index(self, revision: int, views: dict[str, dict[str, Any]]) -> dict[str, Any]:
        payload = {
            "revision": int(revision),
            "views": views,
            "updated_at": _utc_now(),
        }
        data_agent().cache.set(
            keys.admin_index(revision),
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            _POINTER_TTL,
        )
        return payload

    def get_index(self, revision: int) -> dict[str, Any] | None:
        raw = data_agent().cache.get(keys.admin_index(revision))
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None

    def read_via_pointer(self, pointer: dict[str, Any]) -> dict[str, Any] | None:
        path = pointer.get("path")
        if not path or not self.store.exists(str(path)):
            return None
        try:
            return self.store.read(str(path), expect_sha256=str(pointer.get("sha256") or "") or None)
        except Exception:
            _LOG.debug("admin-views: read vía puntero falló", exc_info=True)
            return None

    def get_or_rebuild(
        self,
        view_id: str,
        state: dict[str, Any],
        compute: Compute,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Devuelve (payload, pointer). Materializa si Redis o disco fallan."""
        rev = revision_of(state)
        pointer = self.get_pointer(view_id, rev)
        if pointer:
            payload = self.read_via_pointer(pointer)
            if payload is not None:
                return payload, pointer

        payload = compute()
        if not isinstance(payload, dict):
            raise TypeError(f"admin view {view_id} compute must return dict")
        meta = self.store.write(view_id, rev, payload)
        pointer = self.put_pointer(
            view_id,
            rev,
            path=str(meta["path"]),
            sha256=str(meta["sha256"]),
            bytes_=int(meta["bytes"]),
        )
        return payload, pointer

    def meta_or_rebuild(
        self,
        view_id: str,
        state: dict[str, Any],
        compute: Compute,
    ) -> dict[str, Any]:
        _, pointer = self.get_or_rebuild(view_id, state, compute)
        return pointer


def admin_view_index() -> AdminViewIndex:
    global _index
    with _INDEX_LOCK:
        if _index is None:
            _index = AdminViewIndex()
        return _index


def reset_admin_view_index() -> None:
    global _index
    with _INDEX_LOCK:
        _index = None
