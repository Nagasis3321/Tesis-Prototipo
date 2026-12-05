"""Contexto de la petición HTTP para bitácora (actor, IP, user-agent)."""

from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Any, Optional

from starlette.requests import Request

_CTX: ContextVar[Optional["RequestAuditContext"]] = ContextVar("lab_request_audit", default=None)


@dataclass
class RequestAuditContext:
    actor: str = ""
    actor_kind: str = "anonymous"
    ip: str = ""
    user_agent: str = ""
    request_path: str = ""
    request_method: str = ""
    participant_id: str = ""
    corr_id: str = ""

    def as_columns(self) -> dict[str, Any]:
        return {
            "actor": (self.actor or "")[:120],
            "actor_kind": (self.actor_kind or "anonymous")[:24],
            "ip": (self.ip or "")[:64],
            "user_agent": (self.user_agent or "")[:300],
            "request_path": (self.request_path or "")[:200],
            "request_method": (self.request_method or "")[:16],
        }

    def as_extra(self) -> dict[str, Any]:
        payload = self.as_columns()
        if self.participant_id:
            payload["participant_id"] = self.participant_id
        return {key: value for key, value in payload.items() if value}


def client_ip(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded[:64]
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        return real_ip[:64]
    host = request.client.host if request.client else ""
    return (host or "")[:64]


def peek_admin_actor(request: Request) -> tuple[str, str]:
    header = request.headers.get("authorization") or ""
    if not header.lower().startswith("bearer "):
        return "", "anonymous"
    token = header.split(" ", 1)[1].strip()
    try:
        from prototipo.lab.auth import decode_jwt

        payload = decode_jwt(token, expected_typ="access")
        username = str(payload.get("sub") or "").strip()
        if username:
            return username, "admin"
    except Exception:
        return "", "anonymous"
    return "", "anonymous"


def bind_request(request: Request) -> tuple[Token, Token]:
    """Devuelve (audit_token, corr_token) para resetear ambos al final del request."""
    from prototipo.core.corr_id import new_corr_id, set_corr_id

    actor, kind = peek_admin_actor(request)
    header_corr = (
        request.headers.get("x-corr-id")
        or request.headers.get("x-request-id")
        or ""
    ).strip()
    corr = (header_corr or new_corr_id())[:64]
    corr_token = set_corr_id(corr)
    ctx = RequestAuditContext(
        actor=actor,
        actor_kind=kind,
        ip=client_ip(request),
        user_agent=(request.headers.get("user-agent") or "")[:300],
        request_path=str(request.url.path or "")[:200],
        request_method=str(request.method or "")[:16],
        corr_id=corr,
    )
    return _CTX.set(ctx), corr_token


def reset_request(token: Token) -> None:
    _CTX.reset(token)


def current_context() -> RequestAuditContext:
    return _CTX.get() or RequestAuditContext()


def set_participant(participant_id: Optional[str]) -> None:
    ctx = _CTX.get()
    if ctx is None or not participant_id:
        return
    ctx.participant_id = str(participant_id)
    if ctx.actor_kind in {"", "anonymous"} and not ctx.actor:
        ctx.actor = str(participant_id)
        ctx.actor_kind = "participant"


def note_actor(actor: str, kind: str = "admin") -> None:
    ctx = _CTX.get()
    if ctx is None:
        return
    if actor:
        ctx.actor = actor
        ctx.actor_kind = kind
