"""EXIT (hwang2025exit): keep/drop con ventana, no oración aislada."""

import pytest

from prototipo.compression.offline.text import count_tokens, joined_text, split_sentences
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
from prototipo.compression.modules.exit.engine import ExitEngine
from prototipo.core.context import Chunk, UserMessage


pytest.importorskip("yaml")


LONG_DNI = (
    "Inscripción de DNI en RENAPER. "
    "El horario de atención es de lunes a viernes de 8 a 14. "
    "La sede de Posadas queda en calle Sarmiento 123. "
    "Debe llevar DNI anterior, partida de nacimiento y foto 4x4. "
) * 6

CLAUSE_S1 = "El horario de atención de RENAPER es de 8 a 14."
CLAUSE_S2 = "Salvo que el feriado lo suspenda."
CLAUSE_S3 = "RENAPER emite el DNI en la sede de Posadas."
CLAUSE_TEXT = f"{CLAUSE_S1} {CLAUSE_S2} {CLAUSE_S3}"
HORARIO_QUERY = UserMessage(text="¿cuál es el horario de RENAPER?")


def _apply(chunks, query=None, params=None):
    inp = TechniqueInput.from_call(
        "exit",
        list(chunks),
        params or {},
        query,
    )
    return ExitEngine().apply(inp)


def test_long_fixture_is_shorter_than_origin():
    chunks = [Chunk(id="dni", text=LONG_DNI)]
    out = _apply(chunks, query=HORARIO_QUERY, params={"keep_ratio": 0.4})
    origin = joined_text(chunks)
    reduced = joined_text(out.chunks)
    assert reduced
    assert count_tokens(reduced) < count_tokens(origin)
    assert len(reduced) < len(origin)
    assert "RENAPER" in reduced or "DNI" in reduced or "horario" in reduced.lower()


def test_single_sentence_does_not_crash():
    chunks = [Chunk(id="one", text="Horario RENAPER de 8 a 14.")]
    out = _apply(chunks, query=HORARIO_QUERY, params={"keep_ratio": 0.1})
    assert len(out.chunks) == 1
    assert "RENAPER" in out.chunks[0].text
    assert out.extras["sentences_in"] == 1
    assert out.extras["sentences_out"] == 1
    assert out.extras["window"] == 1


def test_empty_input_stays_empty():
    out = _apply([], query=HORARIO_QUERY)
    assert out.chunks == []
    assert out.extras["sentences_in"] == 0
    assert out.extras["sentences_out"] == 0


def test_window_keeps_salvo_que_clause_isolated_score_drops_it():
    chunks = [Chunk(id="norma", text=CLAUSE_TEXT)]
    params_keep_two = {"keep_ratio": 0.55}
    with_window = _apply(chunks, query=HORARIO_QUERY, params={**params_keep_two, "window": 1})
    isolated = _apply(chunks, query=HORARIO_QUERY, params={**params_keep_two, "window": 0})
    window_text = joined_text(with_window.chunks)
    isolated_text = joined_text(isolated.chunks)
    assert "Salvo que" in window_text
    assert "Salvo que" not in isolated_text
    assert CLAUSE_S3 in isolated_text
    assert CLAUSE_S3 not in window_text


def test_output_is_extractive_plain_text_for_groq():
    chunks = [Chunk(id="dni", text=LONG_DNI)]
    out = _apply(chunks, query=HORARIO_QUERY, params={"keep_ratio": 0.5})
    reduced = joined_text(out.chunks)
    origin_sentences = set(split_sentences(LONG_DNI))
    for sentence in split_sentences(reduced):
        assert sentence in origin_sentences
    assert "<|" not in reduced
    assert "attention" not in reduced.lower()


def test_stamps_prune_sentence_extractive_metadata():
    chunks = [Chunk(id="dni", text=LONG_DNI, metadata={"src": "renaper"})]
    out = _apply(chunks, query=HORARIO_QUERY)
    assert out.chunks
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_PRUNE
    assert meta[META_UNIT] == UNIT_SENTENCE
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "exit"
    assert meta[META_BACKEND] == "offline"
    assert meta["src"] == "renaper"
    assert out.extras["family"] == FAMILY_PRUNE
    assert out.extras["unit"] == UNIT_SENTENCE
    assert out.extras["extractive"] is True
    assert out.extras["scorer"] == "overlap_window"
    assert out.extras["window"] == 1
    assert out.extras["keep_ratio"] == 0.5


def test_does_not_mutate_input_chunks():
    original = [Chunk(id="a", text=CLAUSE_TEXT, metadata={"k": "v"})]
    snapshot_text = original[0].text
    snapshot_meta = dict(original[0].metadata)
    out = _apply(original, query=HORARIO_QUERY, params={"keep_ratio": 0.5})
    assert out.chunks
    out.chunks[0].text = "mutado"
    out.chunks[0].metadata["k"] = "otro"
    assert original[0].text == snapshot_text
    assert original[0].metadata == snapshot_meta
    assert original[0] is not out.chunks[0]


def test_public_port_requires_query_and_defaults():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("exit")
    assert technique.requires_query is True
    assert technique.method_id == "exit"
    assert technique.default_params["keep_ratio"] == 0.5
    assert technique.default_params["window"] == 1
    out = technique.compress(
        [Chunk(id="dni", text=LONG_DNI)],
        {"keep_ratio": 0.4},
        query=HORARIO_QUERY,
    )
    assert out
    assert count_tokens(joined_text(out)) < count_tokens(LONG_DNI)
    assert technique.last_extras["scorer"] == "overlap_window"
    assert not any("stub" in w.lower() for w in technique.last_warnings)
