"""RECOMP extractivo y alias summarization (misma clase / mismo motor)."""

import pytest

from prototipo.compression.offline.text import count_tokens, joined_text, split_sentences
from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    FAMILY_SUMMARIZE,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_SENTENCE,
    TechniqueInput,
)
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.modules.recomp.engine import RecompEngine
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.compression.techniques.recomp import RecompTechnique
from prototipo.compression.techniques.summarization import SummarizationTechnique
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


def _run(method_id: str, **params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build(method_id)
    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name=method_id,
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def _engine(chunks, query: str, method_id="recomp", **params):
    inp = TechniqueInput.from_call(
        method_id,
        list(chunks),
        params,
        UserMessage(text=query),
    )
    return RecompEngine().apply(inp)


def test_family_unit_extractive_and_default_budget():
    catalog = MethodCatalog.from_file()
    for method_id in ("recomp", "summarization"):
        spec = catalog.spec(method_id)
        assert spec.requires_query is True
        assert spec.default_params["max_tokens"] == 256
        technique = catalog.build(method_id)
        assert technique.method_id == method_id
        assert isinstance(technique, RecompTechnique)
    assert isinstance(catalog.build("summarization"), SummarizationTechnique)
    assert type(catalog.build("recomp")) is RecompTechnique

    chunks = [Chunk(id="dni", text="Horario de DNI en RENAPER de 8 a 14.")]
    out = _engine(chunks, "¿horario de DNI en RENAPER?")
    assert out.extras["family"] == FAMILY_SUMMARIZE
    assert out.extras["unit"] == UNIT_SENTENCE
    assert out.extras["extractive"] is True
    assert out.extras["mode"] == "extractive"
    assert out.extras["selective_augmentation"] is False
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_SUMMARIZE
    assert meta[META_UNIT] == UNIT_SENTENCE
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "recomp"


def test_alias_same_params_same_text():
    recomp = _run("recomp", max_tokens=40)
    summary = _run("summarization", max_tokens=40)
    assert joined_text(recomp.candidates.chunks) == joined_text(summary.candidates.chunks)

    chunks = [Chunk(id="dni", text="Inscripción de DNI en RENAPER. El horario es de 8 a 14.")]
    query = UserMessage(text="¿horario de DNI en RENAPER?")
    via_recomp = RecompTechnique().compress(chunks, {"max_tokens": 32}, query)
    via_alias = SummarizationTechnique().compress(chunks, {"max_tokens": 32}, query)
    assert joined_text(via_recomp) == joined_text(via_alias)


def test_dni_fixture_is_not_empty_when_there_is_overlap():
    state = _run("summarization", max_tokens=40)
    text = joined_text(state.candidates.chunks)
    assert text.strip()
    lowered = text.lower()
    assert "dni" in lowered or "renaper" in lowered or "horario" in lowered
    assert count_tokens(text) <= 48


def test_rebuilds_in_original_order():
    chunks = [
        Chunk(
            id="mix",
            text=(
                "Alpha tiene DNI. "
                "Beta no aporta nada de esto. "
                "Gamma es RENAPER y horario."
            ),
        )
    ]
    out = _engine(chunks, "RENAPER horario DNI", max_tokens=256)
    text = joined_text(out.chunks)
    assert "Alpha tiene DNI." in text
    assert "Gamma es RENAPER y horario." in text
    assert "Beta no aporta" not in text
    assert text.index("Alpha") < text.index("Gamma")


def test_keeps_literal_sentences_no_paraphrase():
    origin = (
        "Inscripción de DNI en RENAPER. "
        "El horario de atención es de lunes a viernes de 8 a 14. "
        "La tasa municipal vence el día 10."
    )
    out = _engine(
        [Chunk(id="a", text=origin)],
        "¿horario de DNI en RENAPER?",
        max_tokens=256,
    )
    text = joined_text(out.chunks)
    for sentence in split_sentences(text):
        assert sentence in origin


def test_selective_augmentation_only_when_all_scores_zero():
    noise = [Chunk(id="tax", text="La tasa municipal vence el día 10. Pago en rentas.")]
    empty = _engine(noise, "¿cómo inscribo el DNI en RENAPER?", max_tokens=256)
    assert empty.chunks == []
    assert empty.extras["selective_augmentation"] is True
    assert empty.extras["sentences_out"] == 0
    assert any("selective augmentation" in w for w in empty.warnings)

    useful = [Chunk(id="dni", text="Inscripción de DNI en RENAPER. El horario es de 8 a 14.")]
    kept = _engine(useful, "¿cómo inscribo el DNI en RENAPER?", max_tokens=256)
    assert kept.chunks
    assert kept.extras["selective_augmentation"] is False
    assert "DNI" in joined_text(kept.chunks) or "RENAPER" in joined_text(kept.chunks)


def test_does_not_mutate_input_chunks():
    original = [Chunk(id="dni", text="Horario de DNI en RENAPER de 8 a 14.", metadata={"src": "kb"})]
    snapshot_text = original[0].text
    snapshot_meta = dict(original[0].metadata)
    out = _engine(original, "¿horario DNI RENAPER?")
    out.chunks[0].text = "mutado"
    out.chunks[0].metadata["src"] = "otro"
    assert original[0].text == snapshot_text
    assert original[0].metadata == snapshot_meta
    assert original[0] is not out.chunks[0]


def test_query_aware_prefers_dni_over_tax_in_fixture():
    state = _run("recomp", max_tokens=40)
    text = joined_text(state.candidates.chunks)
    assert "RENAPER" in text or "DNI" in text
    assert "impuesto inmobiliario" not in text.lower()
