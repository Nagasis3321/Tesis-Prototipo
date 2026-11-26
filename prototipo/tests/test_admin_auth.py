"""Login administrador: JWT de acceso, refresco rotativo y APIs protegidas."""

from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.http.app import app
from prototipo.lab.auth import AuthError, hash_password, login, refresh_tokens, reset_auth_state, verify_password
from prototipo.lab.store import reset_store


@pytest.fixture
def raw_client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    return TestClient(app)


def test_password_hash_is_not_reversible():
    encoded = hash_password("clave-secreta")
    assert encoded.startswith("pbkdf2$")
    assert "clave-secreta" not in encoded
    assert verify_password("clave-secreta", encoded)
    assert not verify_password("otra", encoded)


def test_login_issues_jwt_and_refresh_rotates(raw_client):
    bad = raw_client.post("/v1/auth/login", json={"username": "admin", "password": "no"})
    assert bad.status_code == 401

    ok = raw_client.post("/v1/auth/login", json={"username": "admin", "password": "test-admin-pass"})
    assert ok.status_code == 200
    body = ok.json()
    assert body["token_type"] == "Bearer"
    assert body["access_token"].count(".") == 2
    assert body["refresh_token"]
    assert body["expires_in"] == 15 * 60

    me = raw_client.get("/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "admin"

    rotated = raw_client.post("/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert rotated.status_code == 200
    assert rotated.json()["access_token"] != body["access_token"]
    reused = raw_client.post("/v1/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert reused.status_code == 401


def test_admin_bundle_requires_bearer(raw_client):
    denied = raw_client.get("/v1/lab/bundle")
    assert denied.status_code == 401
    denied_stats = raw_client.get("/v1/lab/stats")
    assert denied_stats.status_code == 401
    denied_export = raw_client.get("/v1/lab/export/tecnicas.csv")
    assert denied_export.status_code == 401


def test_participant_identify_stays_public_and_does_not_leak(raw_client):
    first = raw_client.post(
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
    assert first.json()["created"] is True
    assert len(first.json()["state"]["participants"]) == 1

    miss = raw_client.post(
        "/v1/lab/identify",
        json={"email": "otro@ugd.edu.ar", "dni": "99999999", "create": False},
    )
    assert miss.status_code == 200
    assert miss.json()["found"] is False
    assert miss.json()["state"]["participants"] == []
    assert miss.json()["state"]["traces"] == []


def test_refresh_tokens_unit_rotation():
    reset_auth_state()
    tokens = login("admin", "test-admin-pass")
    again = refresh_tokens(tokens["refresh_token"])
    assert again["access_token"] != tokens["access_token"]
    with pytest.raises(AuthError):
        refresh_tokens(tokens["refresh_token"])


def test_multiple_admin_users_from_env(raw_client, monkeypatch):
    monkeypatch.setenv("TESIS_ADMIN_USERS", "Isaac:Elmisio123,mauricio:Elmisio123")
    reset_auth_state()

    for user in ("Isaac", "mauricio"):
        ok = raw_client.post("/v1/auth/login", json={"username": user, "password": "Elmisio123"})
        assert ok.status_code == 200, user
        body = ok.json()
        assert body["username"] == user
        me = raw_client.get(
            "/v1/auth/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["username"] == user

    bad = raw_client.post("/v1/auth/login", json={"username": "Isaac", "password": "wrong"})
    assert bad.status_code == 401
