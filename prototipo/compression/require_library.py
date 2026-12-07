"""Flag de tesis: no aceptar fallback offline silencioso en VPS de lab."""

from __future__ import annotations

import os


def require_library() -> bool:
    raw = (os.environ.get("TESIS_S5_REQUIRE_LIBRARY") or "").strip().lower()
    return raw in {"1", "true", "yes", "si", "sí", "on"}


def raise_if_library_required(technique_id: str, detail: str) -> None:
    if not require_library():
        return
    raise RuntimeError(
        f"{technique_id}: TESIS_S5_REQUIRE_LIBRARY=1 pero backend=library no está "
        f"disponible ({detail}). Calentá el worker / cache HF o desactivá el flag."
    )
