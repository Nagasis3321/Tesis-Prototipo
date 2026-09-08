"""Pruning extractivo: oración, keep_ratio en tokens, query-aware, sin mutar."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    FAMILY_PRUNE,
    META_EXTRACTIVE,
    META_FAMILY,
    META_UNIT,
    UNIT_SENTENCE,
    TechniqueInput,
)
from prototipo.compression.modules.pruning.engine import SCORER_ID, PruningEngine
from prototipo.compression.offline.text import count_tokens, joined_text, split_sentences
from prototipo.compression.techniques.pruning import PruningTechnique
from prototipo.core.context import Chunk, UserMessage
from prototipo.generation import generate_labeled_contexts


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

SHORT_COMPARE = [
    {"id": "a", "text": "Horarios del registro civil de Posadas."},
    {"id": "b", "text": "Requisitos para el DNI."},
]


def _chunks() -> list[Chunk]:
    return [Chunk(id=row["id"], text=row["text"]) for row in CANDIDATES]


def _apply(chunks: list[Chunk], **params) -> object:
    return PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            chunks,
            params,
            UserMessage(text=QUESTION),
        )
    )


def test_pruning_shortens_long_fixture():
    chunks = _chunks()
    out = _apply(chunks, keep_ratio=0.4)
    origin = joined_text(chunks)
    text = joined_text(out.chunks)
    assert len(text) < len(origin)
    assert count_tokens(text) < count_tokens(origin)
    assert "DNI" in text or "RENAPER" in text


def test_pruning_short_compare_texts_do_not_crash():
    bundle = generate_labeled_contexts(
        "¿Cuál es el horario?",
        ["identity", "pruning"],
        candidates=SHORT_COMPARE,
    )
    by_id = bundle.by_technique()
    pruning_text = by_id["pruning"].reduced.text or ""
    identity_text = by_id["identity"].reduced.text or ""
    assert by_id["pruning"].reduced.chunks
    assert len(pruning_text) <= len(identity_text)


def test_pruning_is_extractive_and_keeps_original_sentence_order():
    chunks = [
        Chunk(
            id="tramite",
            text=(
                "El horario de RENAPER es de 8 a 14. "
                "Plantilla legal del interesado deberá. "
                "La sede de Posadas queda en Sarmiento. "
                "Términos y condiciones del portal. "
                "Debe llevar DNI anterior y foto 4x4."
            ),
        )
    ]
    origin = chunks[0].text
    out = _apply(chunks, keep_ratio=0.45)
    assert out.chunks
    search_from = 0
    for sentence in split_sentences(out.chunks[0].text):
        assert sentence in origin
        pos = origin.find(sentence, search_from)
        assert pos >= 0
        search_from = pos + 1


def test_pruning_keep_ratio_is_token_budget_not_half_chunks():
    chunks = [
        Chunk(
            id="alpha",
            text=(
                "El horario de RENAPER es de 8 a 14. "
                "Plantilla legal del interesado deberá presentarse. "
                "Términos y condiciones del portal institucional. "
            ),
        ),
        Chunk(
            id="beta",
            text=(
                "La sede de Posadas queda en Sarmiento 123. "
                "Preguntas frecuentes de recuperación de contraseña. "
                "Encabezado reiterado del formulario municipal. "
            ),
        ),
        Chunk(
            id="gamma",
            text=(
                "Debe llevar DNI anterior y foto 4x4. "
                "Cómo crear un usuario en el sitio web. "
                "El ciudadano deberá completar el recuadro. "
            ),
        ),
    ]
    query = UserMessage(text="¿horario RENAPER Posadas DNI?")
    out = PruningEngine().apply(
        TechniqueInput.from_call("pruning", chunks, {"keep_ratio": 0.5}, query)
    )
    origin_tokens = count_tokens(joined_text(chunks))
    out_tokens = count_tokens(joined_text(out.chunks))
    assert 1 < len(out.chunks) <= len(chunks)
    assert out_tokens < origin_tokens
    kept = joined_text(out.chunks)
    assert "RENAPER" in kept or "Posadas" in kept or "DNI" in kept
    assert out.extras["sentences_out"] < out.extras["sentences_in"]


def test_pruning_does_not_mutate_input():
    meta = {"marca": "entrada"}
    original_text = "Horario de DNI en RENAPER de 8 a 14. Sede Posadas. Impuesto municipal."
    chunk = Chunk(id="dni", text=original_text, metadata=meta)
    out = _apply([chunk], keep_ratio=0.4)
    assert chunk.text == original_text
    assert chunk.metadata == {"marca": "entrada"}
    assert chunk.metadata is meta
    assert out.chunks[0] is not chunk


def test_pruning_extras_sentences_and_scorer():
    out = _apply(_chunks(), keep_ratio=0.5)
    extras = out.extras
    assert extras["scorer"] == SCORER_ID
    assert extras["sentences_in"] > extras["sentences_out"] >= 1
    assert extras["keep_ratio"] == 0.5
    assert extras["family"] == FAMILY_PRUNE
    assert extras["unit"] == UNIT_SENTENCE
    assert extras["extractive"] is True
    assert out.chunks[0].metadata[META_FAMILY] == FAMILY_PRUNE
    assert out.chunks[0].metadata[META_UNIT] == UNIT_SENTENCE
    assert out.chunks[0].metadata[META_EXTRACTIVE] is True


def test_catalog_requires_query_and_default_keep_ratio():
    spec = MethodCatalog.from_file().spec("pruning")
    assert spec.requires_query is True
    assert spec.default_params["keep_ratio"] == 0.5
    assert PruningTechnique.requires_query is True
    assert PruningTechnique.default_params["keep_ratio"] == 0.5


def test_keep_ratio_one_keeps_all_sentences():
    chunks = _chunks()
    origin = joined_text(chunks)
    out = _apply(chunks, keep_ratio=1.0)
    assert out.extras["sentences_in"] == out.extras["sentences_out"]
    assert set(split_sentences(joined_text(out.chunks))) == set(split_sentences(origin))


def test_keep_ratio_zero_still_keeps_one_sentence():
    out = _apply(_chunks(), keep_ratio=0.0)
    assert out.chunks
    assert out.extras["sentences_out"] == 1
    assert "DNI" in joined_text(out.chunks) or "RENAPER" in joined_text(out.chunks)


def test_pruning_empty_and_one_sentence_do_not_crash():
    empty = PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning", [], {"keep_ratio": 0.5}, UserMessage(text="¿horario?")
        )
    )
    assert empty.chunks == []
    assert empty.extras["sentences_in"] == 0
    assert empty.extras["sentences_out"] == 0
    assert empty.extras["scorer"] == SCORER_ID

    single = PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            [Chunk(id="solo", text="Horario de RENAPER.")],
            {"keep_ratio": 0.1},
            UserMessage(text="¿horario RENAPER?"),
        )
    )
    assert len(single.chunks) == 1
    assert "RENAPER" in single.chunks[0].text
    assert single.extras["sentences_out"] == 1
