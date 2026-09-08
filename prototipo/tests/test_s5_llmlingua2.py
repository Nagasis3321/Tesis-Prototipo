"""LLMLingua-2 offline: presupuesto de tokens, warning y contrato extractivo."""

import importlib.util

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.compression.contract import (
    BACKEND_OFFLINE,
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
from prototipo.compression.modules.llmlingua2.engine import (
    LLMLingua2Engine,
    drop_tokens_to_budget,
)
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

CANDIDATES = [
    {"id": "tax", "text": TAX},
    {"id": "dni", "text": DNI},
    {"id": "faq", "text": FAQ},
]

QUESTION = "¿cuándo inscribo el DNI y cuál es el horario de RENAPER?"

ORIGIN = "\n\n".join(c["text"] for c in CANDIDATES)


def _chunks() -> list[Chunk]:
    return [Chunk(id=c["id"], text=c["text"]) for c in CANDIDATES]


def _apply(chunks=None, params=None, query=None, method_id: str = "llmlingua2"):
    inp = TechniqueInput.from_call(
        method_id,
        list(chunks if chunks is not None else _chunks()),
        params if params is not None else {"target_tokens": 30, "backend": "offline"},
        query if query is not None else UserMessage(text=QUESTION),
    )
    return LLMLingua2Engine().apply(inp)


def _run_catalog(**params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build("llmlingua2")
    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name="llmlingua2",
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def test_offline_target_tokens_30_is_shorter_than_origin():
    state = _run_catalog(target_tokens=30, backend="offline")
    out = joined_text(state.candidates.chunks)
    assert count_tokens(out) < count_tokens(ORIGIN)
    assert count_tokens(out) <= 36


def test_offline_warning_mentions_offline():
    state = _run_catalog(target_tokens=30, backend="offline")
    assert any("offline" in w for w in state.warnings)
    assert any("PromptCompressor" in w or "offline" in w for w in state.warnings)


def test_single_compressed_chunk_keeps_source_ids():
    out = _apply()
    assert len(out.chunks) == 1
    chunk = out.chunks[0]
    assert chunk.id == "compressed"
    assert chunk.metadata["source_ids"] == ["tax", "dni", "faq"]


def test_stamps_prompt_token_extractive_metadata():
    out = _apply()
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_PROMPT
    assert meta[META_UNIT] == UNIT_TOKEN
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "llmlingua2"
    assert meta[META_BACKEND] == BACKEND_OFFLINE
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras["target_tokens"] == 30


def test_keeps_query_terms_and_original_surface():
    out = _apply()
    text = out.chunks[0].text
    lowered = text.lower()
    assert "dni" in lowered or "renaper" in lowered or "horario" in lowered
    origin_tokens = {w for w in ORIGIN.replace(".", " ").split() if w}
    for token in text.split():
        assert token in origin_tokens or token.lower() in ORIGIN.lower()


def test_does_not_mutate_input_chunks():
    original = _chunks()
    snapshot = [(c.id, c.text, dict(c.metadata)) for c in original]
    _apply(original)
    assert [(c.id, c.text, dict(c.metadata)) for c in original] == snapshot


def test_drop_tokens_to_budget_is_extractive_and_under_budget():
    compressed = drop_tokens_to_budget(ORIGIN, QUESTION, 30)
    assert count_tokens(compressed) <= 36
    assert count_tokens(compressed) < count_tokens(ORIGIN)
    assert "DNI" in compressed or "RENAPER" in compressed or "horario" in compressed.lower()


def test_already_under_budget_keeps_original_surface():
    chunks = [Chunk(id="a", text="Horario RENAPER de 8 a 14.")]
    out = _apply(chunks, params={"target_tokens": 400, "backend": "offline"})
    assert out.chunks[0].text == "Horario RENAPER de 8 a 14."
    assert out.extras["tokens_in"] == out.extras["tokens_out"]


def test_default_backend_is_offline():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("llmlingua2")
    assert technique.requires_query is True
    assert technique.default_params["backend"] == "offline"
    assert technique.default_params["target_tokens"] == 400


def test_library_backend_raises_without_downloading_promptcompressor():
    if importlib.util.find_spec("llmlingua") is not None:
        pytest.skip("llmlingua instalado; la suite no llama a PromptCompressor")
    with pytest.raises(ImportError, match="llmlingua|LLMLingua"):
        _apply(params={"target_tokens": 30, "backend": "library"})
