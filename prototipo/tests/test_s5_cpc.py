"""CPC: ranking oración–query (coseno BoW), keep_ratio, orden original."""

import pytest

from prototipo.compression.offline.text import bow_cosine, count_tokens, joined_text, overlap_score
from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    FAMILY_PRUNE,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_SENTENCE,
    TechniqueInput,
)
from prototipo.compression.io import CATALOG_PATH, load_mapping
from prototipo.compression.modules.cpc.engine import CpcEngine
from prototipo.compression.modules.pruning.engine import PruningEngine
from prototipo.core.context import Chunk, UserMessage


pytest.importorskip("yaml")


# Fixture corta: tres chunks, la evidencia DNI no está al inicio.
CHUNKS = [
    Chunk(id="tax", text="El impuesto inmobiliario se paga en rentas. La tasa vence el día 10."),
    Chunk(
        id="dni",
        text=(
            "Inscripción de DNI en RENAPER. "
            "El horario de atención es de lunes a viernes de 8 a 14. "
            "La sede de Posadas queda en calle Sarmiento 123."
        ),
    ),
    Chunk(id="faq", text="Preguntas frecuentes del portal. Cómo crear un usuario y recuperar la contraseña."),
]
QUESTION = UserMessage(text="¿cuál es el horario de inscripción de DNI en RENAPER?")


def _apply(chunks=None, query=None, params=None, method_id="cpc"):
    inp = TechniqueInput.from_call(
        method_id,
        list(chunks if chunks is not None else CHUNKS),
        params or {"keep_ratio": 0.4},
        query if query is not None else QUESTION,
    )
    return CpcEngine().apply(inp)


def test_shortens_fixture_and_keeps_query_evidence():
    origin = joined_text(CHUNKS)
    out = _apply()
    text = joined_text(out.chunks)
    assert count_tokens(text) < count_tokens(origin)
    assert len(text) < len(origin)
    lowered = text.lower()
    assert "dni" in lowered or "renaper" in lowered or "horario" in lowered


def test_extras_declare_bow_cosine_and_catalog_citation():
    out = _apply()
    assert out.extras["scorer"] == "bow_cosine"
    assert out.extras["citation"] == "liskavets2024cpc"
    assert out.extras["keep_ratio"] == 0.4
    assert out.extras["sentences_out"] < out.extras["sentences_in"]
    assert out.extras["sentences_out"] >= 1
    assert out.extras["family"] == FAMILY_PRUNE
    assert out.extras["unit"] == UNIT_SENTENCE
    assert out.extras["extractive"] is True
    assert out.extras["backend"] == "offline"
    assert out.extras["method_id"] == "cpc"


def test_stamps_prune_sentence_extractive():
    out = _apply()
    assert out.chunks
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_PRUNE
    assert meta[META_UNIT] == UNIT_SENTENCE
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "cpc"
    assert meta[META_BACKEND] == "offline"


def test_keeps_original_sentence_order():
    chunks = [
        Chunk(id="a", text="Alpha irrelevante municipal. Horario de DNI en RENAPER."),
        Chunk(id="b", text="Beta irrelevante. Inscripción de DNI el lunes."),
    ]
    out = _apply(chunks, params={"keep_ratio": 0.5})
    text = joined_text(out.chunks)
    pos_horario = text.lower().find("horario")
    pos_inscripcion = text.lower().find("inscripción")
    if pos_inscripcion < 0:
        pos_inscripcion = text.lower().find("inscripcion")
    assert pos_horario != -1 and pos_inscripcion != -1
    assert pos_horario < pos_inscripcion
    assert [c.id for c in out.chunks] == ["a", "b"]


def test_output_is_extractive_substrings():
    origin = " ".join(c.text for c in CHUNKS)
    out = _apply()
    for chunk in out.chunks:
        for piece in chunk.text.split():
            assert piece in origin


def test_does_not_mutate_input_chunks():
    original = [
        Chunk(id="a", text="Horario de DNI en RENAPER. Texto de relleno municipal.", metadata={"src": "kb"}),
    ]
    snapshot_text = original[0].text
    snapshot_meta = dict(original[0].metadata)
    out = _apply(original)
    out.chunks[0].metadata["s5_family"] = "hack"
    assert original[0].text == snapshot_text
    assert original[0].metadata == snapshot_meta
    assert original[0] is not out.chunks[0]


def test_cpc_scorer_differs_from_pruning_overlap():
    """Dos ids: cobertura de query terms (pruning) vs coseno BoW (CPC)."""
    query = "dni horario"
    long_cover = Chunk(
        id="cover",
        text="dni horario sede requisitos foto partida arancel formulario.",
    )
    focused_repeat = Chunk(id="repeat", text="dni dni dni dni.")
    pair = [long_cover, focused_repeat]
    q = UserMessage(text=query)

    assert overlap_score(query, long_cover.text) > overlap_score(query, focused_repeat.text)
    assert bow_cosine(query, focused_repeat.text) > bow_cosine(query, long_cover.text)

    # 0.2 deja ~1 oración: CPC elige la repetición; pruning, la de mayor cobertura.
    cpc = CpcEngine().apply(
        TechniqueInput.from_call("cpc", pair, {"keep_ratio": 0.2}, q)
    )
    pruning = PruningEngine().apply(
        TechniqueInput.from_call(
            "pruning",
            pair,
            {"keep_ratio": 0.2, "scorer": "overlap", "backend": "offline"},
            q,
        )
    )
    assert cpc.extras["scorer"] == "bow_cosine"
    assert pruning.extras["scorer"] == "overlap_lexical"
    assert joined_text(cpc.chunks) != joined_text(pruning.chunks)
    assert "dni dni" in joined_text(cpc.chunks).lower()
    assert "horario" in joined_text(pruning.chunks).lower()


def test_keep_ratio_one_keeps_all_sentences():
    out = _apply(params={"keep_ratio": 1.0})
    assert out.extras["sentences_in"] == out.extras["sentences_out"]
    assert {c.id for c in out.chunks} == {c.id for c in CHUNKS}


def test_empty_input_stays_empty():
    out = _apply([])
    assert out.chunks == []
    assert out.extras["sentences_in"] == 0
    assert out.extras["sentences_out"] == 0
    assert out.extras["scorer"] == "bow_cosine"


def test_public_port_requires_query_and_exposes_extras():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("cpc")
    assert technique.requires_query is True
    assert technique.method_id == "cpc"
    assert technique.default_params["keep_ratio"] == 0.5
    assert getattr(technique, "citation", None) == "liskavets2024cpc"
    out = technique.compress(list(CHUNKS), {"keep_ratio": 0.4}, query=QUESTION)
    assert count_tokens(joined_text(out)) < count_tokens(joined_text(CHUNKS))
    assert technique.last_extras["scorer"] == "bow_cosine"
    assert technique.last_extras["citation"] == "liskavets2024cpc"
    assert not any("stub" in w.lower() for w in technique.last_warnings)


def test_methods_yaml_citation_is_catalog_key_not_anteproyecto():
    raw = load_mapping(CATALOG_PATH)["methods"]["cpc"]
    blob = " ".join(str(v) for v in raw.values())
    assert raw["citation"] == "liskavets2024cpc"
    assert "liskavets2024cpc" in blob
    assert "liskavets2025cpc" in blob
    assert "arXiv:2409.01227" in blob or "2409.01227" in blob
