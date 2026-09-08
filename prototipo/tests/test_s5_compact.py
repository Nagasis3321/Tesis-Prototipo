"""CompAct (yoon2024compact): drop iterativo extractivo, sin SmolLM2."""

import inspect

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    FAMILY_COMPACT,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_SENTENCE,
    TechniqueInput,
)
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.modules.compact.engine import CompactEngine
from prototipo.compression.offline.text import count_tokens, joined_text, split_sentences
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

CHUNKS = [Chunk(id=item["id"], text=item["text"]) for item in CANDIDATES]


def _apply(chunks=None, query=None, params=None):
    inp = TechniqueInput.from_call(
        "compact",
        list(chunks if chunks is not None else CHUNKS),
        {"max_tokens": 50} if params is None else params,
        query if query is not None else UserMessage(text=QUESTION),
    )
    return CompactEngine().apply(inp)


def _run_catalog(**params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build("compact")
    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name="compact",
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def test_max_tokens_50_shortens_long_fixture():
    origin_tokens = count_tokens("\n\n".join(item["text"] for item in CANDIDATES))
    state = _run_catalog(max_tokens=50)
    out = joined_text(state.candidates.chunks)
    assert count_tokens(out) < origin_tokens
    assert any("no se cargó" in w for w in state.warnings)
    assert "DNI" in out or "RENAPER" in out or "horario" in out.lower()
    engine_out = _apply(params={"max_tokens": 50})
    assert engine_out.extras["dropped"] >= 1
    assert engine_out.extras["sentences_out"] < engine_out.extras["sentences_in"]


def test_warns_local_lm_was_not_loaded():
    out = _apply()
    blob = " ".join(out.warnings).lower()
    assert "no se cargó" in blob
    assert "lm local" in blob
    assert out.extras["local_lm"]
    assert "smollm" in out.extras["local_lm"].lower()


def test_stamps_compact_sentence_extractive():
    out = _apply()
    assert out.chunks
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_COMPACT
    assert meta[META_UNIT] == UNIT_SENTENCE
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "compact"
    assert meta[META_BACKEND] == "offline"
    assert out.extras["family"] == FAMILY_COMPACT
    assert out.extras["unit"] == UNIT_SENTENCE
    assert out.extras["extractive"] is True
    assert out.extras["paper"] == "yoon2024compact"


def test_rebuild_preserves_original_sentence_order():
    chunks = [
        Chunk(
            id="mix",
            text=(
                "Horario de RENAPER de 8 a 14. "
                "La tasa municipal vence el día 10. "
                "Sede Posadas para inscripción de DNI."
            ),
        )
    ]
    out = _apply(chunks, params={"max_tokens": 20})
    surviving = split_sentences(joined_text(out.chunks))
    origin = split_sentences(chunks[0].text)
    positions = [origin.index(sentence) for sentence in surviving]
    assert positions == sorted(positions)
    assert out.extras["dropped"] >= 1


def test_is_extractive_substrings():
    out = _apply()
    origin = joined_text(CHUNKS)
    for chunk in out.chunks:
        for sentence in split_sentences(chunk.text):
            assert sentence in origin


def test_does_not_mutate_input_chunks():
    original = [Chunk(id="dni", text=DNI, metadata={"src": "renaper"})]
    snapshot_text = original[0].text
    snapshot_meta = dict(original[0].metadata)
    out = _apply(original, params={"max_tokens": 50})
    out.chunks[0].metadata["s5_family"] = "hack"
    assert original[0].text == snapshot_text
    assert original[0].metadata == snapshot_meta
    assert original[0] is not out.chunks[0]


def test_default_max_tokens_is_400():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("compact")
    assert technique.default_params["max_tokens"] == 400
    assert technique.requires_query is True
    out = _apply(params={})
    assert out.extras["max_tokens"] == 400


def test_library_backend_still_offline_and_unloaded():
    out = _apply(params={"max_tokens": 50, "backend": "library"})
    assert out.extras["backend"] == "offline"
    blob = " ".join(out.warnings).lower()
    assert "no se cargó" in blob
    assert "backend=library" in blob
    assert "no se descargó" in blob


def test_engine_source_does_not_load_transformers():
    source = inspect.getsource(CompactEngine.apply)
    module_src = inspect.getsource(inspect.getmodule(CompactEngine))
    assert "from transformers" not in module_src
    assert "AutoModel" not in source
    assert "AutoTokenizer" not in source
    assert "pipeline(" not in module_src


def test_keeps_at_least_one_sentence():
    tiny = [Chunk(id="one", text="Horario de RENAPER de 8 a 14.")]
    out = _apply(tiny, params={"max_tokens": 1})
    assert out.chunks
    assert out.extras["sentences_out"] == 1
    assert "RENAPER" in joined_text(out.chunks)
