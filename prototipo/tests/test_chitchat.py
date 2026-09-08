"""Saludos no disparan retrieve ni un volcado de la KB."""

from prototipo.core.chitchat import is_smalltalk, smalltalk_reply
from prototipo.core.context import ChatTurn, PackedPrompt
from prototipo.core.identity import ExtractiveLlmClient


def test_hola_is_smalltalk_but_tramite_is_not():
    assert is_smalltalk("Hola")
    assert is_smalltalk("hola!")
    assert is_smalltalk("Buenos días")
    assert is_smalltalk("gracias")
    assert is_smalltalk("quién sos")
    assert not is_smalltalk("¿Cómo tramito el DNI en RENAPER?")
    assert not is_smalltalk("hola, cómo saco el DNI")
    assert not is_smalltalk("horario EMSA")


def test_smalltalk_reply_is_short_and_asks_for_tramite():
    reply = smalltalk_reply("Hola")
    assert "ElMisio" in reply
    assert "trámites" in reply.lower() or "trámite" in reply.lower()
    assert "IMUSA" not in reply
    assert len(reply) < 400
    who = smalltalk_reply("quién sos")
    assert who.startswith(
        "Soy ElMisio, un asistente de consultas sobre los diferentes Organismos de Misiones"
    )


def test_extractive_does_not_dump_kb_on_greeting():
    prompt = PackedPrompt(
        messages=[
            ChatTurn(
                role="system",
                content="Contexto de documentos:\nIMUSA castraciones. RENAPER DNI. EMSA facturas.",
            ),
            ChatTurn(role="user", content="Hola"),
        ],
        method_id="identity",
    )
    out = ExtractiveLlmClient().complete(prompt)
    assert "ElMisio" in out.text
    assert "IMUSA" not in out.text
    assert "castraciones" not in out.text
