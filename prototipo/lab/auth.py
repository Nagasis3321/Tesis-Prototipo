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
# username -> pbkdf2 hash (incluye el admin legacy TESIS_ADMIN_USER/PASSWORD)
_ACCOUNT_HASHES: dict[str, str] | None = None


def _rounds() -> int:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return 2_000
    raw = (os.environ.get("TESIS_PBKDF2_ROUNDS") or "").strip()
    return int(raw) if raw.isdigit() else PBKDF2_ROUNDS


class AuthError(Exception):
    def __init__(
        self,
        message: str = "",
        status_code: int | None = None,
        *,
        code: str | None = None,
        hint: str | None = None,
        where: str | None = None,
    ) -> None:
        if code:
            from prototipo.core.error_catalog import ERRORS

            edef = ERRORS.get(code)
            if edef is not None:
                message = message or edef.message
                if status_code is None:
                    status_code = edef.status
                if hint is None:
                    hint = edef.hint
                if where is None:
                    where = edef.where
        if status_code is None:
            status_code = 401
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.hint = hint or ""
        self.where = where or ""


def reset_auth_state() -> None:
    global _PASSWORD_HASH, _ACCOUNT_HASHES
    _REFRESH.clear()
    _PASSWORD_HASH = None
    _ACCOUNT_HASHES = None
    try:
        from prototipo.data import keys
        from prototipo.data.cache.factory import get_cache

        cache = get_cache()
        for key in cache.keys(f"{keys.AUTH_REFRESH}:*"):
            cache.delete(key)
    except Exception:
        pass


def admin_username() -> str:
    """Usuario admin principal (compat). Preferí ``admin_usernames()`` si hay varios."""
    load_secrets()
    names = admin_usernames()
    if names:
        return names[0]
    return (os.environ.get("TESIS_ADMIN_USER") or "admin").strip() or "admin"


def admin_usernames() -> list[str]:
    return list(_admin_accounts().keys())


def jwt_secret() -> str:
    load_secrets()
    secret = (os.environ.get("TESIS_JWT_SECRET") or "").strip()
    if len(secret) < 16:
        raise AuthError(code="AUTH_JWT_SECRET_MISSING")
    return secret


def _parse_admin_users_env(raw: str) -> dict[str, str]:
    """Parsea ``user:pass,user2:pass2`` (coma o salto de línea)."""
    out: dict[str, str] = {}
    for chunk in raw.replace("\n", ",").split(","):
        piece = chunk.strip()
        if not piece or ":" not in piece:
            continue
        user, password = piece.split(":", 1)
        user = user.strip()
        password = password.strip()
        if user and password:
            out[user] = password
    return out


def _admin_accounts() -> dict[str, str]:
    """Mapa username → hash PBKDF2. Soporta varios admins vía ``TESIS_ADMIN_USERS``."""
    global _ACCOUNT_HASHES, _PASSWORD_HASH
    if _ACCOUNT_HASHES is not None:
        return _ACCOUNT_HASHES
    load_secrets()
    accounts: dict[str, str] = {}

    multi = (os.environ.get("TESIS_ADMIN_USERS") or "").strip()
    if multi:
        for user, password in _parse_admin_users_env(multi).items():
            accounts[user] = hash_password(password)

    legacy_user = (os.environ.get("TESIS_ADMIN_USER") or "admin").strip() or "admin"
    preset = (os.environ.get("TESIS_ADMIN_PASSWORD_HASH") or "").strip()
    raw = (os.environ.get("TESIS_ADMIN_PASSWORD") or "").strip()
    if preset:
        accounts.setdefault(legacy_user, preset)
        _PASSWORD_HASH = preset
    elif raw:
        encoded = hash_password(raw)
        accounts.setdefault(legacy_user, encoded)
        _PASSWORD_HASH = encoded

    if not accounts:
        raise AuthError(code="AUTH_LOGIN_ADMIN_NOT_CONFIGURED")
    _ACCOUNT_HASHES = accounts
    return accounts


def _password_hash() -> str:
    """Hash del admin principal (compat con código viejo / tests)."""
    global _PASSWORD_HASH
    if _PASSWORD_HASH:
        return _PASSWORD_HASH
    accounts = _admin_accounts()
    primary = admin_username()
    encoded = accounts.get(primary) or next(iter(accounts.values()))
    _PASSWORD_HASH = encoded
    return encoded


def _is_admin_username(username: str) -> bool:
    user = (username or "").strip()
    if not user:
        return False
    for known in _admin_accounts():
        if hmac.compare_digest(user, known):
            return True
    return False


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
    invalid = "AUTH_REFRESH_INVALID" if expected_typ == "refresh" else "AUTH_TOKEN_INVALID"
    expired = "AUTH_REFRESH_EXPIRED" if expected_typ == "refresh" else "AUTH_SESSION_EXPIRED"
    parts = (token or "").split(".")
    if len(parts) != 3:
        raise AuthError(code=invalid)
    header_b, claims_b, sig_b = parts
    msg = f"{header_b}.{claims_b}".encode()
    expected = hmac.new(jwt_secret().encode("utf-8"), msg, hashlib.sha256).digest()
    try:
        given = _b64url_decode(sig_b)
    except Exception as exc:
        raise AuthError(code=invalid) from exc
    if not hmac.compare_digest(expected, given):
        raise AuthError(code=invalid)
    try:
        payload = json.loads(_b64url_decode(claims_b))
    except Exception as exc:
        raise AuthError(code=invalid) from exc
    if payload.get("typ") != expected_typ:
        raise AuthError(code=invalid)
    if int(payload.get("exp") or 0) < int(time.time()):
        raise AuthError(code=expired)
    return payload


def _refresh_store(jti: str, username: str, ttl_sec: int) -> None:
    """Memoria + Redis: el refresh sobrevive restart/multi-worker si hay cache."""
    _REFRESH[jti] = {"sub": username, "exp": time.time() + ttl_sec}
    try:
        from prototipo.data import keys
        from prototipo.data.cache.factory import get_cache

        get_cache().set(keys.auth_refresh(jti), username, ttl_sec)
    except Exception:
        pass


def _refresh_take(jti: str) -> Optional[dict[str, Any]]:
    rec = _REFRESH.pop(jti, None)
    try:
        from prototipo.data import keys
        from prototipo.data.cache.factory import get_cache

        cache = get_cache()
        key = keys.auth_refresh(jti)
        username = cache.get(key)
        cache.delete(key)
        if username:
            return {"sub": username, "exp": time.time() + max(1, REFRESH_TTL_SEC)}
    except Exception:
        pass
    return rec


def _refresh_drop(jti: str) -> None:
    _REFRESH.pop(jti, None)
    try:
        from prototipo.data import keys
        from prototipo.data.cache.factory import get_cache

        get_cache().delete(keys.auth_refresh(jti))
    except Exception:
        pass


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
    _refresh_store(jti, username, REFRESH_TTL_SEC)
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
        raise AuthError(code="AUTH_LOGIN_MISSING_FIELDS")
    accounts = _admin_accounts()
    matched: str | None = None
    for known, encoded in accounts.items():
        if hmac.compare_digest(user, known):
            matched = known
            if not verify_password(password, encoded):
                raise AuthError(code="AUTH_LOGIN_BAD_CREDENTIALS")
            break
    if matched is None:
        verify_password(password, hash_password("invalid"))
        raise AuthError(code="AUTH_LOGIN_BAD_CREDENTIALS")
    return issue_tokens(matched)


def refresh_tokens(refresh_token: str) -> dict[str, Any]:
    payload = decode_jwt(refresh_token, expected_typ="refresh")
    jti = str(payload.get("jti") or "")
    rec = _refresh_take(jti)
    if rec is None:
        raise AuthError(code="AUTH_REFRESH_INVALID")
    if rec["exp"] < time.time():
        raise AuthError(code="AUTH_REFRESH_EXPIRED")
    username = str(payload.get("sub") or rec.get("sub") or "")
    if not _is_admin_username(username):
        raise AuthError(code="AUTH_REFRESH_INVALID")
    return issue_tokens(username)


def revoke_refresh(refresh_token: str) -> None:
    try:
        payload = decode_jwt(refresh_token, expected_typ="refresh")
    except AuthError:
        return
    jti = str(payload.get("jti") or "")
    _refresh_drop(jti)


def require_access(token: Optional[str]) -> str:
    if not token:
        raise AuthError(code="AUTH_TOKEN_MISSING")
    payload = decode_jwt(token, expected_typ="access")
    username = str(payload.get("sub") or "")
    if not _is_admin_username(username):
        raise AuthError(code="AUTH_TOKEN_INVALID")
    return username
