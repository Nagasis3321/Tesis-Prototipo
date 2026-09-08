"""S1 como caja negra: IncomingUserPayload → UserMessage (texto + historial)."""

from prototipo.adapters.elmisio.conversation import ElMisioConversationSource
from prototipo.adapters.elmisio.query_source import ElMisioQuerySource
from prototipo.core.context import (
    ChatTurn,
    IncomingUserPayload,
    ReducedContext,
    RepresentationKind,
    UserMessage,
    coerce_inbound,
)
from prototipo.core.identity import (
    ApproxTokenCounter,
    IdentityPromptBuilder,
    IdentityQuerySource,
)
from prototipo.core.pipeline import Pipeline


def test_from_mapping_accepts_elmisio_frontend_shape():
    payload = IncomingUserPayload.from_mapping(
        {"question": "  Horario del registro  ", "conversation_id": 12}
    )
    assert payload.text == "Horario del registro"
    assert payload.conversation_id == 12
    assert payload.history == []


def test_from_mapping_accepts_generic_text_and_history():
    payload = IncomingUserPayload.from_mapping(
        {
            "text": "¿y el DNI?",
            "history": [
                {"role": "user", "content": "¿Horario?"},
                {"role": "assistant", "content": "De 8 a 14."},
            ],
        }
    )
    assert payload.text == "¿y el DNI?"
    assert len(payload.history) == 2
    assert payload.history[0].role == "user"


def test_identity_query_source_does_not_need_pipeline_context():
    inbound = IncomingUserPayload(
        text="hola",
        history=[ChatTurn(role="user", content="antes")],
        user_id=7,
    )
    msg = IdentityQuerySource().load(inbound)
    assert isinstance(msg, UserMessage)
    assert msg.text == "hola"
    assert msg.history[0].content == "antes"
    assert msg.user_id == 7


def test_elmisio_conversation_source_empty_history_skips_store():
    inbound = IncomingUserPayload(text="hola", history=[], user_id=1, conversation_id=9)
    assert ElMisioConversationSource().load(inbound) == []


def test_elmisio_adapter_uses_inbound_history_without_store():
    inbound = IncomingUserPayload(
        text="seguí",
        history=[
            ChatTurn(role="user", content="turno"),
            ChatTurn(role="assistant", content="ok"),
        ],
        conversation_id=3,
        user_id=9,
    )
    msg = ElMisioQuerySource().load(inbound)
    assert msg.text == "seguí"
    assert [t.content for t in msg.history] == ["turno", "ok"]
    assert msg.conversation_id == 3


def test_same_user_message_packs_with_distinct_reduced_contexts():
    user = UserMessage(
        text="¿Cuál es el horario?",
        history=[ChatTurn(role="user", content="Hola")],
    )
    ctx_a = ReducedContext(
        kind=RepresentationKind.TEXT, text="Abre de 8 a 14.", method_id="truncate"
    )
    ctx_b = ReducedContext(
        kind=RepresentationKind.TEXT, text="Abre 8-14 (comprimido).", method_id="llmlingua"
    )
    builder = IdentityPromptBuilder()
    counter = ApproxTokenCounter()
    packed_a = builder.build(user, ctx_a, "Sos un asistente.", "truncate", counter)
    packed_b = builder.build(user, ctx_b, "Sos un asistente.", "llmlingua", counter)

    user_turns_a = [m.content for m in packed_a.messages if m.role == "user"]
    user_turns_b = [m.content for m in packed_b.messages if m.role == "user"]
    assert user_turns_a == user_turns_b == ["Hola", "¿Cuál es el horario?"]
    assert "8 a 14" in packed_a.messages[-2].content
    assert "comprimido" in packed_b.messages[-2].content
    assert packed_a.messages[-1].content == packed_b.messages[-1].content


def test_pipeline_run_accepts_frontend_dict_and_str():
    from_str = Pipeline(method_id="identity").run("hola")
    from_dict = Pipeline(method_id="identity").run(
        {"question": "hola", "history": [{"role": "user", "content": "antes"}]}
    )
    assert from_str.method_id == "identity"
    assert "hola" in from_dict.answer.lower() or "echo" in from_dict.answer.lower()


def test_from_mapping_coerces_string_ids_and_nested_payload():
    payload = IncomingUserPayload.from_mapping(
        {
            "payload": {"question": "turno", "conversation_id": None},
            "conversation_id": "15",
            "user_id": "3",
        }
    )
    assert payload.text == "turno"
    assert payload.conversation_id == 15
    assert payload.user_id == 3


def test_coerce_inbound_overlays_kwargs():
    payload = coerce_inbound(
        "pregunta",
        user_id=1,
        conversation_id=2,
        history=[("user", "prev")],
    )
    assert payload.text == "pregunta"
    assert payload.user_id == 1
    assert payload.conversation_id == 2
    assert payload.history[0].content == "prev"
