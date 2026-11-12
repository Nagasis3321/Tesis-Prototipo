"""POST /v1/compare/stream: SSE ciego con answer_delta antes de done."""

from __future__ import annotations

import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.http.app import app


@pytest.fixture
def client():
    return TestClient(app)


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.split("\n\n"):
        if not block.strip():
            continue
        name = None
        data = None
        for line in block.splitlines():
            if line.startswith("event:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data = json.loads(line.split(":", 1)[1].strip())
        if name and data is not None:
            events.append((name, data))
    return events


def test_compare_stream_emits_deltas_before_done(client):
    with client.stream(
        "POST",
        "/v1/compare/stream",
        json={
            "message": "¿Cuál es el horario de inscripción?",
            "history": [],
            "techniques": ["identity", "truncate_chars"],
        },
        headers={"Accept": "text/event-stream"},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in (resp.headers.get("content-type") or "")
        assert resp.headers.get("x-accel-buffering", "").lower() == "no"
        events = _parse_sse(resp.read().decode("utf-8"))

    names = [name for name, _ in events]
    assert "answer_delta" in names
    assert "answer_done" in names
    assert "meta" in names
    assert "done" in names
    assert names.index("answer_delta") < names.index("done")

    labels = set()
    for name, payload in events:
        if name in {"answer_delta", "answer_done"}:
            assert "technique_id" not in payload
            assert payload.get("label") in {"A", "B", "C"}
            labels.add(payload["label"])
        if name == "answer_delta":
            assert isinstance(payload.get("delta"), str)
            assert payload["delta"]
    assert labels == {"A", "B"}

    meta = next(payload for name, payload in events if name == "meta")
    assert meta.get("mode") == "context"
    assert meta.get("arms") == []
    assert meta.get("technique_count") == 2
    cid = meta.get("conversation_id")
    assert cid is not None

    done = next(payload for name, payload in events if name == "done")
    assert done.get("ok") is True

    choice = client.post(
        "/v1/compare/choice",
        json={"conversation_id": cid, "choice": "A"},
    )
    assert choice.status_code == 200
    body = choice.json()
    assert body["choice"] == "A"
    assert body["technique_id"] == "identity"
    assert body["reveal"]["A"] == "identity"
    assert body["reveal"]["B"] == "truncate_chars"
    assert {arm["label"] for arm in body.get("arms") or []} == {"A", "B"}


def test_compare_stream_rejects_more_than_three_techniques(client):
    payload = client.post(
        "/v1/compare/stream",
        json={
            "message": "¿horario?",
            "history": [],
            "techniques": ["identity", "truncate_chars", "pruning", "llmlingua"],
        },
    )
    assert payload.status_code == 422


def test_compare_stream_simple_mode(client):
    with client.stream(
        "POST",
        "/v1/compare/stream",
        json={
            "message": "hola",
            "history": [],
            "techniques": ["identity"],
        },
        headers={"Accept": "text/event-stream"},
    ) as resp:
        assert resp.status_code == 200
        events = _parse_sse(resp.read().decode("utf-8"))

    names = [name for name, _ in events]
    assert "done" in names
    meta = next(payload for name, payload in events if name == "meta")
    assert meta.get("mode") == "simple"
    assert meta.get("technique_count") == 0
    done = next(payload for name, payload in events if name == "done")
    assert done.get("ok") is True


def test_overlapped_texts_sse_starts_next_before_current_done():
    """Al ~65% de A ya deben aparecer deltas de B (no esperar answer_done A)."""
    from prototipo.http.compare import _iter_overlapped_texts_sse

    labels = ["A", "B"]
    texts = ["A" * 120, "B" * 120]
    raw = "".join(_iter_overlapped_texts_sse(labels, lambda i, _t=texts: _t[i]))
    events = _parse_sse(raw)
    first_b_delta = next(
        i
        for i, (name, payload) in enumerate(events)
        if name == "answer_delta" and payload.get("label") == "B"
    )
    a_done = next(
        i
        for i, (name, payload) in enumerate(events)
        if name == "answer_done" and payload.get("label") == "A"
    )
    assert first_b_delta < a_done
