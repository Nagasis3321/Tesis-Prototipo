"""Cliente Claude: empaqueta historial + contexto. Sin red."""

from prototipo.adapters.anthropic.llm import packed_to_anthropic
from prototipo.core.context import ChatTurn, PackedPrompt
from prototipo.core.identity import ExtractiveLlmClient
from prototipo.http.llm import ResilientLlmClient


def test_packed_to_anthropic_keeps_history_and_document_context():
    prompt = PackedPrompt(
        messages=[
            ChatTurn(role="system", content="Sos un asistente de trámites."),
            ChatTurn(role="user", content="Hola"),
            ChatTurn(role="assistant", content="¿En qué te ayudo?"),
            ChatTurn(role="system", content="Contexto de documentos:\nHorario 8 a 14."),
            ChatTurn(role="user", content="¿Cuál es el horario?"),
        ],
        method_id="identity",
    )
    system, messages = packed_to_anthropic(prompt)
    assert "trámites" in system
    assert "Horario 8 a 14" in system
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hola"
    assert messages[1]["role"] == "assistant"
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"] == "¿Cuál es el horario?"


def test_packed_to_anthropic_merges_consecutive_same_role():
    prompt = PackedPrompt(
        messages=[
            ChatTurn(role="user", content="uno"),
            ChatTurn(role="user", content="dos"),
        ],
        method_id="identity",
    )
    _system, messages = packed_to_anthropic(prompt)
    assert messages == [{"role": "user", "content": "uno\n\ndos"}]


def test_extractive_answers_from_document_context():
    prompt = PackedPrompt(
        messages=[
            ChatTurn(role="system", content="Sos un asistente."),
            ChatTurn(role="system", content="Contexto de documentos:\nHorario 8 a 14."),
            ChatTurn(role="user", content="¿Cuál es el horario?"),
        ],
        method_id="truncate_chars",
    )
    out = ExtractiveLlmClient().complete(prompt)
    assert "8 a 14" in out.text
    assert "[echo:" not in out.text


def test_resilient_llm_falls_back_when_primary_fails():
    class Boom:
        name = "boom"
        accepts_embeddings = False

        def complete(self, prompt):
            raise RuntimeError("fallo de API")

    prompt = PackedPrompt(
        messages=[
            ChatTurn(role="system", content="Contexto de documentos:\nSede Posadas."),
            ChatTurn(role="user", content="¿dónde?"),
        ],
        method_id="identity",
    )
    out = ResilientLlmClient(Boom(), ExtractiveLlmClient()).complete(prompt)
    assert "Posadas" in out.text
