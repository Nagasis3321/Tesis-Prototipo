"""Scorer `tramite`: query-aware + preservación de hechos literales (S5)."""

import pytest

from prototipo.compression.contract import TechniqueInput
from prototipo.compression.modules.llmlingua2.engine import LLMLingua2Engine
from prototipo.compression.modules.pruning.engine import SCORER_ID, PruningEngine
from prototipo.compression.offline.text import (
    joined_text,
    overlap_score,
    resolve_scorer,
    tramite_score,
)
from prototipo.core.context import Chunk, UserMessage


pytest.importorskip("yaml")

DNI = (
    "Inscripción de DNI en RENAPER. "
    "El horario de atención es de lunes a viernes de 8 a 14. "
    "La sede de Posadas queda en calle Sarmiento 123. "
    "Debe llevar DNI anterior, partida de nacimiento y foto 4x4. "
) * 6

TAX = (
    "El impuesto inmobiliario municipal se paga en rentas. "
    "La tasa se vence el día 10 de cada mes. "
    "No corresponde al registro nacional de las personas. "
) * 6

FAQ = (
    "Preguntas frecuentes del portal ciudadano. "
    "Cómo crear un usuario y recuperar la contraseña. "
    "Términos y condiciones del sitio web institucional. "
) * 6

CANDIDATES = [
    {"id": "tax", "text": TAX},
    {"id": "dni", "text": DNI},
    {"id": "faq", "text": FAQ},
]

QUESTION = "¿cuándo inscribo el DNI y cuál es el horario de RENAPER?"


def _chunks() -> list[Chunk]:
    return [Chunk(id=row["id"], text=row["text"]) for row in CANDIDATES]


def _pruning(chunks: list[Chunk], **params) -> object:
    return PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            chunks,
            params,
            UserMessage(text=QUESTION),
        )
    )


def test_tramite_score_prefers_horario_over_faq_overlap():
    query = "¿cuál es el horario de atención?"
    horario = "El horario de atención es de lunes a viernes de 8 a 14."
    faq = "Cómo crear un usuario y recuperar la contraseña."
    assert tramite_score(query, horario) > overlap_score(query, faq)
    assert resolve_scorer("tramite") is tramite_score
    assert resolve_scorer("overlap") is overlap_score


def test_pruning_tramite_keeps_literal_facts():
    out = _pruning(_chunks(), keep_ratio=0.4, scorer="tramite")
    text = joined_text(out.chunks)
    assert "8 a 14" in text or "Sarmiento" in text or "DNI" in text
    assert out.extras["scorer"] == "tramite"


def test_llmlingua2_tramite_keeps_a_digit():
    chunks = [
        Chunk(
            id="dni",
            text="El horario de atención es de lunes a viernes de 8 a 14. Sede Sarmiento 123.",
        ),
        Chunk(id="faq", text="Preguntas frecuentes del portal ciudadano y términos."),
    ]
    out = LLMLingua2Engine().apply(
        TechniqueInput.from_call(
            "llmlingua2",
            chunks,
            {"target_tokens": 10, "backend": "offline", "scorer": "tramite"},
            UserMessage(text="¿horario de atención?"),
        )
    )
    assert any(ch.isdigit() for ch in out.chunks[0].text)
    assert out.extras["scorer"] == "tramite_token"


def test_pruning_overlap_path_stays_deterministic():
    out = _pruning(_chunks(), keep_ratio=0.5, scorer="overlap", backend="offline")
    assert out.extras["scorer"] == "overlap_lexical"
    assert SCORER_ID == "semantic_cosine"
