"""Baseline truncate_chars: presupuesto global de caracteres, sin query."""

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.offline.text import joined_text
from prototipo.compression.contract import (
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    TechniqueInput,
)
from prototipo.compression.modules.truncate.engine import TruncateEngine
from prototipo.compression.techniques.truncate import TruncateTechnique
from prototipo.core.context import Chunk, UserMessage


def _apply(chunks, **params):
    inp = TechniqueInput.from_call("truncate_chars", chunks, params, None)
    return TruncateEngine().apply(inp)


def _concat(chunks) -> str:
    """Misma fórmula que el motor: \\n\\n entre chunks, vacíos incluidos al medir."""
    return "\n\n".join((c.text or "") for c in chunks)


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


def test_exact_budget_equals_prefix_of_concat():
    """Presupuesto exacto: corte intra-chunk = prefijo literal del concatenado."""
    chunks = [
        Chunk(id="a", text="AAAAAAAAAA"),
        Chunk(id="b", text="BBBBBBBBBB"),
        Chunk(id="c", text="CCCCCCCCCC"),
    ]
    full = _concat(chunks)
    # 7 cae a mitad del primer chunk → longitud exacta max_chars.
    out = _apply(chunks, max_chars=7)
    text = _concat(out.chunks)
    assert text == full[:7]
    assert len(text) == 7
    # 15 = 10 + sep(2) + 3 → "AAAAAAAAAA\n\nBBB"
    out15 = _apply(chunks, max_chars=15)
    assert _concat(out15.chunks) == full[:15]
    assert len(_concat(out15.chunks)) == 15
    # Cabe entero → clones, mismo concatenado.
    intact = _apply(chunks, max_chars=len(full))
    assert _concat(intact.chunks) == full
    # Si el techo cae sobre el separador, no se deja \\n\\n colgando.
    out12 = _apply(chunks, max_chars=12)
    assert _concat(out12.chunks) == "AAAAAAAAAA"
    assert len(_concat(out12.chunks)) <= 12
    assert full.startswith(_concat(out12.chunks))


def test_preserves_prefix_order_not_relevance():
    """Preservación de prefijo: el inicio del concatenado sobrevive; la cola no."""
    chunks = [
        Chunk(id="head", text="INICIO_TRAMITE_XXXX"),
        Chunk(id="tail", text="COLA_HORARIO_RENAPER_YYYY"),
    ]
    out = _apply(chunks, max_chars=18)
    text = joined_text(out.chunks)
    assert text.startswith("INICIO_TRAMITE")
    assert "RENAPER" not in text
    assert [c.id for c in out.chunks] == ["head"]


def test_default_budget_is_elmisio_1200():
    chunks = [Chunk(id="pdf", text="x" * 2000)]
    out = _apply(chunks)
    assert len(joined_text(out.chunks)) <= 1200
    assert out.extras["max_chars"] == 1200
    assert TruncateTechnique.default_params["max_chars"] == 1200
    assert TruncateTechnique.default_params["cut"] == "char"
    assert TruncateTechnique.requires_query is False


def test_under_budget_returns_intact_clones():
    chunks = [
        Chunk(id="a", text="corto", metadata={"k": 1}),
        Chunk(id="b", text="tambien"),
    ]
    out = _apply(chunks, max_chars=1200)
    assert [c.text for c in out.chunks] == [c.text for c in chunks]
    assert out.chunks[0] is not chunks[0]
    assert out.chunks[0].metadata.get("truncated") is not True
    assert out.warnings == []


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


def test_query_agnostic_same_output_with_or_without_query():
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
    assert blind.chunks[0].metadata[META_METHOD] == "truncate_chars"


def test_extras_tokens_and_cut_char_default():
    chunks = [Chunk(id="a", text="abcd" * 50)]
    out = _apply(chunks, max_chars=80)
    assert out.extras["max_chars"] == 80
    assert out.extras["cut"] == "char"
    assert out.extras["tokens_in"] > out.extras["tokens_out"]


def test_max_chars_zero_yields_empty_context():
    out = _apply([Chunk(id="a", text="horario RENAPER")], max_chars=0)
    assert out.chunks == []
    assert any("contexto vacío" in w for w in out.warnings)
    assert out.extras["tokens_out"] == 0


def test_max_chars_one_keeps_single_char_prefix():
    """Edge: max_chars pequeño (1) — tijera deja exactamente 1 carácter."""
    chunks = [Chunk(id="a", text="HORARIO"), Chunk(id="b", text="COLA")]
    out = _apply(chunks, max_chars=1)
    assert _concat(out.chunks) == "H"
    assert out.chunks[0].metadata.get("truncated") is True
    assert len(out.chunks) == 1


def test_empty_chunk_in_middle_does_not_crash():
    chunks = [
        Chunk(id="a", text="AAAA"),
        Chunk(id="empty", text=""),
        Chunk(id="b", text="BBBB"),
    ]
    out = _apply(chunks, max_chars=1200)
    assert [c.id for c in out.chunks] == ["a", "empty", "b"]
    cut = _apply(chunks, max_chars=5)
    assert _concat(cut.chunks).startswith("AAAA")
    assert len(_concat(cut.chunks)) <= 5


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


def test_unknown_param_warns_and_is_ignored():
    chunks = [Chunk(id="a", text="abcdef")]
    out = _apply(chunks, max_chars=1200, foo_bar=1)
    assert [c.text for c in out.chunks] == ["abcdef"]
    assert any("param 'foo_bar' ignorado" in w for w in out.warnings)


def test_method_catalog_wires_truncate_chars():
    catalog = MethodCatalog.from_file()
    spec = catalog.spec("truncate_chars")
    assert spec.requires_query is False
    assert spec.default_params["max_chars"] == 1200
    assert spec.default_params["cut"] == "char"
    technique = catalog.build("truncate_chars")
    assert technique.method_id == "truncate_chars"
    assert technique.requires_query is False
    assert technique.default_params["max_chars"] == 1200
    assert technique.default_params["cut"] == "char"
    chunks = [Chunk(id="pdf", text="x" * 2000)]
    out_chunks = technique.compress(chunks, {}, query=None)
    assert len(joined_text(out_chunks)) <= 1200
    assert technique.last_extras["family"] == "truncate"
    assert technique.last_extras["method_id"] == "truncate_chars"
    assert out_chunks[0].metadata[META_METHOD] == "truncate_chars"
