"""Cliente Claude: empaqueta historial + contexto. Sin red."""

from prototipo.adapters.anthropic.llm import (
    AnthropicClaudeClient,
    anthropic_system_param,
    compare_anthropic_payload,
    packed_to_anthropic,
    split_system_parts,
)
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


def test_split_system_keeps_template_and_document_context_apart():
    prompt = PackedPrompt(
        messages=[
            ChatTurn(role="system", content="Sos un asistente de trámites."),
            ChatTurn(role="user", content="Hola"),
            ChatTurn(role="system", content="Contexto de documentos:\nHorario 8 a 14."),
            ChatTurn(role="user", content="¿Cuál es el horario?"),
        ],
        method_id="identity",
    )
    template, context = split_system_parts(prompt)
    assert "trámites" in template
    assert "Horario 8 a 14" in context
    assert "Horario 8 a 14" not in template
    blocks = anthropic_system_param(prompt, cache=True)
    assert isinstance(blocks, list)
    assert blocks[0]["cache_control"]["type"] == "ephemeral"
    assert "trámites" in blocks[0]["text"]
    assert "Horario 8 a 14" in blocks[1]["text"]
    uncached = anthropic_system_param(prompt, cache=False)
    assert isinstance(uncached, str)
    assert "trámites" in uncached and "Horario 8 a 14" in uncached


def test_cache_skips_empty_context_and_marks_history_when_present():
    with_history = PackedPrompt(
        messages=[
            ChatTurn(role="system", content="Sos un asistente de trámites."),
            ChatTurn(role="user", content="Hola"),
            ChatTurn(role="assistant", content="¿En qué te ayudo?"),
            ChatTurn(role="system", content="Contexto de documentos:\nHorario 8 a 14."),
            ChatTurn(role="user", content="¿Cuál es el horario?"),
        ],
        method_id="identity",
    )
    system, messages = compare_anthropic_payload(with_history, cache=True)
    assert isinstance(system, list)
    assert system[0]["cache_control"]["type"] == "ephemeral"
    assert "trámites" in system[0]["text"]
    assert all("Horario 8 a 14" not in str(block) for block in system)
    history = messages[-2]["content"]
    assert isinstance(history, list)
    assert history[0]["cache_control"]["type"] == "ephemeral"
    last = messages[-1]["content"]
    assert last[0]["text"] == "¿Cuál es el horario?"
    assert last[0]["cache_control"]["type"] == "ephemeral"
    assert "Horario 8 a 14" in last[1]["text"]

    no_history = PackedPrompt(
        messages=[
            ChatTurn(role="system", content="Sos un asistente de trámites."),
            ChatTurn(role="user", content="¿horario?"),
        ],
        method_id="truncate_chars",
    )
    _sys, plain = compare_anthropic_payload(no_history, cache=True)
    assert plain[-1]["content"][0]["text"] == "¿horario?"
    system_only = anthropic_system_param(no_history, cache=True)
    assert isinstance(system_only, list)
    assert len(system_only) == 1
    assert "trámites" in system_only[0]["text"]


def test_claude_client_uses_capped_max_tokens(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "512")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
    client = AnthropicClaudeClient()
    assert client.max_tokens == 512
    assert client.name == "haiku"
    tight = AnthropicClaudeClient(max_tokens=256)
    assert tight.max_tokens == 256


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
