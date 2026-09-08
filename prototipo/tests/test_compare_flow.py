"""Flujo completo: S1 → generador → orquestador → respuesta al usuario."""

import pytest

from prototipo.http.api import run_compare
from prototipo.response import (
    apply_user_rating,
    build_user_facing_response_from_orchestrator,
    to_display_dict,
)


pytest.importorskip("yaml")

CHUNKS = [
    {"id": "a", "text": "Horarios del registro civil de Posadas."},
    {"id": "b", "text": "Requisitos para el DNI."},
]


def test_end_to_end_compare_two_techniques():
    inbound = {
        "question": "¿Cuál es el horario?",
        "history": [{"role": "user", "content": "Hola"}],
        "conversation_id": "8",
        "user_id": "2",
    }
    facing = build_user_facing_response_from_orchestrator(
        inbound,
        ["identity", "truncate_chars"],
        candidates=CHUNKS,
    )
    assert facing.conversation_id == 8
    assert facing.user_id == 2
    assert [t.technique_id for t in facing.trials] == ["identity", "truncate_chars"]
    for trial in facing.trials:
        assert trial.user_message == "¿Cuál es el horario?"
        assert trial.history[0].content == "Hola"
        assert trial.user_rating is None
        assert trial.answer
        assert trial.automated_scores.ares["status"] == "pending"
        assert "Horarios" in trial.compressed_context or trial.compressed_context == ""

    rated = apply_user_rating(facing, "identity", 5)
    assert rated.by_technique()["identity"].user_rating == 5.0
    assert rated.by_technique()["truncate_chars"].user_rating is None

    blind = to_display_dict(rated, reveal_technique=False)
    open_ = to_display_dict(rated, reveal_technique=True)
    assert "technique_id" not in blind["trials"][0]
    assert open_["trials"][0]["technique_id"] == "identity"
    assert blind["trials"][0]["user_rating"] == 5.0


def test_http_run_compare_hides_technique_by_default():
    payload = run_compare(
        {"question": "¿horario?", "conversation_id": 1},
        ["identity", "pruning"],
        candidates=CHUNKS,
        reveal_technique=False,
    )
    assert len(payload["trials"]) == 2
    assert "technique_id" not in payload["trials"][0]
    assert payload["trials"][0]["user_rating"] is None
    assert payload["trials"][0]["automated_scores"]["ares"]["status"] == "pending"
    assert payload["trials"][0]["automated_scores"]["adaptive_retrieval"]["source"] == [
        "asai2024selfrag",
        "jeong2024adaptive",
    ]
