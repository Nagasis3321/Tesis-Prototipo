"""Pruning extractivo: oración, keep_ratio, query-aware, semántico + fallback."""

from __future__ import annotations

import math

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_PRUNE,
    META_EXTRACTIVE,
    META_FAMILY,
    META_UNIT,
    UNIT_SENTENCE,
    TechniqueInput,
)
from prototipo.compression.modules.pruning.engine import SCORER_ID, PruningEngine
from prototipo.compression.modules.pruning.semantic import (
    SCORER_FALLBACK,
    SCORER_SEMANTIC,
    cosine,
    reset_semantic_cache,
    set_encode_override,
)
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

# Params deterministas para la suite sin depender de pesos MiniLM.
_OFFLINE = {"scorer": "overlap", "backend": "offline"}


def _chunks() -> list[Chunk]:
    return [Chunk(id=row["id"], text=row["text"]) for row in CANDIDATES]


def _apply(chunks: list[Chunk], **params) -> object:
    merged = {**_OFFLINE, **params}
    return PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            chunks,
            merged,
            UserMessage(text=QUESTION),
        )
    )


def _l2(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def _mock_encode(texts: list[str]) -> list[list[float]]:
    """Encoder fake: ejes dni/renaper, horario, ruido (faq/impuesto)."""
    out: list[list[float]] = []
    for text in texts:
        low = (text or "").lower()
        dni = 1.0 if any(w in low for w in ("dni", "renaper", "documento nacional")) else 0.0
        horario = 1.0 if any(w in low for w in ("horario", "cuándo", "cuando", "inscribo")) else 0.0
        ruido = 1.0 if any(w in low for w in ("impuesto", "contraseña", "faq", "términos")) else 0.0
        out.append(_l2([dni, horario, ruido]))
    return out


@pytest.fixture(autouse=True)
def _clean_semantic_hooks():
    reset_semantic_cache()
    yield
    reset_semantic_cache()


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
        ["identity", {"id": "pruning", "params": dict(_OFFLINE)}],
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
        TechniqueInput.from_call(
            "pruning",
            chunks,
            {"keep_ratio": 0.5, **_OFFLINE},
            query,
        )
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


def test_pruning_extras_sentences_and_scorer_overlap_path():
    out = _apply(_chunks(), keep_ratio=0.5)
    extras = out.extras
    assert extras["scorer"] == SCORER_FALLBACK
    assert extras["backend"] == BACKEND_OFFLINE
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
    assert spec.default_params["keep_ratio"] == 0.75
    assert spec.default_params.get("scorer") == "semantic"
    assert spec.default_params.get("backend") == "library"
    assert PruningTechnique.requires_query is True
    assert PruningTechnique.default_params["keep_ratio"] == 0.75
    assert PruningTechnique.default_params["scorer"] == "semantic"
    assert PruningTechnique.default_params["backend"] == "library"
    assert SCORER_ID == SCORER_SEMANTIC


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
            "pruning",
            [],
            {"keep_ratio": 0.5, **_OFFLINE},
            UserMessage(text="¿horario?"),
        )
    )
    assert empty.chunks == []
    assert empty.extras["sentences_in"] == 0
    assert empty.extras["sentences_out"] == 0
    assert empty.extras["scorer"] == SCORER_FALLBACK

    single = PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            [Chunk(id="solo", text="Horario de RENAPER.")],
            {"keep_ratio": 0.1, **_OFFLINE},
            UserMessage(text="¿horario RENAPER?"),
        )
    )
    assert len(single.chunks) == 1
    assert "RENAPER" in single.chunks[0].text
    assert single.extras["sentences_out"] == 1


def test_cosine_helper_is_normalized():
    assert cosine([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine([], [1.0]) == 0.0


def test_semantic_scorer_with_mock_encode_is_query_aware_and_extractive():
    set_encode_override(_mock_encode)
    chunks = [
        Chunk(
            id="mix",
            text=(
                "Términos y condiciones del portal institucional. "
                "El documento nacional se renueva en RENAPER. "
                "Preguntas frecuentes de recuperación de contraseña. "
                "El horario de atención es de 8 a 14."
            ),
        )
    ]
    origin = chunks[0].text
    query = UserMessage(text="¿cuándo renuevo el documento nacional y el horario?")
    out = PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            chunks,
            {"keep_ratio": 0.45, "scorer": "semantic", "backend": "library"},
            query,
        )
    )
    assert out.extras["scorer"] == SCORER_SEMANTIC
    assert out.extras["backend"] == BACKEND_LIBRARY
    kept = joined_text(out.chunks)
    assert "RENAPER" in kept or "horario" in kept.lower()
    assert "contraseña" not in kept.lower() or "RENAPER" in kept
    search_from = 0
    for sentence in split_sentences(kept):
        assert sentence in origin
        pos = origin.find(sentence, search_from)
        assert pos >= 0
        search_from = pos + 1


def test_semantic_offline_uses_overlap_proxy_without_weights():
    out = PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            _chunks(),
            {"keep_ratio": 0.5, "scorer": "semantic", "backend": "offline"},
            UserMessage(text=QUESTION),
        )
    )
    assert out.extras["scorer"] == SCORER_FALLBACK
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras["scorer_requested"] == "semantic"
    assert any("proxy" in w.lower() or "offline" in w.lower() for w in out.warnings)


def test_pruning_query_aware_prefers_dni_over_faq_overlap():
    chunks = [
        Chunk(id="faq", text="Términos y condiciones del sitio web institucional. " * 4),
        Chunk(
            id="dni",
            text="El horario de RENAPER es de 8 a 14. Debe llevar DNI anterior. " * 4,
        ),
    ]
    out = _apply(chunks, keep_ratio=0.35)
    kept = joined_text(out.chunks)
    assert "RENAPER" in kept or "DNI" in kept
