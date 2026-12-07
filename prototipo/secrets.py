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


def gemini_api_key() -> str | None:
    """Google AI / Gemini. Acepta GEMINI_API_KEY o GOOGLE_API_KEY."""
    load_secrets()
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY"):
        key = (os.environ.get(name) or "").strip()
        if key:
            return key
    return None


def gemini_model() -> str:
    load_secrets()
    model = (os.environ.get("GEMINI_MODEL") or "").strip()
    # Default estable en cuentas Gemini AI Pro actuales (listModels 2026-12).
    return model or "gemini-3.5-flash-lite"


def gemini_max_tokens() -> int:
    load_secrets()
    raw = (os.environ.get("GEMINI_MAX_TOKENS") or "").strip()
    if raw.isdigit():
        return max(64, min(int(raw), 8192))
    return anthropic_max_tokens()


def llm_provider_preference() -> str:
    """Proveedor LLM externo activo.

    Anthropic quedó deshabilitado: siempre se reporta `gemini` (o `none`
    si no hay clave). `TESIS_LLM_PROVIDER=anthropic` se ignora a propósito.
    """
    load_secrets()
    if gemini_api_key():
        return "gemini"
    return "none"


def llm_balance_ratio() -> float:
    """Fracción del cupo LLM a partir de la cual `auto` balancea Gemini↔Anthropic."""
    load_secrets()
    raw = (os.environ.get("TESIS_LLM_BALANCE_RATIO") or "").strip()
    if not raw:
        return 0.5
    try:
        return max(0.1, min(0.95, float(raw)))
    except ValueError:
        return 0.5


def live_llm_enabled() -> bool:
    """True fuera de pytest si hay Gemini configurado (Anthropic no cuenta)."""
    if live_llm_blocked():
        return False
    return bool(gemini_api_key())
