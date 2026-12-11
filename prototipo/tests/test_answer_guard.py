"""Guardas pre/post LLM: contexto vacío/basura y eco de la pregunta."""

from __future__ import annotations

from prototipo.core.context import ChatTurn, LlmResult, PackedPrompt
from prototipo.generation.answer_guard import (
    NO_FIGURA_ANSWER,
    context_is_unusable,
    find_ungrounded_facts,
    guarded_complete,
    is_question_echo,
    post_llm_guard,
    pre_llm_guard,
)

Q = "¿Cuánto cuesta renovar la licencia de conducir?"
GOOD_CTX = (
    "Licencia de Conducir. Costos 2025: 1 año $20,460 (una clase), "
    "5 años $68,860. Renovación: DNI con domicilio en Posadas y licencia anterior."
)


def _prompt(question: str, context: str | None, history: list[ChatTurn] | None = None) -> PackedPrompt:
    msgs = [ChatTurn(role="system", content="Sos ElMisio")]
    msgs.extend(history or [])
    if context is not None:
        msgs.append(
            ChatTurn(role="system", content="Contexto de documentos (comprimido):\n" + context)
        )
    msgs.append(ChatTurn(role="user", content=question))
    return PackedPrompt(messages=msgs, method_id="t")


class _CountingLlm:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls = 0

    def complete(self, prompt):
        self.calls += 1
        return LlmResult(text=self.text, tokens_in=10, tokens_out=5, latency_ms=700, model="m", provider="p")


def test_context_unusable_reasons():
    assert context_is_unusable("", Q) == "empty"
    assert context_is_unusable("  \n ", Q) == "empty"
    assert context_is_unusable("$7,5", Q) == "too_short"
    assert context_is_unusable("hola " * 30, Q) == "repetitive"
    assert context_is_unusable("Cuánto cuesta renovar la licencia de conducir", Q) == "question_only"
    assert context_is_unusable(GOOD_CTX, Q) == ""


def test_pre_guard_empty_context_skips_llm():
    llm = _CountingLlm("respuesta")
    out = guarded_complete(llm, _prompt(Q, ""))
    assert llm.calls == 0
    assert out.text == NO_FIGURA_ANSWER
    assert out.extras["answer_guard"] == "pre_llm"
    assert out.extras["llm_skipped"] is True
    assert out.tokens_in == 0 and out.latency_ms == 0


def test_pre_guard_no_context_turn_skips_llm_for_tramite():
    llm = _CountingLlm("respuesta")
    out = guarded_complete(llm, _prompt(Q, None))
    assert llm.calls == 0
    assert out.text == NO_FIGURA_ANSWER


def test_pre_guard_lets_chitchat_through():
    llm = _CountingLlm("¡Hola!")
    out = guarded_complete(llm, _prompt("hola", None))
    assert llm.calls == 1
    assert out.text == "¡Hola!"


def test_pre_guard_keeps_llm_when_history_has_answer():
    hist = [
        ChatTurn(role="user", content="¿Qué necesito para la licencia?"),
        ChatTurn(role="assistant", content="Necesitás DNI y la licencia anterior."),
    ]
    assert pre_llm_guard(_prompt(Q, "", hist)) is None


def test_usable_context_calls_llm_once():
    llm = _CountingLlm("Cuesta $20,460 por un año.")
    out = guarded_complete(llm, _prompt(Q, GOOD_CTX))
    assert llm.calls == 1
    assert out.text == "Cuesta $20,460 por un año."
    assert "answer_guard" not in (out.extras or {})


def test_post_guard_question_echo_becomes_no_figura():
    llm = _CountingLlm("¿Cuánto cuesta renovar la licencia de conducir?")
    out = guarded_complete(llm, _prompt(Q, GOOD_CTX))
    assert llm.calls == 1
    assert out.text == NO_FIGURA_ANSWER
    assert out.extras["answer_guard"] == "post_llm"
    assert out.tokens_in == 10  # conserva lo realmente gastado


def test_echo_detection_is_fuzzy_but_not_greedy():
    assert is_question_echo("Cuanto cuesta renovar la licencia de conducir", Q)
    assert is_question_echo("Pregunta: ¿Cuánto cuesta renovar la licencia de conducir?", Q)
    assert not is_question_echo("Renovar la licencia cuesta $20,460 a un año.", Q)
    assert not is_question_echo("", Q)


def test_post_guard_passthrough_normal_answer():
    res = LlmResult(text="Cuesta $20,460.", extras={})
    assert post_llm_guard(_prompt(Q, GOOD_CTX), res) is res


def test_find_ungrounded_facts_normalizes_money_time_and_phone():
    ctx = (
        "RENAPER Posadas. Costo: $7,500. Horario: 07:00 a 13:45 hs. "
        "Llamá al 0800-555-3672 o WhatsApp 3764 580100."
    )
    # Variantes equivalentes deben pasar sin falsos positivos.
    ans_ok = (
        "El trámite sale $7.500 (también expresado $7500). "
        "Atienden de 7:00 a 13:45. Teléfonos: 0800 555 3672 y 03764-580100."
    )
    ungrounded, total = find_ungrounded_facts(ans_ok, ctx)
    assert ungrounded == []
    assert total >= 5


def test_post_guard_replaces_all_ungrounded_hallucinated_facts():
    ctx = "Hospital Madariaga Posadas. Turnos por ALEGRAMED en Av. Marconi 3736."
    llm = _CountingLlm("El costo es $15.000 y atienden de 09:30 a 17:30 al 0800-999-1234.")
    out = guarded_complete(llm, _prompt("¿Cuánto sale el turno en Madariaga?", ctx))
    assert out.text == NO_FIGURA_ANSWER
    assert out.extras["answer_guard"] == "post_llm"
    assert out.extras["answer_guard_reason"] == "ungrounded_facts"
    assert len(out.extras["ungrounded_facts"]) == 4


def test_post_guard_marks_partial_ungrounded_without_destroying_valid_answer():
    ctx = "Licencia 1 año: $20,460. Renovación con DNI."
    res = LlmResult(text="La licencia sale $20.460 por 1 año y $99.999 por 10 años.", extras={})
    out = post_llm_guard(_prompt(Q, ctx), res)
    assert out.text == res.text
    assert out.extras["answer_guard_warning"] == "partial_ungrounded_facts"
    assert out.extras["ungrounded_facts"] == ["money:$99.999"]


def test_post_guard_respects_facts_present_in_history():
    hist = [
        ChatTurn(role="user", content="¿Cuánto sale el DNI?"),
        ChatTurn(role="assistant", content="El DNI común cuesta $7,500."),
    ]
    ctx = "RENAPER Posadas atiende de lunes a viernes."
    res = LlmResult(text="Como te comenté, sale $7.500 y se tramita en RENAPER.", extras={})
    out = post_llm_guard(_prompt("¿Y dónde lo pago?", ctx, hist), res)
    assert out is res
    assert "ungrounded_facts" not in (out.extras or {})

