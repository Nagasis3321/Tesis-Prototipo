"""Contrato: session/metrics expone todas las consultas compare del participante.

El front reconstruye Paso 3 (chat) y Paso 4 (resumen) agrupando trazas por `query`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prototipo.http.app import app
from prototipo.lab.store import reset_store


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    from prototipo.lab.auth import login, reset_auth_state

    reset_auth_state()
    reset_store(tmp_path / "lab-session-rebuild.json")
    tokens = login("admin", "test-admin-pass")
    api = TestClient(app)
    api.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    return api


def test_session_metrics_exposes_all_compare_queries(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})

    questions = [
        "¿Cómo saco el DNI?",
        "¿Dónde renuevo la licencia?",
        "¿Qué trámites hay en ANSES?",
        "¿Cómo pido un turno en AFIP?",
        "¿Cuál es el costo del pasaporte?",
    ]
    techniques = ["identity", "truncate_chars", "pruning"]
    for question in questions:
        compared = client.post(
            "/v1/compare",
            json={
                "message": question,
                "history": [],
                "techniques": techniques,
                "participant_id": pid,
            },
        )
        assert compared.status_code == 200, compared.text
        body = compared.json()
        conv = body.get("conversation_id")
        assert body.get("answers"), body
        choice = client.post(
            "/v1/compare/choice",
            json={
                "conversation_id": conv,
                "choice": "A",
                "participant_id": pid,
            },
        )
        assert choice.status_code == 200, choice.text

    session = client.get("/v1/lab/session/metrics", params={"participant_id": pid}).json()
    traces = session["particular"]["traces"]
    assert len(traces) == len(questions) * len(techniques)

    unique_queries = {(row.get("query") or "").strip() for row in traces}
    assert unique_queries == set(questions)
    assert all(row.get("participant_id") == pid for row in traces)
    assert all(row.get("conversation_id") not in (None, "") for row in traces)
    assert all(
        (row.get("ragas") or {}).get("status")
        or ((row.get("metrics_json") or {}).get("ragas") or {}).get("status")
        for row in traces
    )

    again = client.get("/v1/lab/session/metrics", params={"participant_id": pid}).json()
    again_queries = {(row.get("query") or "").strip() for row in again["particular"]["traces"]}
    assert again_queries == set(questions)
