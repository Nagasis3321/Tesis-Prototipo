"""Fuerza errores y verifica detail.{code,message,where,hint} (catálogo canónico)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.core.api_errors import (
    ApiError,
    api_error,
    http_exception_from_api,
    map_prototipo_error,
)
from prototipo.core.error_catalog import ALL_ERRORS, ERRORS, build_detail
from prototipo.core.exceptions import (
    EmptyTechniquesError,
    KnowledgeBaseMissingError,
    TooManyTechniquesError,
    UnknownComponentError,
    UnknownMethodError,
    UnknownSequenceError,
    UnsupportedRepresentationError,
)
from prototipo.http.app import app
from prototipo.lab.auth import encode_jwt, login, reset_auth_state
from prototipo.lab.store import reset_store

# ≥45 códigos canónicos forzados (mapper y/o HTTP).
FORCED_CODES = (
    "AUTH_LOGIN_MISSING_FIELDS",
    "AUTH_LOGIN_BAD_CREDENTIALS",
    "AUTH_TOKEN_MISSING",
    "AUTH_TOKEN_INVALID",
    "AUTH_SESSION_EXPIRED",
    "AUTH_REFRESH_INVALID",
    "AUTH_REFRESH_EXPIRED",
    "AUTH_JWT_SECRET_MISSING",
    "AUTH_LOGIN_ADMIN_NOT_CONFIGURED",
    "AUTH_ME_UNAUTHORIZED",
    "AUTH_REFRESH_MISSING",
    "LAB_IDENTIFY_MISSING_EMAIL_DNI",
    "LAB_IDENTIFY_MISSING_NAME",
    "LAB_PROFILE_DNI_DUPLICATE",
    "LAB_IDENTIFY_EXCLUDED",
    "LAB_PARTICIPANT_NOT_FOUND",
    "LAB_PROFILE_MISSING_NAME_DNI",
    "LAB_PROTOCOL_FROZEN",
    "LAB_LIKERT_OUT_OF_RANGE",
    "LAB_FEEDBACK_OVERALL_OUT_OF_RANGE",
    "LAB_GOLD_PROMPT_MISSING",
    "LAB_METRICS_TECHNIQUE_NOT_FOUND",
    "SEC_IP_REQUIRED",
    "SEC_IP_NOT_BLOCKED",
    "SEC_IP_BLOCKED",
    "CHAT_EMPTY_QUERY",
    "CHAT_UNKNOWN_METHOD",
    "CHAT_UNKNOWN_SEQUENCE",
    "COMPARE_TECHNIQUES_TOO_MANY",
    "COMPARE_TECHNIQUES_EMPTY_CORE",
    "INFRA_KB_MISSING",
    "COMPARE_TECHNIQUES_MISSING",
    "COMPARE_RUN_NOT_FOUND",
    "COMPARE_BLIND_NOT_FOUND",
    "COMPARE_MODEL_FAILED",
    "INFRA_UNSUPPORTED_REPRESENTATION",
    "INFRA_UNKNOWN_COMPONENT",
    "INFRA_REQUIRES_QUERY",
    "RESEARCH_MODULE_PENDING",
    "RESEARCH_RUNS_NOT_FOUND",
    "RESEARCH_AUDIT_FICHA_MISSING",
    "RESEARCH_QUERY_HASH_REQUIRED",
    "RESEARCH_RAGAS_INSTANCE_NOT_FOUND",
    "INFRA_DB_DOWN",
    "FE_NETWORK_ERROR",
    "FE_TIMEOUT",
    "FE_FLOW_CHAT_LOAD",
    "FE_FLOW_COMPARE_LOAD",
    "LAB_ASSIGN_FAILED",
    "VAL_REQUEST_BODY_INVALID",
    "VAL_COMPARE_MAX_TECHNIQUES",
    "HTTP_METHOD_NOT_ALLOWED",
    "HTTP_NOT_FOUND",
    "INFRA_INTERNAL_ERROR",
)


def _assert_detail(detail, code: str) -> None:
    assert isinstance(detail, dict), f"detail debe ser dict para {code}, got {detail!r}"
    assert detail.get("code") == code, f"esperaba {code}, got {detail.get('code')!r}"
    assert "message" in detail and str(detail["message"]).strip(), f"message vacío en {code}"
    assert "where" in detail, f"falta where en {code}"


def _assert_api_http(exc, code: str) -> None:
    entry = ERRORS[code]
    expected = entry.status if entry.status != 0 else 502
    assert exc.status_code == expected
    _assert_detail(exc.detail, code)


@pytest.fixture
def raw_client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def admin_client(raw_client, monkeypatch):
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    reset_auth_state()
    tokens = login("admin", "test-admin-pass")
    raw_client.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    return raw_client


@pytest.mark.parametrize("code", FORCED_CODES)
def test_api_error_mapper_emite_contrato(code: str):
    assert code in ERRORS
    exc = http_exception_from_api(ApiError(code, where=f"TEST {code}"))
    _assert_api_http(exc, code)
    assert exc.detail["where"] == f"TEST {code}"


def test_catalog_forced_codes_count():
    assert len(FORCED_CODES) >= 45
    assert len(set(FORCED_CODES)) == len(FORCED_CODES)
    assert len(ALL_ERRORS) >= 45
    missing = [c for c in FORCED_CODES if c not in ERRORS]
    assert not missing, missing


def test_mapper_from_core_exceptions():
    cases = [
        (UnknownMethodError("xyz"), "CHAT_UNKNOWN_METHOD"),
        (UnknownSequenceError("seq-x"), "CHAT_UNKNOWN_SEQUENCE"),
        (TooManyTechniquesError(5), "COMPARE_TECHNIQUES_TOO_MANY"),
        (EmptyTechniquesError(), "COMPARE_TECHNIQUES_EMPTY_CORE"),
        (KnowledgeBaseMissingError("/tmp/kb"), "INFRA_KB_MISSING"),
        (UnsupportedRepresentationError("EMBEDDINGS", "groq"), "INFRA_UNSUPPORTED_REPRESENTATION"),
        (UnknownComponentError("gate", "deny_all_x"), "INFRA_UNKNOWN_COMPONENT"),
    ]
    for exc, code in cases:
        mapped = map_prototipo_error(exc)
        assert mapped.code == code
        http = http_exception_from_api(mapped)
        _assert_detail(http.detail, code)


def test_http_auth_login_missing_and_bad(raw_client):
    missing = raw_client.post("/v1/auth/login", json={"username": "", "password": ""})
    assert missing.status_code == ERRORS["AUTH_LOGIN_MISSING_FIELDS"].status
    _assert_detail(missing.json()["detail"], "AUTH_LOGIN_MISSING_FIELDS")

    bad = raw_client.post("/v1/auth/login", json={"username": "admin", "password": "no"})
    assert bad.status_code == 401
    _assert_detail(bad.json()["detail"], "AUTH_LOGIN_BAD_CREDENTIALS")


def test_http_auth_token_missing_invalid_me(raw_client):
    denied = raw_client.get("/v1/lab/bundle")
    assert denied.status_code == 401
    _assert_detail(denied.json()["detail"], "AUTH_TOKEN_MISSING")

    me = raw_client.get("/v1/auth/me")
    assert me.status_code == 401
    _assert_detail(me.json()["detail"], "AUTH_TOKEN_MISSING")

    bogus = raw_client.get("/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bogus.status_code == 401
    _assert_detail(bogus.json()["detail"], "AUTH_TOKEN_INVALID")


def test_http_auth_session_expired(raw_client, monkeypatch):
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    reset_auth_state()
    token = encode_jwt(
        {"sub": "admin", "role": "admin", "typ": "access", "jti": "exp-test"},
        ttl_sec=-5,
    )
    time.sleep(0.05)
    resp = raw_client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401
    _assert_detail(resp.json()["detail"], "AUTH_SESSION_EXPIRED")


def test_http_auth_refresh_invalid(raw_client):
    ok = raw_client.post("/v1/auth/login", json={"username": "admin", "password": "test-admin-pass"})
    assert ok.status_code == 200
    refresh = ok.json()["refresh_token"]
    again = raw_client.post("/v1/auth/refresh", json={"refresh_token": refresh})
    assert again.status_code == 200
    reused = raw_client.post("/v1/auth/refresh", json={"refresh_token": refresh})
    assert reused.status_code == 401
    _assert_detail(reused.json()["detail"], "AUTH_REFRESH_INVALID")


def test_http_auth_refresh_expired_and_me_via_api_error():
    for code in ("AUTH_REFRESH_EXPIRED", "AUTH_ME_UNAUTHORIZED", "AUTH_REFRESH_MISSING"):
        http = http_exception_from_api(api_error(code, where=f"force/{code}"))
        _assert_api_http(http, code)


def test_http_auth_jwt_secret_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "corto")
    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post("/v1/auth/login", json={"username": "admin", "password": "test-admin-pass"})
    assert resp.status_code == 503
    _assert_detail(resp.json()["detail"], "AUTH_JWT_SECRET_MISSING")


def test_http_auth_admin_not_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.delenv("TESIS_ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("TESIS_ADMIN_PASSWORD_HASH", raising=False)
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post("/v1/auth/login", json={"username": "admin", "password": "x"})
    assert resp.status_code == 503
    _assert_detail(resp.json()["detail"], "AUTH_LOGIN_ADMIN_NOT_CONFIGURED")


def test_http_lab_identify_and_profile(admin_client):
    miss = admin_client.post("/v1/lab/identify", json={"email": "", "dni": "", "create": False})
    assert miss.status_code == 400
    _assert_detail(miss.json()["detail"], "LAB_IDENTIFY_MISSING_EMAIL_DNI")

    no_name = admin_client.post(
        "/v1/lab/identify",
        json={"email": "a@ugd.edu.ar", "dni": "30111222", "create": True},
    )
    assert no_name.status_code == 400
    _assert_detail(no_name.json()["detail"], "LAB_IDENTIFY_MISSING_NAME")

    first = admin_client.post(
        "/v1/lab/identify",
        json={
            "email": "ana@ugd.edu.ar",
            "dni": "30111222",
            "first_name": "Ana",
            "last_name": "Pérez",
            "create": True,
        },
    )
    assert first.status_code == 200
    second = admin_client.post(
        "/v1/lab/identify",
        json={
            "email": "lucia@ugd.edu.ar",
            "dni": "40111222",
            "first_name": "Lucía",
            "last_name": "Ferreira",
            "create": True,
        },
    )
    pid = second.json()["state"]["current_id"]
    clash = admin_client.post(
        "/v1/lab/profile",
        json={"participant_id": pid, "first_name": "Lucía", "dni": "30111222"},
    )
    assert clash.status_code == 409
    _assert_detail(clash.json()["detail"], "LAB_PROFILE_DNI_DUPLICATE")

    invited = admin_client.post("/v1/lab/participants").json()
    bare_pid = invited["state"]["current_id"]
    incomplete = admin_client.post(
        "/v1/lab/profile",
        json={"participant_id": bare_pid, "role": "Estudiante"},
    )
    assert incomplete.status_code == 400
    _assert_detail(incomplete.json()["detail"], "LAB_PROFILE_MISSING_NAME_DNI")


def test_http_lab_excluded_likert_ip(admin_client):
    invited = admin_client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]

    created = admin_client.post(
        "/v1/lab/identify",
        json={
            "email": "exc@ugd.edu.ar",
            "dni": "50111222",
            "first_name": "Ex",
            "last_name": "Cluido",
            "create": True,
        },
    )
    assert created.status_code == 200
    epid = created.json()["state"]["current_id"]
    admin_client.post(f"/v1/lab/participants/{epid}/exclude", json={"reason": "QA"})
    again = admin_client.post(
        "/v1/lab/identify",
        json={"email": "exc@ugd.edu.ar", "dni": "50111222", "create": False},
    )
    assert again.status_code == 403
    _assert_detail(again.json()["detail"], "LAB_IDENTIFY_EXCLUDED")

    likert = admin_client.post(
        "/v1/lab/likert",
        json={"participant_id": pid, "utilidad": 0, "completitud": 9},
    )
    assert likert.status_code == 400
    _assert_detail(likert.json()["detail"], "LAB_LIKERT_OUT_OF_RANGE")

    bad_ip = admin_client.post("/v1/lab/security/block", json={"ip": "", "reason": "x"})
    assert bad_ip.status_code == 400
    _assert_detail(bad_ip.json()["detail"], "SEC_IP_REQUIRED")

    missing = admin_client.delete("/v1/lab/security/block/203.0.113.55")
    assert missing.status_code == 404
    _assert_detail(missing.json()["detail"], "SEC_IP_NOT_BLOCKED")

    blocked = admin_client.post(
        "/v1/lab/security/block",
        json={"ip": "203.0.113.9", "reason": "qa"},
    )
    assert blocked.status_code == 200
    denied = admin_client.get("/v1/lab/bundle", headers={"X-Forwarded-For": "203.0.113.9"})
    assert denied.status_code == 403
    _assert_detail(denied.json()["detail"], "SEC_IP_BLOCKED")


def test_http_lab_metrics_technique_not_found(admin_client):
    resp = admin_client.get("/v1/lab/metrics/techniques/no_existe_xyz")
    assert resp.status_code == 404
    _assert_detail(resp.json()["detail"], "LAB_METRICS_TECHNIQUE_NOT_FOUND")


def test_hard_codes_via_api_error_raise():
    hard = [
        "LAB_PARTICIPANT_NOT_FOUND",
        "LAB_PROTOCOL_FROZEN",
        "LAB_FEEDBACK_OVERALL_OUT_OF_RANGE",
        "LAB_GOLD_PROMPT_MISSING",
        "COMPARE_TECHNIQUES_MISSING",
        "COMPARE_RUN_NOT_FOUND",
        "COMPARE_BLIND_NOT_FOUND",
        "COMPARE_MODEL_FAILED",
        "RESEARCH_MODULE_PENDING",
        "RESEARCH_RUNS_NOT_FOUND",
        "RESEARCH_AUDIT_FICHA_MISSING",
        "RESEARCH_QUERY_HASH_REQUIRED",
        "RESEARCH_RAGAS_INSTANCE_NOT_FOUND",
        "INFRA_DB_DOWN",
        "INFRA_KB_MISSING",
        "INFRA_INTERNAL_ERROR",
        "HTTP_METHOD_NOT_ALLOWED",
        "HTTP_NOT_FOUND",
        "FE_NETWORK_ERROR",
        "FE_TIMEOUT",
        "FE_FLOW_CHAT_LOAD",
        "LAB_ASSIGN_FAILED",
        "CHAT_EMPTY_QUERY",
        "CHAT_UNKNOWN_METHOD",
        "COMPARE_TECHNIQUES_TOO_MANY",
        "COMPARE_TECHNIQUES_EMPTY_CORE",
    ]
    for code in hard:
        body = build_detail(code, where=f"force/{code}")
        _assert_detail(body, code)
        http = http_exception_from_api(ApiError(code, where=f"force/{code}"))
        _assert_api_http(http, code)


def test_http_method_not_allowed_on_identify_get(raw_client):
    """GET /identify debe ser 405 tipado, no VAL_REQUEST_BODY_INVALID."""
    resp = raw_client.get("/v1/lab/identify")
    assert resp.status_code == 405
    detail = resp.json()["detail"]
    _assert_detail(detail, "HTTP_METHOD_NOT_ALLOWED")
    assert "method not allowed" not in str(detail.get("message") or "").casefold()
    assert detail.get("hint")


def test_http_not_found_unknown_route(raw_client):
    resp = raw_client.get("/v1/lab/ruta-que-no-existe-xyz")
    assert resp.status_code == 404
    detail = resp.json()["detail"]
    _assert_detail(detail, "HTTP_NOT_FOUND")
    assert "not found" not in str(detail.get("message") or "").casefold()
