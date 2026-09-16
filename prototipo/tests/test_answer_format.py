"""Formato ciudadano: sanitiza CoT, markdown y el fallback de laboratorio."""

from prototipo.core.context import ReducedContext, RepresentationKind, UserMessage
from prototipo.core.identity import ExtractiveLlmClient
from prototipo.evaluation.answer_logic import evaluate_reply
from prototipo.generation.answer_format import MISSING_CONTEXT, sanitize_citizen_answer
from prototipo.http.llm import build_prompt
from prototipo.http.prompting import load_compare_template


COT_HOSPITAL = """
Clasificación: B (Hechos de trámite) - pregunta sobre horario de un servicio público específico

Historial: Hay mensajes previos pero sobre otros trámites (DNI, ATM, EMSA). No hay contexto del Hospital Madariaga.

Contexto de documentos: Dice "No hay fragmentos de trámites para armar una respuesta"

Campo pedido: Horario de guardia

Organismo dominante: Hospital Madariaga (mencionado en la pregunta)

Banda: Ultracorta (50 palabras) - es una pregunta de sí/no + dato de horario

---

Respuesta:

Sí, la guardia del Hospital Madariaga atiende las 24 horas, todos los días.

El hospital está en Posadas.

¿Necesitás saber cómo llegar o qué documentación llevar para la guardia?
"""


def test_prompt_forbids_markdown_and_internal_analysis():
    text = load_compare_template()
    for marker in (
        "SOLO el texto para el ciudadano",
        "sin markdown",
        "Análisis interno",
        "FORMATO DE SALIDA",
    ):
        assert marker in text, marker


def test_sanitize_keeps_plain_citizen_answer():
    text = (
        "Sí, la Guardia de Emergencias del Hospital Madariaga atiende las 24 horas, "
        "todos los días.\n"
        "El hospital está en Av. Marconi 3736, Posadas."
    )
    assert sanitize_citizen_answer(text) == text


def test_sanitize_drops_cot_and_keeps_respuesta():
    out = sanitize_citizen_answer(COT_HOSPITAL)
    assert "Clasificación" not in out
    assert "Análisis interno" not in out
    assert "Campo pedido" not in out
    assert "24 horas" in out
    assert "Posadas" in out
    assert "¿Necesitás" not in out


def test_sanitize_unwraps_bold_headings_and_title_lines():
    raw = (
        "**Opciones de pago:**\n"
        "**Débito automático**\n"
        "## Presencial\n"
        "Podés pagar en Rapipago con tu boleta.\n"
        "Importante:\n"
        "Si pagás fuera de término hay recargo."
    )
    out = sanitize_citizen_answer(raw)
    assert "**" not in out
    assert "Opciones de pago:" not in out
    assert "Importante:" not in out
    assert "Rapipago" in out
    assert "recargo" in out


def test_sanitize_replaces_lab_fragments_message():
    raw = (
        "No hay fragmentos de trámites para armar una respuesta a: "
        "¿Cómo denuncio un corte de luz ante EMSA?"
    )
    assert sanitize_citizen_answer(raw) == MISSING_CONTEXT


def test_extractive_empty_context_is_citizen_missing_not_lab_dump():
    packed = ExtractiveLlmClient().complete(
        build_prompt(
            UserMessage(text="¿Cómo denuncio un corte de luz ante EMSA?"),
            ReducedContext(kind=RepresentationKind.TEXT, text="", method_id="pruning"),
            "pruning",
        )
    )
    assert "No hay fragmentos" not in packed.text
    assert "no figura" in packed.text.lower()


def test_rubric_flags_internal_checklist_leak():
    leak = evaluate_reply(
        "¿La guardia del Hospital Madariaga atiende las 24 horas?",
        COT_HOSPITAL,
    )
    assert "filtra_tecnica_o_prompt" in leak["graves"]
    clean = evaluate_reply(
        "¿La guardia del Hospital Madariaga atiende las 24 horas?",
        sanitize_citizen_answer(COT_HOSPITAL),
        history=[
            {"role": "user", "content": "¿Cómo tramito el DNI en RENAPER?"},
        ],
    )
    assert "filtra_tecnica_o_prompt" not in clean["graves"]
    assert clean["quality"] >= 3
