"""Foco de trámite: filtro, bandas, campos y extractive sin volcado."""

from prototipo.core.context import (
    ChatTurn,
    Chunk,
    ReducedContext,
    RepresentationKind,
    UserMessage,
)
from prototipo.core.identity import ExtractiveLlmClient
from prototipo.generation.tramite_focus import (
    BANDS,
    extractive_citizen_answer,
    focus_reduced_context,
    focus_text,
    prepare_context_for_llm,
    required_fields,
    resolve_domain,
    select_band,
    word_count,
)
from prototipo.http.llm import build_prompt
from prototipo.http.prompting import load_compare_template


def test_prompt_describes_received_context_shapes():
    text = load_compare_template()
    for marker in (
        "Guía con viñetas",
        "mitad de frase",
        "Telegrama",
        "[UNK]",
        "Etiquetas vacías",
        "Resumen de pocas líneas",
        "no armes una ficha",
        "no figura",
        "180 palabras",
        "Si es otro hospital",
    ):
        assert marker in text, marker


def test_horario_is_ultracorta_and_donde_documentos_covers_both_fields():
    assert select_band("¿Y en qué horario atiende RENAPER en Posadas?") == "ultracorta"
    assert required_fields("¿Y en qué horario atiende RENAPER en Posadas?") == ["horario"]
    combo = "¿Dónde se gestiona y qué documentos llevo?"
    assert "sede" in required_fields(combo)
    assert "documentos" in required_fields(combo)
    assert select_band(combo, "x " * 90) in {"extendida", "completa"}


def test_focus_drops_imusa_from_boleto_followup():
    mixed = (
        "El boleto estudiantil se gestiona en Centros de Atención al Usuario. "
        "Llevar DNI y constancia de inscripción.\n\n"
        "IMUSA hace castraciones en Zaiman. Turismo: playa El Brete. Intendente Lalo Stelatto."
    )
    focused = focus_text(
        mixed,
        "¿Dónde se gestiona y qué documentos llevo?",
        [ChatTurn(role="user", content="¿Qué es el boleto estudiantil provincial?")],
    )
    assert "boleto" in focused.lower()
    assert "IMUSA" not in focused
    assert "Brete" not in focused


def test_focus_reduced_chunks_keep_tramite_only():
    reduced = ReducedContext(
        kind=RepresentationKind.CHUNKS,
        chunks=[
            Chunk(id="1", text="Boleto estudiantil: 80 pasajes universitarios."),
            Chunk(id="2", text="IMUSA: castraciones y vacunación antirrábica."),
        ],
        method_id="identity",
    )
    query = UserMessage(
        text="¿Cuántos pasajes me dan si estoy en la universidad?",
        history=[ChatTurn(role="user", content="¿Qué es el boleto estudiantil provincial?")],
    )
    out = focus_reduced_context(reduced, query)
    texts = [c.text for c in (out.chunks or [])]
    assert any("Boleto" in t for t in texts)
    assert not any("IMUSA" in t for t in texts)
    assert "tramite_focus" in out.warnings


def test_extractive_does_not_dump_pdf_and_fills_fields():
    blob = (
        "Información General Municipalidad. Intendente. Turismo playa.\n\n"
        "Boleto estudiantil misionero. Centros de Atención al Usuario, lunes a sábados 8 a 17. "
        "Documentos: constancia de inscripción y DNI original. WhatsApp 3765 022276.\n\n"
        "IMUSA castraciones Base Zaiman horario 7 a 19."
    )
    answer = extractive_citizen_answer(
        "¿Dónde se gestiona y qué documentos llevo?",
        blob,
        [ChatTurn(role="user", content="¿Qué es el boleto estudiantil provincial?")],
    )
    assert "IMUSA" not in answer
    assert "Intend" not in answer
    assert word_count(answer) <= BANDS["completa"]
    assert "DNI" in answer
    lower = answer.lower()
    assert "sede" in lower or "centro" in lower or "8 a 17" in answer


def test_extractive_uses_madariaga_without_asking_which_hospital():
    ctx = (
        "Hospital Madariaga Posadas. Turno online ALEGRAMED. "
        "Médico clínico: DNI. Especialista: DNI y derivación. "
        "Horario lunes a viernes 6:30 a 18:00. Av. Marconi 3736."
    )
    answer = extractive_citizen_answer("¿Cómo saco un turno en un hospital público?", ctx)
    assert "Madariaga" in answer
    assert "cuál hospital" not in answer.lower()
    assert "Si es otro hospital" in answer
    packed = ExtractiveLlmClient().complete(
        build_prompt(
            UserMessage(text="¿Cómo saco un turno en un hospital público?"),
            ReducedContext(kind=RepresentationKind.TEXT, text=ctx, method_id="identity"),
            "identity",
        )
    )
    assert "Madariaga" in packed.text
    assert packed.text != ctx


def test_new_emsa_question_does_not_inherit_dni_domain():
    history = [
        ChatTurn(role="user", content="¿Cómo tramito el DNI en RENAPER?"),
        ChatTurn(role="assistant", content="Turno online y DNI anterior."),
    ]
    question = "¿Cómo denuncio un corte de luz ante EMSA?"
    assert resolve_domain(question, history) == "emsa"
    mixed = (
        "RENAPER Posadas, Sarmiento 2150, turno web para DNI.\n\n"
        "Denuncia de corte de luz EMSA. Llamá al 0800-555-3672 las 24 horas "
        "o WhatsApp 3764 580100. energiademisiones.com.ar sección Reclamos."
    )
    focused = focus_text(mixed, question, history)
    assert "0800" in focused
    assert "RENAPER" not in focused
    answer = extractive_citizen_answer(question, mixed, history)
    assert "No hay fragmentos" not in answer
    assert "0800" in answer
    assert "RENAPER en Misiones" not in answer
    assert "ALEGRAMED" not in answer


def test_followup_horario_still_uses_history_domain():
    history = [
        ChatTurn(role="user", content="¿Cómo tramito el DNI en RENAPER?"),
        ChatTurn(role="assistant", content="Turno y DNI anterior."),
    ]
    assert resolve_domain("¿y el horario?", history) == "dni"


def test_focus_never_wipes_emsa_summary_without_emsa_word():
    """Resumen sin keyword 'emsa' pero con Ayacucho/horarios no debe vaciar el contexto."""
    summary = (
        "Oficina Comercial Central (Yaboti) Ayacucho 2035, POSADAS. "
        "Horario: Lunes a Viernes de 07:00 a 13:45 hs. "
        "Teléfono comercial 0376-4427027."
    )
    focused = focus_text(summary, "horario oficina EMSA Posadas")
    assert focused.strip()
    assert "Ayacucho" in focused or "07:00" in focused or "Yaboti" in focused.lower()


def test_prepare_keeps_raw_and_sent_when_filter_would_wipe():
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text=(
            "Oficina Comercial Central. Dirección Ayacucho 2035 POSADAS. "
            "Horario lunes a viernes 07:00 a 13:45."
        ),
        method_id="rerank_then_summarization",
        tokens_in=100,
        tokens_out=40,
    )
    query = UserMessage(text="horario oficina EMSA Posadas")
    prepared = prepare_context_for_llm(
        reduced,
        query,
        technique_id="rerank_then_summarization",
    )
    assert prepared.context_raw.strip()
    assert prepared.context_sent.strip()
    assert "Ayacucho" in prepared.context_sent or "07:00" in prepared.context_sent


def test_prepare_keeps_technique_text_when_it_looks_illegible():
    """Una sopa de LLMLingua no se reemplaza por el S4 que comparten las otras."""
    soup = "1. 2035 3300 07 00 13 45 0376 4427027 0800 888 3672 .. . 2041 06 00 13 00"
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text=soup,
        method_id="llmlingua2",
        tokens_in=200,
        tokens_out=50,
    )
    prepared = prepare_context_for_llm(
        reduced,
        UserMessage(text="horario oficina EMSA Posadas"),
        technique_id="llmlingua2",
    )
    assert prepared.context_raw == soup
    assert prepared.context_sent
    assert "Ayacucho" not in prepared.context_sent
    assert "Yaboti" not in prepared.context_sent
    assert "tramite_focus_fallback_truncate" not in prepared.warnings
    for token in prepared.context_sent.split():
        assert token in soup


def test_prepare_identity_skips_focus():
    reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        text="IMUSA castraciones. Boleto estudiantil 80 pasajes.",
        method_id="identity",
    )
    prepared = prepare_context_for_llm(
        reduced,
        UserMessage(text="¿Qué es el boleto estudiantil provincial?"),
        technique_id="identity",
    )
    assert prepared.context_sent == prepared.context_raw
    assert "IMUSA" in prepared.context_sent
