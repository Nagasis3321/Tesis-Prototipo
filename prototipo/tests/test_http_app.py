"""Smoke del contrato HTTP v1 (sin ElMisio ni Groq)."""

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.http.app import app


@pytest.fixture
def client():
    return TestClient(app)


def test_health_and_phases(client):
    health = client.get("/v1/health").json()
    assert health["ok"] is True
    assert health["prompt_default"] == "off"
    assert health["release"] == "1.2"
    assert health["llm"] in {"echo", "claude", "haiku", "extractive"}
    phases = client.get("/v1/phases").json()
    assert phases["S1"]["in_container"] is True
    assert phases["S4"]["in_container"] is True
    assert phases["S6"]["in_container"] is False


def test_libraries_endpoint(client):
    body = client.get("/v1/libraries").json()
    ids = [phase["id"] for phase in body["phases"]]
    assert "S4" in ids and "S5" in ids
    planned_s5 = next(p for p in body["phases"] if p["id"] == "S5")["planned"]
    names = {item["name"] for item in planned_s5}
    assert any("llmlingua" in n.lower() for n in names)


def test_chat_runs_s1_s4_without_building_prompt(client):
    payload = client.post(
        "/v1/chat",
        json={
            "message": "¿horario RENAPER?",
            "history": [{"role": "user", "content": "Hola"}, {"role": "assistant", "content": "Decime"}],
        },
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["prompt_built"] is False
    assert body["generate"] is False
    assert "horario RENAPER" in body["phases"]["S1"]["text"]
    assert body["phases"]["S1"]["history_turns"] == 2
    assert body["phases"]["S2"]["query_tokens"] > 0
    assert "index" in body["phases"]["S3"]
    assert "retrieved" in body["phases"]["S4"]
    assert body["reply"]
    assert body["conversation_id"] is not None
    assert body["mode"] == "context"
    assert body["needs_rating"] is True


def test_legacy_chat_question_alias(client):
    payload = client.post(
        "/chat",
        json={"question": "¿horario RENAPER?", "history": []},
    )
    assert payload.status_code == 200
    assert payload.json()["prompt_built"] is False


def test_empty_message_rejected(client):
    payload = client.post("/v1/chat", json={"message": "  ", "history": []})
    assert payload.status_code == 422


def test_runtime_probe_shape(client):
    body = client.get("/v1/runtime").json()
    assert "ok" in body
    assert "packages" in body
    assert "fastapi" in body["packages"]
    assert "knowledge" in body


def test_knowledge_endpoint_lists_elmisio_pdfs(client):
    body = client.get("/v1/knowledge").json()
    assert body["ok"] is True
    assert body["documents"] >= 9
    assert body["faiss_files"] > 0


def test_prompts_endpoint_lists_topics_and_question_models(client):
    body = client.get("/v1/prompts").json()
    assert body["n_topics"] == 9
    assert body["n_questions"] >= 30
    assert body["topics"][0]["id"] == "renaper"
    assert any(row["id"] == "Q01" for row in body["questions"])
