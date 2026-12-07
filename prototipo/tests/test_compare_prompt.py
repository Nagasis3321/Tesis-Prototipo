"""Contrato del prompt ElMisio para compare: archivo, packing e historial."""

from prototipo.adapters.anthropic.llm import packed_to_anthropic
from prototipo.core.context import ChatTurn, ReducedContext, RepresentationKind, UserMessage
from prototipo.core.identity import (
    ApproxTokenCounter,
    ExtractiveLlmClient,
    IdentityPromptBuilder,
)
from prototipo.evaluation.answer_logic import evaluate_compare_turn, evaluate_reply
from prototipo.http.llm import COMPARE_TEMPLATE, build_prompt
from prototipo.http.prompting import (
    COMPARE_CONTEXT_HEADER,
    REQUIRED_PROMPT_MARKERS,
    load_compare_template,
)


def test_compare_template_loads_elmisio_file_and_required_markers():
    text = load_compare_template()
    assert text == COMPARE_TEMPLATE
    assert len(text) > 1500
    for marker in REQUIRED_PROMPT_MARKERS:
        assert marker in text, f"falta marcador: {marker}"


def test_build_prompt_orders_system_history_compressed_context_and_current():
    user = UserMessage(
        text="¿Y el horario en Posadas?",
        history=[
            ChatTurn(role="user", content="¿Cómo tramito el DNI en RENAPER?"),
            ChatTurn(role="assistant", content="Hay que sacar turno y llevar DNI anterior."),
        ],
    )
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text="RENAPER Posadas atiende de 8 a 14. Llevar DNI anterior y turno web.",
        method_id="truncate_chars",
    )
    packed = build_prompt(user, reduced, "truncate_chars")
    roles = [m.role for m in packed.messages]
    assert roles[0] == "system"
    assert "ElMisio" in packed.messages[0].content
    assert packed.messages[1].role == "user"
    assert packed.messages[1].content == "¿Cómo tramito el DNI en RENAPER?"
    assert packed.messages[2].role == "assistant"
    ctx = next(
        m
        for m in packed.messages
        if m.role == "system" and m.content.startswith("Contexto de documentos (comprimido")
    )
    assert COMPARE_CONTEXT_HEADER.strip() in ctx.content
    assert "8 a 14" in ctx.content
    assert packed.messages[-1].role == "user"
    assert packed.messages[-1].content == "¿Y el horario en Posadas?"


def test_packed_to_anthropic_puts_compressed_context_in_system_not_as_history():
    user = UserMessage(
        text="¿qué documentos llevo?",
        history=[
            ChatTurn(role="user", content="¿Dónde saco el certificado de domicilio?"),
            ChatTurn(role="assistant", content="Se gestiona en la comisaría de tu domicilio."),
        ],
    )
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text="Certificado de domicilio: DNI y constancia de domicilio.",
        method_id="identity",
    )
    packed = build_prompt(user, reduced, "identity", COMPARE_TEMPLATE)
    system, messages = packed_to_anthropic(packed)
    assert "YA COMPRIMIDOS" in system or "comprimido" in system.lower()
    assert "Certificado de domicilio" in system
    assert all(row["role"] in {"user", "assistant"} for row in messages)
    assert messages[-1]["content"] == "¿qué documentos llevo?"
    assert "Certificado de domicilio: DNI" not in messages[-1]["content"]
    user_bits = [row["content"] for row in messages if row["role"] == "user"]
    assert "certificado de domicilio" in user_bits[0].lower()


def test_extractive_reads_compressed_context_header():
    packed = IdentityPromptBuilder().build(
        UserMessage(text="¿horario?"),
        ReducedContext(
            kind=RepresentationKind.TEXT,
            text="Abre de 8 a 14 en Posadas.",
            method_id="identity",
        ),
        "Sos ElMisio.",
        "identity",
        ApproxTokenCounter(),
        context_header=COMPARE_CONTEXT_HEADER,
    )
    out = ExtractiveLlmClient().complete(packed)
    assert "8 a 14" in out.text
    assert "[echo:" not in out.text


def test_rubric_does_not_flag_hecho_as_echo_leak():
    row = evaluate_reply(
        "¿Cómo tramito el DNI en RENAPER?",
        "Una vez hecho el trámite te dan un número de seguimiento.",
    )
    assert "filtra_tecnica_o_prompt" not in row["graves"]
    assert "modo_eco" not in row["graves"]
    bad_echo = evaluate_reply("¿Cómo tramito el DNI?", "¿Cómo tramito el DNI?")
    assert bad_echo["considerable_logic"] is False
    assert "eco_de_pregunta" in bad_echo["graves"]

    leak = evaluate_reply("¿Cómo tramito el DNI?", "Usé truncate_chars sobre el contexto comprimido.")
    assert "filtra_tecnica_o_prompt" in leak["graves"]

    ignored = evaluate_reply(
        "¿y el horario?",
        "No hay contexto previo suficiente. ¿De qué trámite hablás?",
        history=[{"role": "user", "content": "¿Cómo tramito el DNI en RENAPER?"}],
        domain="dni",
    )
    assert "ignora_historial" in ignored["graves"]


def test_rubric_accepts_grounded_structured_dni_answer():
    answer = (
        "Para el DNI en RENAPER necesitás turno y el DNI anterior.\n"
        "1. Sacá turno.\n"
        "2. Llevá el documento anterior a la sede.\n"
        "El horario de Posadas no figura en la información disponible."
    )
    row = evaluate_reply("¿Cómo tramito el DNI en RENAPER?", answer)
    assert row["considerable_logic"] is True
    assert row["quality"] >= 4
    assert row["domain"] == "dni"


def test_compare_turn_picks_best_considerable_label():
    result = evaluate_compare_turn(
        "¿Qué es el boleto estudiantil provincial?",
        {
            "A": "Es un beneficio de transporte para estudiantes en Misiones. Se gestiona con DNI y certificado de alumno regular.",
            "B": "[echo:identity] ¿Qué es el boleto estudiantil provincial?",
            "C": "Usé llmlingua para comprimir el contexto.",
        },
    )
    assert result["best_label"] == "A"
    assert result["n_grave"] == 2
    assert result["by_label"]["A"]["considerable_logic"] is True


def test_packed_prompt_context_block_shared_for_anthropic_and_gemini_shape():
    """Misma estructura PackedPrompt → packed_to_anthropic; Gemini reusa ese split."""
    from prototipo.adapters.anthropic.llm import split_system_parts
    from prototipo.generation.tramite_focus import prepare_context_for_llm

    user = UserMessage(text="horario oficina EMSA Posadas")
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text=(
            "Oficina Comercial Central Yaboti. Ayacucho 2035. "
            "Horario lunes a viernes 07:00 a 13:45. energiademisiones.com.ar"
        ),
        method_id="truncate_chars",
    )
    prepared = prepare_context_for_llm(
        reduced, user, technique_id="truncate_chars"
    )
    assert prepared.context_sent.strip()
    packed = build_prompt(user, prepared.reduced, "truncate_chars")
    template, context = split_system_parts(packed)
    system, conv = packed_to_anthropic(packed)
    assert "ElMisio" in template or "ElMisio" in system
    assert COMPARE_CONTEXT_HEADER.strip() in context
    assert "Ayacucho" in context or "07:00" in context
    assert context in system
    assert conv[-1]["role"] == "user"
    assert conv[-1]["content"] == "horario oficina EMSA Posadas"


def test_three_techniques_keep_their_own_context():
    """Cada brazo manda solo su texto. El S4 común no se copia a los tres."""
    user = UserMessage(text="¿Cuánto sale el arancel del DNI en RENAPER Posadas?")
    arms = {
        "identity": "RENAPER Posadas arancel $7500 turno web",
        "llmlingua2": "RENAPER Posadas Horario Lunes Viernes 8 14 [UNK]",
        "truncate_chars": "RENAPER Posadas Direccion 3 Febrero corte",
    }
    sent: dict[str, str] = {}
    for technique_id, text in arms.items():
        packed = build_prompt(
            user,
            ReducedContext(
                kind=RepresentationKind.TEXT,
                text=text,
                method_id=technique_id,
            ),
            technique_id,
        )
        ctx = next(
            m.content
            for m in packed.messages
            if m.role == "system" and m.content.startswith("Contexto de documentos")
        )
        body = ctx.split("\n", 1)[1]
        sent[technique_id] = body
        assert body.strip() == text
        assert packed.method_id == technique_id
    assert len(set(sent.values())) == 3
    assert "$7500" in sent["identity"]
    assert "$7500" not in sent["llmlingua2"]
    assert "[UNK]" in sent["llmlingua2"]
    assert "[UNK]" not in sent["identity"]
    assert "corte" in sent["truncate_chars"]
    assert "corte" not in sent["identity"]


def test_build_prompt_identity_does_not_strip_mixed_context():
    user = UserMessage(text="¿Qué es el boleto estudiantil provincial?")
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text="Boleto estudiantil 80 pasajes. IMUSA castraciones en Zaiman.",
        method_id="identity",
    )
    packed = build_prompt(user, reduced, "identity")
    ctx = next(
        m
        for m in packed.messages
        if m.role == "system" and m.content.startswith(COMPARE_CONTEXT_HEADER[:20])
    )
    assert "IMUSA" in ctx.content
    assert "Boleto" in ctx.content
