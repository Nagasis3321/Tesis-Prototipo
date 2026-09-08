"""Baseline truncate_chars: presupuesto global de caracteres, sin query."""

from prototipo.compression.offline.text import joined_text
from prototipo.compression.contract import (
    META_EXTRACTIVE,
    META_FAMILY,
    META_UNIT,
    TechniqueInput,
)
from prototipo.compression.modules.truncate.engine import TruncateEngine
from prototipo.compression.techniques.truncate import TruncateTechnique
from prototipo.core.context import Chunk, UserMessage


def _apply(chunks, **params):
    inp = TechniqueInput.from_call("truncate_chars", chunks, params, None)
    return TruncateEngine().apply(inp)


def test_max_chars_80_leaves_joined_text_at_most_80():
    chunks = [
        Chunk(id="tax", text="Impuesto municipal. La tasa vence el día 10. " * 8),
        Chunk(id="dni", text="Horario RENAPER de 8 a 14. Sede Posadas. " * 8),
    ]
    out = _apply(chunks, max_chars=80)
    text = joined_text(out.chunks)
    assert len(text) <= 80
    assert len(text) < len(joined_text(chunks))
    assert any("truncate_chars" in w for w in out.warnings)


def test_default_budget_is_elmisio_1200():
    chunks = [Chunk(id="pdf", text="x" * 2000)]
    out = _apply(chunks)
    assert len(joined_text(out.chunks)) <= 1200
    assert out.extras["max_chars"] == 1200
    assert TruncateTechnique.default_params["max_chars"] == 1200
    assert TruncateTechnique.requires_query is False


def test_separator_counts_in_global_budget():
    chunks = [Chunk(id="a", text="AAAA"), Chunk(id="b", text="BBBB")]
    # "AAAA\n\nBBBB" = 10; con 7 cabe "AAAA\\n\\nB" y corta a mitad de b.
    out = _apply(chunks, max_chars=7)
    assert joined_text(out.chunks) == "AAAA\n\nB"
    assert any("mitad del chunk 'b'" in w for w in out.warnings)
    assert out.chunks[-1].metadata.get("truncated") is True


def test_omits_later_chunks_when_separator_does_not_fit():
    chunks = [Chunk(id="a", text="AAAA"), Chunk(id="b", text="BBBB")]
    out = _apply(chunks, max_chars=6)
    assert [c.id for c in out.chunks] == ["a"]
    assert joined_text(out.chunks) == "AAAA"
    assert any("omitieron chunks desde 'b'" in w for w in out.warnings)


def test_does_not_mutate_input_chunks():
    meta = {"origen": "kb"}
    chunks = [Chunk(id="a", text="horario de DNI " * 20, metadata=meta)]
    original_text = chunks[0].text
    out = _apply(chunks, max_chars=40)
    assert chunks[0].text == original_text
    assert chunks[0].metadata == {"origen": "kb"}
    assert out.chunks[0] is not chunks[0]
    assert out.chunks[0].text != original_text


def test_ignores_query_and_stamps_truncate_family():
    chunks = [Chunk(id="a", text="ABCDEFGHIJKLMNOPQRSTUVWXYZ")]
    query = UserMessage(text="¿horario de DNI en RENAPER?")
    blind = _apply(chunks, max_chars=10)
    with_q = TruncateEngine().apply(
        TechniqueInput.from_call(
            "truncate_chars", chunks, {"max_chars": 10}, query
        )
    )
    assert [c.text for c in blind.chunks] == [c.text for c in with_q.chunks]
    assert blind.extras["family"] == "truncate"
    assert blind.extras["unit"] == "chunk"
    assert blind.extras["extractive"] is True
    assert blind.chunks[0].metadata[META_FAMILY] == "truncate"
    assert blind.chunks[0].metadata[META_UNIT] == "chunk"
    assert blind.chunks[0].metadata[META_EXTRACTIVE] is True


def test_extras_tokens_and_cut_char_default():
    chunks = [Chunk(id="a", text="abcd" * 50)]
    out = _apply(chunks, max_chars=80)
    assert out.extras["max_chars"] == 80
    assert out.extras["cut"] == "char"
    assert out.extras["tokens_in"] > out.extras["tokens_out"]
    assert "cut" not in TruncateTechnique.default_params


def test_max_chars_zero_yields_empty_context():
    out = _apply([Chunk(id="a", text="horario RENAPER")], max_chars=0)
    assert out.chunks == []
    assert any("contexto vacío" in w for w in out.warnings)
    assert out.extras["tokens_out"] == 0


def test_empty_input_stays_empty():
    out = _apply([])
    assert out.chunks == []
    assert out.extras["tokens_in"] == 0


def test_cut_word_is_declared_but_not_activated():
    chunks = [Chunk(id="a", text="palabra " * 20)]
    out = _apply(chunks, max_chars=20, cut="word")
    assert len(joined_text(out.chunks)) <= 20
    assert out.extras["cut"] == "char"
    assert any("cut=word no está activo" in w for w in out.warnings)
