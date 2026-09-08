"""Contrato v1: catálogo S5 y comparación ciega (hasta 3 respuestas)."""

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.http.app import app


@pytest.fixture
def client():
    return TestClient(app)


def test_catalog_lists_techniques_sequences_and_eval_types(client):
    body = client.get("/v1/catalog").json()
    ids = {item["id"] for item in body["techniques"]}
    assert "identity" in ids
    assert "truncate_chars" in ids
    assert "pruning" in ids
    seqs = {item["id"] for item in body["sequences"]}
    assert "rerank_then_truncate" in seqs
    assert body["max_parallel"] == 3
    eval_ids = [item["id"] for item in body["eval_types"]]
    assert eval_ids == ["likert", "compare"]


def test_chat_applies_selected_method(client):
    payload = client.post(
        "/v1/chat",
        json={"message": "¿horario RENAPER?", "history": [], "method_id": "identity"},
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["method_id"] == "identity"
    assert body["method_kind"] == "technique"
    assert body["prompt_built"] is False


def test_chat_rejects_unknown_method(client):
    payload = client.post(
        "/v1/chat",
        json={"message": "¿horario?", "history": [], "method_id": "no_existe"},
    )
    assert payload.status_code == 400


def test_compare_returns_up_to_three_blind_answers(client):
    payload = client.post(
        "/v1/compare",
        json={
            "message": "¿Cuál es el horario de inscripción?",
            "history": [],
            "techniques": ["identity", "truncate_chars", "pruning"],
        },
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["technique_count"] == 3
    assert [item["label"] for item in body["answers"]] == ["A", "B", "C"]
    for item in body["answers"]:
        assert "technique_id" not in item
        assert item["answer"]
        assert isinstance(item["latency_ms"], int)
        assert item["latency_ms"] >= 0
    cid = body["conversation_id"]
    choice = client.post(
        "/v1/compare/choice",
        json={"conversation_id": cid, "choice": "B"},
    )
    assert choice.status_code == 200
    picked = choice.json()
    assert picked["choice"] == "B"
    assert picked["technique_id"] == "truncate_chars"
    assert picked["reveal"] == {
        "A": "identity",
        "B": "truncate_chars",
        "C": "pruning",
    }


def test_compare_greeting_does_not_dump_knowledge_base(client):
    payload = client.post(
        "/v1/compare",
        json={
            "message": "Hola",
            "history": [],
            "techniques": ["identity", "truncate_chars", "pruning"],
        },
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["technique_count"] == 3
    for item in body["answers"]:
        text = item["answer"]
        assert "ElMisio" in text
        assert len(text) < 400
        assert "IMUSA" not in text
        assert "Carta Orgánica" not in text
        assert "cuadros tarifarios" not in text.lower()


def test_compare_accepts_question_and_history(client):
    payload = client.post(
        "/v1/compare",
        json={
            "message": "¿y el horario?",
            "history": [
                {"role": "user", "content": "¿Cómo tramito el DNI?"},
                {"role": "assistant", "content": "Por RENAPER."},
            ],
            "techniques": ["identity"],
        },
    )
    assert payload.status_code == 200
    body = payload.json()
    assert body["question"] == "¿y el horario?"
    assert body["technique_count"] == 1
    assert body["answers"][0]["answer"]


def test_compare_rejects_more_than_three_techniques(client):
    payload = client.post(
        "/v1/compare",
        json={
            "message": "¿horario?",
            "techniques": ["identity", "truncate_chars", "pruning", "rerank"],
        },
    )
    assert payload.status_code == 422
