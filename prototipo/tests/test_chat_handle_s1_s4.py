"""S1–S4 vía handle_chat: no arma prompt. No requiere FastAPI."""

import pytest

pydantic = pytest.importorskip("pydantic")

from prototipo.http.chat import handle_chat
from prototipo.http.contracts import ChatRequest


def test_handle_chat_stops_before_prompt():
    out = handle_chat(ChatRequest(message="¿Cómo tramito el DNI?"))
    assert out.prompt_built is False
    assert out.generate is False
    assert out.phases.S1.text.startswith("¿Cómo tramito")
    assert out.phases.S2.query_tokens >= 1
    assert out.phases.S3.reused_existing_index is True
    assert out.reply
    assert out.conversation_id is not None


def test_handle_chat_generate_true_packs_history_without_calling_claude():
    out = handle_chat(
        ChatRequest(
            message="¿horario del DNI?",
            generate=True,
            history=[
                {"role": "user", "content": "Hola"},
                {"role": "assistant", "content": "Decime"},
            ],
        )
    )
    assert out.prompt_built is True
    assert out.generate is True
    assert out.phases.S1.history_turns == 2
    assert out.reply
