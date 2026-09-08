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
    required_fields,
    select_band,
    word_count,
)
from prototipo.http.llm import build_prompt
from prototipo.http.prompting import load_compare_template


def test_prompt_declares_five_bands_and_field_checklist():
    text = load_compare_template()
    for marker in (
        "ultracorta",
        "corta",
        "mediana",
        "extendida",
        "completa",
        "sede | horario | documentos | costo | canal",
        "organismo dominante",
        "Si es otro hospital",
        "no figura",
        "180 palabras",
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
