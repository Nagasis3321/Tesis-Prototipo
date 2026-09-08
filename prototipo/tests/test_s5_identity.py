"""Identity (C0): passthrough, inmutabilidad y extras ratio 1.0."""

import pytest

from prototipo.compression.offline.text import joined_text
from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    FAMILY_CONTROL,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_CHUNK,
    TechniqueInput,
)
from prototipo.compression.modules.identity.engine import IdentityEngine
from prototipo.core.context import Chunk, UserMessage


pytest.importorskip("yaml")


CHUNKS = [
    Chunk(id="tax", text="Tasa municipal. Vence el día 10.", metadata={"src": "rentas"}),
    Chunk(id="dni", text="Horario RENAPER de 8 a 14. Sede Posadas.", metadata={"src": "renaper"}),
]


def _apply(chunks=None, query=None, params=None):
    inp = TechniqueInput.from_call(
        "identity",
        list(chunks if chunks is not None else CHUNKS),
        params or {},
        query,
    )
    return IdentityEngine().apply(inp)


def test_concatenated_text_is_identical_to_input():
    out = _apply()
    assert joined_text(out.chunks) == joined_text(CHUNKS)


def test_does_not_mutate_input_chunks():
    original = [
        Chunk(id="a", text="texto original", metadata={"k": "v"}),
    ]
    snapshot_text = original[0].text
    snapshot_meta = dict(original[0].metadata)
    out = _apply(original)
    out.chunks[0].text = "mutado"
    out.chunks[0].metadata["k"] = "otro"
    out.chunks[0].metadata["s5_family"] = "hack"
    assert original[0].text == snapshot_text
    assert original[0].metadata == snapshot_meta
    assert original[0] is not out.chunks[0]


def test_extras_tokens_equal_and_ratio_one():
    out = _apply()
    assert out.extras["tokens_in"] == out.extras["tokens_out"]
    assert out.extras["ratio"] == 1.0
    assert out.extras["tokens_in"] > 0


def test_stamps_control_chunk_extractive_metadata():
    out = _apply()
    assert out.chunks
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_CONTROL
    assert meta[META_UNIT] == UNIT_CHUNK
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "identity"
    assert meta[META_BACKEND] == "offline"
    assert meta["src"] == "rentas"


def test_no_stub_warnings():
    out = _apply()
    assert out.warnings == []
    assert not any("stub" in w.lower() for w in out.warnings)


def test_query_and_params_do_not_change_text():
    query = UserMessage(text="¿horario de DNI en RENAPER?")
    with_query = _apply(query=query, params={"max_chars": 8, "keep_ratio": 0.1})
    bare = _apply()
    assert joined_text(with_query.chunks) == joined_text(bare.chunks) == joined_text(CHUNKS)


def test_empty_input_stays_empty_with_ratio_one():
    out = _apply([])
    assert out.chunks == []
    assert out.extras["tokens_in"] == out.extras["tokens_out"] == 0
    assert out.extras["ratio"] == 1.0
    assert out.warnings == []


def test_public_port_compress_keeps_text_and_requires_no_query():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("identity")
    assert technique.requires_query is False
    assert technique.method_id == "identity"
    out = technique.compress(list(CHUNKS), {}, query=None)
    assert joined_text(out) == joined_text(CHUNKS)
    assert technique.last_extras["tokens_in"] == technique.last_extras["tokens_out"]
    assert technique.last_extras["ratio"] == 1.0
    assert technique.last_warnings == []
