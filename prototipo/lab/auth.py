"""Autenticación de administradores: contraseña con PBKDF2 y JWT HS256.

El participante no usa esto. Las rutas de campo (identify, chat, Likert) siguen públicas.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Optional

from prototipo.secrets import load_secrets

ACCESS_TTL_SEC = 15 * 60
REFRESH_TTL_SEC = 7 * 24 * 60 * 60
PBKDF2_ROUNDS = 120_000
_REFRESH: dict[str, dict[str, Any]] = {}
_PASSWORD_HASH: str | None = None


def _rounds() -> int:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return 2_000
    raw = (os.environ.get("TESIS_PBKDF2_ROUNDS") or "").strip()
    return int(raw) if raw.isdigit() else PBKDF2_ROUNDS


class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


def reset_auth_state() -> None:
    global _PASSWORD_HASH
    _REFRESH.clear()
    _PASSWORD_HASH = None


def admin_username() -> str:
    load_secrets()
    return (os.environ.get("TESIS_ADMIN_USER") or "admin").strip() or "admin"


def jwt_secret() -> str:
    load_secrets()
    secret = (os.environ.get("TESIS_JWT_SECRET") or "").strip()
    if len(secret) < 16:
        raise AuthError("Falta TESIS_JWT_SECRET (mínimo 16 caracteres).", 503)
    return secret


def _password_hash() -> str:
    global _PASSWORD_HASH
    if _PASSWORD_HASH:
        return _PASSWORD_HASH
    load_secrets()
    preset = (os.environ.get("TESIS_ADMIN_PASSWORD_HASH") or "").strip()
    if preset:
        _PASSWORD_HASH = preset
        return preset
    raw = (os.environ.get("TESIS_ADMIN_PASSWORD") or "").strip()
    if not raw:
        raise AuthError("Administración no configurada: falta TESIS_ADMIN_PASSWORD.", 503)
    _PASSWORD_HASH = hash_password(raw)
    return _PASSWORD_HASH


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    rounds = _rounds()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return f"pbkdf2${rounds}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        kind, rounds_s, salt_hex, digest_hex = encoded.split("$", 3)
    except ValueError:
        return False
    if kind != "pbkdf2":
        return False
    rounds = int(rounds_s)
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(digest_hex)
    got = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return hmac.compare_digest(got, expected)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def encode_jwt(payload: dict[str, Any], *, ttl_sec: int) -> str:
    now = int(time.time())
    body = {**payload, "iat": now, "exp": now + ttl_sec}
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    claims = _b64url(json.dumps(body, separators=(",", ":")).encode())
    msg = f"{header}.{claims}".encode()
    sig = hmac.new(jwt_secret().encode("utf-8"), msg, hashlib.sha256).digest()
    return f"{header}.{claims}.{_b64url(sig)}"


def decode_jwt(token: str, *, expected_typ: str) -> dict[str, Any]:
    parts = (token or "").split(".")
    if len(parts) != 3:
        raise AuthError("Token inválido.")
    header_b, claims_b, sig_b = parts
    msg = f"{header_b}.{claims_b}".encode()
    expected = hmac.new(jwt_secret().encode("utf-8"), msg, hashlib.sha256).digest()
    try:
        given = _b64url_decode(sig_b)
    except Exception as exc:
        raise AuthError("Token inválido.") from exc
    if not hmac.compare_digest(expected, given):
        raise AuthError("Token inválido.")
    try:
        payload = json.loads(_b64url_decode(claims_b))
    except Exception as exc:
        raise AuthError("Token inválido.") from exc
    if payload.get("typ") != expected_typ:
        raise AuthError("Token inválido.")
    if int(payload.get("exp") or 0) < int(time.time()):
        raise AuthError("La sesión expiró. Volvé a ingresar.")
    return payload


def issue_tokens(username: str) -> dict[str, Any]:
    jti = secrets.token_urlsafe(24)
    access = encode_jwt(
        {
            "sub": username,
            "role": "admin",
            "typ": "access",
            "jti": secrets.token_urlsafe(12),
        },
        ttl_sec=ACCESS_TTL_SEC,
    )
    refresh = encode_jwt(
        {"sub": username, "role": "admin", "typ": "refresh", "jti": jti},
        ttl_sec=REFRESH_TTL_SEC,
    )
    _REFRESH[jti] = {"sub": username, "exp": time.time() + REFRESH_TTL_SEC}
    return {
        "token_type": "Bearer",
        "access_token": access,
        "refresh_token": refresh,
        "expires_in": ACCESS_TTL_SEC,
        "username": username,
    }


def login(username: str, password: str) -> dict[str, Any]:
    user = (username or "").strip()
    if not user or not password:
        raise AuthError("Hacen falta usuario y contraseña.")
    if not hmac.compare_digest(user, admin_username()):
        verify_password(password, hash_password("invalid"))
        raise AuthError("Usuario o contraseña incorrectos.")
    if not verify_password(password, _password_hash()):
        raise AuthError("Usuario o contraseña incorrectos.")
    return issue_tokens(user)


def refresh_tokens(refresh_token: str) -> dict[str, Any]:
    payload = decode_jwt(refresh_token, expected_typ="refresh")
    jti = str(payload.get("jti") or "")
    rec = _REFRESH.pop(jti, None)
    if rec is None:
        raise AuthError("El refresco ya no es válido. Iniciá sesión de nuevo.")
    if rec["exp"] < time.time():
        raise AuthError("El refresco expiró. Iniciá sesión de nuevo.")
    username = str(payload.get("sub") or rec.get("sub") or "")
    if username != admin_username():
        raise AuthError("El refresco ya no es válido. Iniciá sesión de nuevo.")
    return issue_tokens(username)


def revoke_refresh(refresh_token: str) -> None:
    try:
        payload = decode_jwt(refresh_token, expected_typ="refresh")
    except AuthError:
        return
    jti = str(payload.get("jti") or "")
    _REFRESH.pop(jti, None)


def require_access(token: Optional[str]) -> str:
    if not token:
        raise AuthError("Hace falta iniciar sesión de administrador.")
    payload = decode_jwt(token, expected_typ="access")
    username = str(payload.get("sub") or "")
    if username != admin_username():
        raise AuthError("Hace falta iniciar sesión de administrador.")
    return username
