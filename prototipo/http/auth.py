"""HTTP de login administrador: JWT de acceso + refresco rotativo."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from prototipo.lab.auth import AuthError, login, refresh_tokens, require_access, revoke_refresh

router = APIRouter(prefix="/v1/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)


class LoginIn(BaseModel):
    username: str = ""
    password: str = ""


class RefreshIn(BaseModel):
    refresh_token: str = ""


def require_admin(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> str:
    token = creds.credentials if creds and creds.scheme.lower() == "bearer" else None
    return require_access(token)


def _audit_auth(action: str, summary: str, extra: Optional[dict] = None) -> None:
    try:
        from prototipo.lab.store import get_store

        get_store().append_audit(
            action=action,
            entity="auth",
            entity_id="admin",
            summary=summary,
            extra=extra,
        )
    except Exception:
        return


@router.post("/login")
def auth_login(body: LoginIn) -> dict:
    try:
        tokens = login(body.username, body.password)
    except AuthError as exc:
        _audit_auth(
            "login_failed",
            f"login fallido para {(body.username or '').strip() or 'vacío'}",
            extra={"username": (body.username or "").strip()},
        )
        raise exc
    try:
        from prototipo.http.request_context import note_actor

        note_actor(str(tokens.get("username") or ""), "admin")
    except Exception:
        pass
    _audit_auth("login", f"login admin {tokens.get('username')}")
    return tokens


@router.post("/refresh")
def auth_refresh(body: RefreshIn) -> dict:
    token = (body.refresh_token or "").strip()
    if not token:
        raise AuthError(code="AUTH_REFRESH_MISSING")
    return refresh_tokens(token)


@router.post("/logout")
def auth_logout(body: RefreshIn) -> dict:
    token = (body.refresh_token or "").strip()
    if not token:
        return {"ok": True, "code": "AUTH_LOGOUT_TOKEN_IGNORED"}
    try:
        revoke_refresh(token)
    except AuthError:
        return {"ok": True, "code": "AUTH_LOGOUT_TOKEN_IGNORED"}
    return {"ok": True}


@router.get("/me")
def auth_me(username: str = Depends(require_admin)) -> dict:
    return {"username": username, "role": "admin"}
