"""Filtro local: simple (sin A/B/C) vs context (trámites + compresión)."""

import pytest

from prototipo.core.chitchat import is_smalltalk
from prototipo.core.context import ChatTurn, PackedPrompt
from prototipo.core.identity import ExtractiveLlmClient
from prototipo.core.message_filter import (
    MODE_CONTEXT,
    MODE_SIMPLE,
    filter_message,
    has_tramite_signal,
    should_search_history_questions,
)


def test_filter_routes_trivial_to_simple_and_tramite_to_context():
    hola = filter_message("Hola")
    assert hola.mode == MODE_SIMPLE
    assert hola.needs_rating is False
    assert "ElMisio" in hola.reply
    assert is_smalltalk("Hola")

    dni = filter_message("¿Cómo tramito el DNI en RENAPER?")
    assert dni.mode == MODE_CONTEXT
    antigripal = filter_message(
        "¿Quiénes deben aplicarse la vacuna antigripal en Misiones?"
    )
    assert antigripal.mode == MODE_CONTEXT
    assert antigripal.intent == "tramite"
    calendario = filter_message(
        "¿Cuáles son las vacunas del calendario de vacunación en Misiones?"
    )
    assert calendario.mode == MODE_CONTEXT
    assert dni.intent == "tramite"
    assert dni.needs_rating is True
    assert dni.reply == ""

    mixed = filter_message("hola, cómo saco el DNI")
    assert mixed.mode == MODE_CONTEXT
    assert has_tramite_signal("horario EMSA")
    assert filter_message("¿dónde?").mode == MODE_CONTEXT


def test_new_tramite_does_not_search_history_questions():
    emsa = "¿Cómo denuncio un corte de luz ante EMSA?"
    atm = "¿Dónde pago el impuesto inmobiliario de ATM?"
    follow = "¿y el horario?"
    follow_emsa = "¿y el horario de EMSA?"
    assert should_search_history_questions(emsa) is False
    assert should_search_history_questions(atm) is False
    assert should_search_history_questions(follow) is True
    assert should_search_history_questions(follow_emsa) is False


def test_filter_followup_uses_history_but_not_without_it():
    history = [
        {"role": "user", "content": "¿Cómo tramito el DNI?"},
        {"role": "assistant", "content": "Por RENAPER."},
    ]
    follow = filter_message("¿y eso?", history)
    assert follow.mode == MODE_CONTEXT
    assert follow.intent == "followup"

    lonely = filter_message("¿y eso?")
    assert lonely.mode == MODE_SIMPLE
    assert lonely.intent == "off_topic"


def test_filter_off_topic_is_simple_without_kb():
    out = filter_message("quién ganó el partido ayer")
    assert out.mode == MODE_SIMPLE
    assert out.intent == "off_topic"
    assert "trámites" in out.reply.lower() or "trámite" in out.reply.lower()


def test_handle_chat_simple_skips_retrieve():
    pytest.importorskip("pydantic")
    from prototipo.http.chat import handle_chat
    from prototipo.http.contracts import ChatRequest

    out = handle_chat(ChatRequest(message="Hola"))
    assert out.mode == MODE_SIMPLE
    assert out.needs_rating is False
    assert out.prompt_built is False
    assert out.phases.S4.retrieved == 0
    assert out.phases.S3.index == "skipped"
    assert "ElMisio" in out.reply
    assert "IMUSA" not in out.reply


def test_extractive_off_topic_does_not_dump_kb():
    prompt = PackedPrompt(
        messages=[
            ChatTurn(
                role="system",
                content="Contexto de documentos:\nIMUSA castraciones. RENAPER DNI. EMSA facturas.",
            ),
            ChatTurn(role="user", content="receta de pizza"),
        ],
        method_id="identity",
    )
    out = ExtractiveLlmClient().complete(prompt)
    assert "IMUSA" not in out.text
    assert "castraciones" not in out.text
    assert "trámites" in out.text.lower() or "trámite" in out.text.lower()
