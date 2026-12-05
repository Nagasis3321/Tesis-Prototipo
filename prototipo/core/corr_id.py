"""Correlación cross-container: corr_id en ContextVar + helpers."""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Iterator, Optional

_CORR: ContextVar[str] = ContextVar("tesis_corr_id", default="")


def get_corr_id() -> str:
    return (_CORR.get() or "").strip()


def set_corr_id(corr_id: str) -> Token:
    value = (corr_id or "").strip()
    if not value:
        value = new_corr_id()
    return _CORR.set(value[:64])


def reset_corr_id(token: Token) -> None:
    _CORR.reset(token)


def new_corr_id() -> str:
    return uuid.uuid4().hex


def ensure_corr_id(existing: Optional[str] = None) -> str:
    raw = (existing or "").strip()
    if raw:
        set_corr_id(raw)
        return raw[:64]
    current = get_corr_id()
    if current:
        return current
    value = new_corr_id()
    set_corr_id(value)
    return value


@contextmanager
def bind_corr_id(corr_id: Optional[str]) -> Iterator[str]:
    """Fija corr_id para el scope (p. ej. worker procesando un job)."""
    token = set_corr_id((corr_id or "").strip() or new_corr_id())
    try:
        yield get_corr_id()
    finally:
        reset_corr_id(token)
