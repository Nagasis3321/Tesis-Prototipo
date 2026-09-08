"""LongLLMLingua: coarse-to-fine, más corto que identity, sin copiar engines."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    FAMILY_PROMPT,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_TOKEN,
    TechniqueInput,
)
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.modules.longllmlingua.engine import LongLLMLinguaEngine
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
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

CHUNKS = [
    Chunk(id="tax", text=TAX),
    Chunk(id="dni", text=DNI),
    Chunk(id="faq", text=FAQ),
]

QUESTION = UserMessage(text="¿cuándo inscribo el DNI y cuál es el horario de RENAPER?")


def _apply(chunks=None, query=None, params=None):
    inp = TechniqueInput.from_call(
        "longllmlingua",
        list(chunks if chunks is not None else CHUNKS),
        params or {"target_tokens": 40, "coarse_top_n": 2, "backend": "offline"},
        query if query is not None else QUESTION,
    )
    return LongLLMLinguaEngine().apply(inp)


def _run_catalog(**params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build("longllmlingua")
    state = CompressionState(
        user_message=as_user_message(QUESTION.text),
        candidates=as_candidates(
            [{"id": c.id, "text": c.text} for c in CHUNKS]
        ),
        sequence_name="longllmlingua",
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def test_shorter_than_identity_on_long_fixture():
    out = _apply()
    origin = joined_text(CHUNKS)
    assert count_tokens(joined_text(out.chunks)) < count_tokens(origin)


def test_hits_token_budget_after_fine():
    out = _apply(params={"target_tokens": 40, "coarse_top_n": 2})
    assert count_tokens(joined_text(out.chunks)) <= 48
    assert out.extras["target_tokens"] == 40
    assert out.extras["tokens_after_coarse"] <= count_tokens(joined_text(CHUNKS))
    assert out.extras["tokens_after_coarse"] >= out.extras["tokens_out"]


def test_coarse_selects_documents_before_token_drop():
    out = _apply(params={"target_tokens": 40, "coarse_top_n": 1})
    assert out.extras["coarse_top_n"] == 1
    assert out.extras["coarse_selected_ids"] == ["dni"]
    text = joined_text(out.chunks).upper()
    assert "DNI" in text or "RENAPER" in text
    assert "INMOBILIARIO" not in text


def test_stamps_prompt_token_extractive_metadata():
    out = _apply()
    assert out.chunks
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_PROMPT
    assert meta[META_UNIT] == UNIT_TOKEN
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "longllmlingua"
    assert meta[META_BACKEND] == "offline"
    assert out.extras["family"] == FAMILY_PROMPT
    assert out.extras["unit"] == UNIT_TOKEN
    assert out.extras["extractive"] is True
    assert out.extras["citation"] == "jiang2024longllmlingua"


def test_composes_rerank_and_llmlingua2_via_technique_input():
    engine = LongLLMLinguaEngine()
    assert type(engine.coarse).__name__ == "RerankEngine"
    assert type(engine.fine).__name__ == "LLMLingua2Engine"
    out = engine.apply(
        TechniqueInput.from_call(
            "longllmlingua",
            list(CHUNKS),
            {"target_tokens": 40, "coarse_top_n": 2},
            QUESTION,
        )
    )
    assert any("coarse-to-fine" in w for w in out.warnings)
    assert any("se descartaron" in w for w in out.warnings)
    assert any("offline" in w and "PromptCompressor" in w for w in out.warnings)
    assert not any("stub" in w.lower() for w in out.warnings)


def test_does_not_mutate_input_chunks():
    original = [
        Chunk(id="a", text=DNI, metadata={"src": "renaper"}),
        Chunk(id="b", text=TAX, metadata={"src": "rentas"}),
    ]
    snapshot = [(c.id, c.text, dict(c.metadata)) for c in original]
    out = _apply(original, params={"target_tokens": 30, "coarse_top_n": 1})
    assert [(c.id, c.text, dict(c.metadata)) for c in original] == snapshot
    assert original[0] is not out.chunks[0]


def test_catalog_port_requires_query_and_default_params():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("longllmlingua")
    assert technique.requires_query is True
    assert technique.method_id == "longllmlingua"
    assert technique.default_params["target_tokens"] == 400
    assert technique.default_params["coarse_top_n"] == 5
    assert getattr(technique, "citation", None) == "jiang2024longllmlingua"
    out = technique.compress(
        list(CHUNKS),
        {"target_tokens": 40, "coarse_top_n": 2, "backend": "offline"},
        query=QUESTION,
    )
    origin = "\n\n".join(c.text for c in CHUNKS)
    assert count_tokens(joined_text(out)) < count_tokens(origin)
    assert technique.last_extras["coarse_selected_ids"]
    assert technique.last_extras["citation"] == "jiang2024longllmlingua"


def test_standalone_already_does_fine_no_second_llmlingua2():
    """Un paso longllmlingua ya poda tokens; no hace falta encadenar llmlingua2."""
    state = _run_catalog(target_tokens=40, coarse_top_n=2, backend="offline")
    assert count_tokens(joined_text(state.candidates.chunks)) <= 48
    assert any("coarse-to-fine" in w for w in state.warnings)
    assert any("offline" in w for w in state.warnings)
