"""Share de rerank por terna + guard de resumen degenerado."""

from __future__ import annotations

import threading

from prototipo.compression.modules.summarization.engine import _is_degenerate_summary
from prototipo.compression.s5_share import clear_share, get_or_compute_shared, new_share_id


def test_degenerate_question_echo():
    assert _is_degenerate_summary("Question: ¿horario EMSA?", "¿horario EMSA?")
    assert _is_degenerate_summary("", "hola")
    assert not _is_degenerate_summary(
        "La oficina comercial atiende de 07:00 a 13:45 hs.",
        "¿Cuál es el horario de EMSA?",
    )


def test_early_garbage_prefix_does_not_kill_short_good_spanish():
    from prototipo.compression.modules.summarization.engine import (
        _is_early_garbage_prefix,
    )

    q = "¿Cuánto cuesta renovar la licencia de conducir?"
    assert _is_early_garbage_prefix("Question: ¿Cuánto cuesta renovar la licencia de conducir?", q)
    assert _is_early_garbage_prefix(
        "Question: ¿Cuánto cuesta renovar la licencia de conducir? The question is:",
        q,
    )
    assert _is_early_garbage_prefix("Costos ¼century ¾century para renovar", q)
    # Prefijo corto en español útil: todavía no es basura (no cortar generación buena).
    assert not _is_early_garbage_prefix("La renovación cuesta", q)
    assert not _is_early_garbage_prefix(
        "La licencia cuesta $20,460 por un año y $68,860 por cinco años en Posadas.",
        q,
    )


def test_pack_useful_prefers_money_for_cost_query():
    from prototipo.compression.modules.summarization.engine import _pack_useful
    from prototipo.compression.offline.units import SentenceUnit

    q = "¿Cuánto cuesta renovar la licencia de conducir?"
    items = [
        SentenceUnit(
            chunk_index=0,
            chunk_id="a",
            text="Renovación: DNI con domicilio en Posadas y licencia anterior.",
            score=0.55,
            order=0,
        ),
        SentenceUnit(
            chunk_index=0,
            chunk_id="a",
            text="Costos (2025): 1 año $20,460 / 5 años $68,860.",
            score=0.15,
            order=1,
        ),
        SentenceUnit(
            chunk_index=0,
            chunk_id="a",
            text="CAV Las Heras: Av. Las Heras 3911.",
            score=0.05,
            order=2,
        ),
    ]
    kept = _pack_useful(items, max_tokens=40, query=q, prefer_facts=True)
    joined = " ".join(s.text for s in kept)
    assert "20,460" in joined or "20460" in joined.replace(",", "")
    assert "68,860" in joined or "68860" in joined.replace(",", "")


def test_degenerate_fuzzy_echo_english_and_offsource():
    q = "¿Cuánto cuesta renovar la licencia de conducir?"
    origin = "Licencia de conducir. Costos 2025: 1 año $20,460. 5 años $68,860. Renovación con DNI."
    # eco aproximado de la pregunta
    assert _is_degenerate_summary("Cuanto cuesta renovar la licencia de conducir", q, origin)
    # texto en inglés (DistilBART alucinando)
    assert _is_degenerate_summary(
        "The driver is not sure what he is doing and that is the answer for you", q, origin
    )
    # español pero sin relación con la fuente
    assert _is_degenerate_summary(
        "El gobierno provincial anunció nuevas inversiones en rutas turísticas del norte",
        q,
        origin,
    )
    # buen resumen: pasa (cifras con otro formato de miles)
    assert not _is_degenerate_summary(
        "La licencia cuesta $20460 por 1 año y $68860 por 5 años; renovación con DNI.",
        q,
        origin,
    )


def test_share_computes_once_under_parallel():
    share_id = new_share_id("t")
    calls = {"n": 0}
    barrier = threading.Barrier(3)
    results: list[tuple[int, bool]] = []

    def worker():
        barrier.wait()
        value, shared = get_or_compute_shared(
            share_id,
            "k1",
            lambda: (calls.__setitem__("n", calls["n"] + 1) or 42),
        )
        results.append((value, shared))

    threads = [threading.Thread(target=worker) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)
    clear_share(share_id)
    assert calls["n"] == 1
    assert all(v == 42 for v, _ in results)
    assert sum(1 for _, shared in results if shared) == 2
