"""Autenticación JWT dummy compatible con AdminAuthService del frontend."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

_MOCK_SECRET = b"prototipo-mock-jwt-secret"
TOKEN_TTL_S = 24 * 3600


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def make_jwt(username: str, *, ttl_s: int = TOKEN_TTL_S, kind: str = "access") -> str:
    """Genera un JWT HS256 con `exp` futuro legible por jwtExpMs()."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": username,
        "username": username,
        "kind": kind,
        "iat": now,
        "exp": now + ttl_s,
    }
    head_b64 = _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    body_b64 = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{head_b64}.{body_b64}".encode("ascii")
    sig = _b64url(hmac.new(_MOCK_SECRET, signing_input, hashlib.sha256).digest())
    return f"{head_b64}.{body_b64}.{sig}"


def decode_username(token: str) -> str:
    """Extrae el username del payload JWT si es válido, o devuelve 'admin'."""
    try:
        parts = token.split(".")
        if len(parts) < 2:
            return "admin"
        pad = "=" * ((4 - len(parts[1]) % 4) % 4)
        data = json.loads(base64.urlsafe_b64decode(parts[1] + pad).decode("utf-8"))
        return str(data.get("username") or data.get("sub") or "admin")
    except Exception:
        return "admin"


def token_response(username: str) -> dict[str, Any]:
    clean = (username or "").strip() or "admin"
    return {
        "access_token": make_jwt(clean, kind="access"),
        "refresh_token": make_jwt(clean, ttl_s=7 * 24 * 3600, kind="refresh"),
        "expires_in": TOKEN_TTL_S,
        "username": clean,
        "token_type": "bearer",
    }
