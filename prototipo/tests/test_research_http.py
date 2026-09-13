"""HTTP tesista: P1/P2/P3, instancias, auditoría y compare ciego."""

from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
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
    reset_store(tmp_path / "lab.json")
    tokens = login("admin", "test-admin-pass")
    api = TestClient(app)
    api.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    return api


def _seed_ragas(store):
    store.upsert_ragas_scores(
        [
            {
                "score_id": "RG-I",
                "run_id": "run-seed",
                "query_hash": "qhash1",
                "technique_id": "identity",
                "order_index": 0,
                "question": "¿horario RENAPER?",
                "answer": "De 8 a 14.",
                "compressed_context": "horario 8 a 14",
                "status": "ready",
                "source": "stub",
                "faithfulness": 0.9,
                "answer_relevancy": 0.8,
                "context_precision": 0.7,
                "tokens_pre": 200,
                "tokens_post": 200,
                "t_comp_ms": 1,
                "t_inf_ms": 40,
                "at": "2026-09-13T12:00:00Z",
            },
            {
                "score_id": "RG-T",
                "run_id": "run-seed",
                "query_hash": "qhash1",
                "technique_id": "truncate_chars",
                "order_index": 1,
                "question": "¿horario RENAPER?",
                "answer": "8 a 14.",
                "compressed_context": "8 a 14",
                "status": "ready",
                "source": "stub",
                "faithfulness": 0.6,
                "answer_relevancy": 0.5,
                "context_precision": 0.4,
                "tokens_pre": 200,
                "tokens_post": 80,
                "t_comp_ms": 8,
                "t_inf_ms": 30,
                "at": "2026-09-13T12:00:01Z",
            },
        ]
    )


def test_research_empty_ok(client):
    for path in (
        "/v1/lab/research/p1",
        "/v1/lab/research/p2",
        "/v1/lab/research/p3",
        "/v1/lab/research/instances",
    ):
        payload = client.get(path)
        assert payload.status_code == 200, path
        body = payload.json()
        assert body.get("schema")
        if path.endswith("p1"):
            assert body.get("points") == [] or body.get("n") == 0 or not body.get("points")
        if path.endswith("p2"):
            rows = body.get("rows") or []
            assert rows == [] or all(int(row.get("n") or 0) == 0 for row in rows) or body.get("n") == 0
        if path.endswith("p3"):
            assert body.get("ranks") == [] or body.get("spearman_rho") in (None, 0)
        if path.endswith("instances"):
            rows = body.get("rows") or body.get("instances") or []
            assert rows == [] or body.get("n") == 0


def test_research_index_and_export(client):
    index = client.get("/v1/lab/research")
    assert index.status_code == 200
    body = index.json()
    assert "p1" in body and "p2" in body and "p3" in body
    assert "dashboard" in body
    csv_body = client.get("/v1/lab/export/research.csv")
    assert csv_body.status_code == 200
    assert "question" in csv_body.text or "technique_id" in csv_body.text


def test_research_seeded_p1_p2(client):
    from prototipo.lab.store import get_store

    _seed_ragas(get_store())
    p1 = client.get("/v1/lab/research/p1")
    assert p1.status_code == 200
    body = p1.json()
    assert body.get("schema")
    techs = {row.get("technique_id") for row in body.get("points") or []}
    techs |= {row.get("technique_id") for row in body.get("by_technique") or []}
    assert "identity" in techs
    assert "truncate_chars" in techs

    p2 = client.get("/v1/lab/research/p2")
    assert p2.status_code == 200
    pipelines = {row.get("pipeline") for row in p2.json().get("rows") or []}
    assert "identity" in pipelines
    assert "truncate_chars" in pipelines


def test_research_audit_unknown(client):
    payload = client.get("/v1/lab/research/audit/no-existe")
    assert payload.status_code == 404


def test_research_requires_admin(tmp_path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    from prototipo.lab.auth import reset_auth_state

    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    public = TestClient(app)
    denied = public.get("/v1/lab/research/p1")
    assert denied.status_code in {401, 403}
    denied_dash = public.get("/v1/lab/research/dashboard")
    assert denied_dash.status_code in {401, 403}


def test_compare_answers_are_blind(client):
    payload = client.post(
        "/v1/compare",
        json={
            "message": "¿Cuál es el horario de inscripción?",
            "history": [],
            "techniques": ["identity", "truncate_chars"],
        },
    )
    assert payload.status_code == 200
    for item in payload.json()["answers"]:
        for hidden in ("tokens_in", "tokens_out", "latency_ms", "ragas", "technique_id"):
            assert hidden not in item
        assert item["label"] in {"A", "B"}
        assert "answer" in item


def test_research_dashboard_http(client):
    empty = client.get("/v1/lab/research/dashboard")
    assert empty.status_code == 200
    body = empty.json()
    assert body.get("schema") == "tesis.research.dashboard.v1"
    assert "view1" in body and "view5" in body

    from prototipo.lab.store import get_store

    _seed_ragas(get_store())
    seeded = client.get("/v1/lab/research/dashboard", params={"organismo": "RENAPER"})
    assert seeded.status_code == 200
    payload = seeded.json()
    assert payload["n_instances"] >= 1
    techs = {row.get("technique_id") for row in payload.get("view1", {}).get("table") or []}
    assert "identity" in techs

    missing = client.get("/v1/lab/research/dashboard/side-by-side")
    assert missing.status_code == 400
    unknown = client.get("/v1/lab/research/dashboard/inspect/no-existe")
    assert unknown.status_code == 404
    card = client.get("/v1/lab/research/dashboard/inspect/RG-I")
    assert card.status_code == 200
    assert card.json().get("technique_id") == "identity"

    cfg = client.get("/v1/lab/research/dashboard/config.json")
    assert cfg.status_code == 200
    assert cfg.json().get("schema") == "elmisio.pipeline_config.v1"
    assert "pipeline_config.json" in cfg.headers.get("content-disposition", "")
