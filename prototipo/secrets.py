"""Secretos locales del prototipo. Nunca loguea el valor de las claves."""

from __future__ import annotations

import os
from pathlib import Path

_LOADED = False
_ROOT = Path(__file__).resolve().parent
_ENV_FILES = (
    _ROOT / ".env",
    _ROOT / "secrets" / ".env",
)


def in_pytest() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def live_llm_blocked() -> bool:
    if in_pytest():
        return True
    flag = os.environ.get("TESIS_DISABLE_LIVE_LLM", "").strip().lower()
    return flag in {"1", "true", "yes"}


def load_secrets(*, force: bool = False) -> None:
    """Carga prototipo/.env si las claves aún no están en el entorno."""
    global _LOADED
    if _LOADED and not force:
        return
    for path in _ENV_FILES:
        _load_file(path)
    _LOADED = True


def _load_file(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key and not (os.environ.get(key) or "").strip():
            os.environ[key] = value


def anthropic_api_key() -> str | None:
    load_secrets()
    key = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    return key or None


def anthropic_model() -> str:
    load_secrets()
    model = (os.environ.get("ANTHROPIC_MODEL") or "").strip()
    return model or "claude-haiku-4-5-20251001"


def anthropic_max_tokens() -> int:
    """Tope de tokens de SALIDA. El prompt ElMisio pide ≤180 palabras (~240 tok)."""
    load_secrets()
    raw = (os.environ.get("ANTHROPIC_MAX_TOKENS") or "").strip()
    if raw.isdigit():
        return max(64, min(int(raw), 4096))
    return 512


def anthropic_prompt_cache() -> bool:
    """Cachea la plantilla de sistema entre las 3 llamadas paralelas de compare."""
    load_secrets()
    raw = (os.environ.get("ANTHROPIC_PROMPT_CACHE") or "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def live_llm_enabled() -> bool:
    """True solo fuera de pytest y con ANTHROPIC_API_KEY cargada."""
    if live_llm_blocked():
        return False
    return bool(anthropic_api_key())
