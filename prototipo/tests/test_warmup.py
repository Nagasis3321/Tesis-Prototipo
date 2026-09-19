"""Precalentamiento S5/S4: en pytest no carga pesos ni KB."""

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.http.app import app
from prototipo.http.warmup import (
    models_ready,
    reset_warmup_for_tests,
    start_warmup,
    warm_models_now,
    warm_retrieval_stack_now,
    warmup_enabled,
    warmup_status,
)


def test_warmup_disabled_inside_pytest():
    reset_warmup_for_tests()
    assert warmup_enabled() is False
    start_warmup()
    status = warmup_status()
    assert status["enabled"] is False
    assert status["stack"] == "skipped"
    assert status["models"] == "skipped"
    assert status["questions"] == "skipped"
    assert warm_retrieval_stack_now() is False
    assert warm_models_now() is False
    assert models_ready() is True


def test_health_exposes_warmup():
    body = TestClient(app).get("/v1/health").json()
    assert "warmup" in body
    warmup = body["warmup"] or {}
    assert warmup.get("models") in {
        "idle",
        "skipped",
        "pending",
        "running",
        "ready",
        "error",
    }
    assert warmup.get("stack") in {
        "idle",
        "skipped",
        "pending",
        "running",
        "ready",
        "error",
    }
