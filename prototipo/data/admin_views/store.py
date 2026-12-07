"""Almacén durable de JSON de vistas admin (archivo atómico + checksum)."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


DEFAULT_ADMIN_VIEWS_DIR = "/var/lib/tesis/admin-views"


def admin_views_dir() -> Path:
    raw = (os.environ.get("TESIS_ADMIN_VIEWS_DIR") or "").strip()
    fallback = Path(__file__).resolve().parents[2] / "lab" / "data" / "admin-views"
    if raw:
        path = Path(raw)
    else:
        path = Path(DEFAULT_ADMIN_VIEWS_DIR)
    try:
        path.mkdir(parents=True, exist_ok=True)
        return path
    except OSError:
        # Sin privilegios (dev local / tests): caer al árbol del repo.
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


class AdminViewStore:
    """Escribe/lee JSON por revisión. Rename atómico; sha256 del body UTF-8."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or admin_views_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, view_id: str, revision: int) -> Path:
        safe = "".join(ch for ch in view_id if ch.isalnum() or ch in {"_", "-"}).strip() or "view"
        rev_dir = self.root / f"r{int(revision)}"
        rev_dir.mkdir(parents=True, exist_ok=True)
        return rev_dir / f"{safe}.json"

    def write(self, view_id: str, revision: int, payload: dict[str, Any]) -> dict[str, Any]:
        target = self.path_for(view_id, revision)
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
        raw = body.encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.stem}.", suffix=".tmp", dir=str(target.parent))
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, target)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
        return {
            "view": view_id,
            "revision": int(revision),
            "path": str(target),
            "sha256": digest,
            "bytes": len(raw),
        }

    def read(self, path: str | Path, *, expect_sha256: str | None = None) -> dict[str, Any]:
        file_path = Path(path)
        raw = file_path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expect_sha256 and digest != expect_sha256:
            raise ValueError(f"sha256 mismatch for {file_path}")
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"admin view payload must be object: {file_path}")
        return data

    def exists(self, path: str | Path) -> bool:
        return Path(path).is_file()
