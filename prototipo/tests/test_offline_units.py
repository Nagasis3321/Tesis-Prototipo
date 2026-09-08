"""Unidad de oración: split, presupuesto keep_ratio y rebuild extractivo."""

from prototipo.compression.offline.text import overlap_score
from prototipo.compression.offline.units import (
    keep_sentences_by_ratio,
    rebuild_chunks,
    sentences_from_chunks,
)
from prototipo.core.context import Chunk


def _chunks() -> list[Chunk]:
    return [
        Chunk(
            id="tax",
            text="El impuesto municipal vence el día 10. Pago en rentas.",
            metadata={"src": "rentas"},
        ),
        Chunk(
            id="dni",
            text="Horario de DNI en RENAPER de 8 a 14. Sede Posadas en Sarmiento.",
            metadata={"src": "renaper"},
        ),
    ]


def test_sentences_from_chunks_scores_and_keeps_global_order():
    items = sentences_from_chunks(_chunks(), "¿horario de DNI en RENAPER?", overlap_score)
    assert [item.order for item in items] == list(range(len(items)))
    assert len(items) == 4
    dni_items = [item for item in items if item.chunk_id == "dni"]
    tax_items = [item for item in items if item.chunk_id == "tax"]
    assert max(item.score for item in dni_items) > max(item.score for item in tax_items)


def test_rebuild_chunks_restores_original_order_not_score_order():
    items = sentences_from_chunks(
        _chunks(),
        "RENAPER Posadas impuesto",
        overlap_score,
    )
    ranked = sorted(items, key=lambda item: -item.score)
    rebuilt = rebuild_chunks(ranked, _chunks())
    assert [chunk.id for chunk in rebuilt] == ["tax", "dni"]
    assert rebuilt[0].text.startswith("El impuesto")
    assert "Horario de DNI" in rebuilt[1].text
    assert rebuilt[0].metadata["src"] == "rentas"


def test_rebuild_drops_chunks_without_kept_sentences():
    items = sentences_from_chunks(_chunks(), "¿horario RENAPER DNI?", overlap_score)
    dni_only = [item for item in items if item.chunk_id == "dni"]
    rebuilt = rebuild_chunks(dni_only, _chunks())
    assert [chunk.id for chunk in rebuilt] == ["dni"]


def test_keep_ratio_one_returns_every_sentence():
    items = sentences_from_chunks(_chunks(), "DNI", overlap_score)
    kept = keep_sentences_by_ratio(items, 1.0)
    assert len(kept) == len(items)
    assert {item.order for item in kept} == {item.order for item in items}


def test_keep_ratio_zero_keeps_the_best_sentence():
    items = sentences_from_chunks(_chunks(), "¿horario de DNI en RENAPER?", overlap_score)
    kept = keep_sentences_by_ratio(items, 0.0)
    assert len(kept) == 1
    assert "DNI" in kept[0].text or "RENAPER" in kept[0].text or "horario" in kept[0].text.lower()


def test_keep_ratio_above_one_is_clamped():
    items = sentences_from_chunks(_chunks(), "DNI", overlap_score)
    assert len(keep_sentences_by_ratio(items, 2.5)) == len(items)


def test_empty_items_stay_empty():
    assert sentences_from_chunks([], "¿horario?", overlap_score) == []
    assert keep_sentences_by_ratio([], 0.5) == []
    assert rebuild_chunks([], _chunks()) == []
