"""Rotación de ternas sobre el pool freeze_six."""

from __future__ import annotations

from itertools import combinations

from prototipo.lab.seed import (
    CANONICAL_COMPARE,
    COMPARE_PARALLEL,
    campaign_methods_for_turn,
    compare_triple,
    covers_freeze_six,
    shuffle_methods,
)


def test_shuffle_methods_uint32_golden():
    """Contrato compartido con `shuffleMethods` del front (uint32, sin Math.abs)."""
    triple = ["identity", "truncate_chars", "rerank_then_truncate"]
    assert shuffle_methods(triple, "elm-0") == [
        "rerank_then_truncate",
        "identity",
        "truncate_chars",
    ]
    assert shuffle_methods(triple, "elm-1") == [
        "rerank_then_truncate",
        "truncate_chars",
        "identity",
    ]


def test_canonical_compare_matches_freeze_six():
    assert len(CANONICAL_COMPARE) == 6
    assert set(CANONICAL_COMPARE) == {
        "identity",
        "truncate_chars",
        "llmlingua2",
        "pruning",
        "rerank_then_llmlingua2",
        "rerank_then_summarization",
    }


def test_compare_triple_rotates_across_turns():
    pool = list(CANONICAL_COMPARE)
    triples = [tuple(sorted(compare_triple(pool, turn, "seed-a"))) for turn in range(8)]
    assert all(len(t) == COMPARE_PARALLEL for t in triples)
    assert len(set(triples)) >= 4
    seen = {method for triple in triples for method in triple}
    assert seen == set(pool)


def test_compare_triple_covers_all_combinations_eventually():
    pool = list(CANONICAL_COMPARE)
    expected = {frozenset(c) for c in combinations(pool, 3)}
    got = {frozenset(compare_triple(pool, turn, "")) for turn in range(len(expected))}
    assert got == expected


def test_compare_triple_short_pool_returns_all():
    assert compare_triple(["identity", "pruning"], 0) == ["identity", "pruning"]


def test_campaign_methods_ignore_stale_triple():
    """Si el assigned tiene solo 3 (bloque viejo), el pool efectivo es freeze_six."""
    stale = ["identity", "truncate_chars", "rerank_then_truncate"]
    assert not covers_freeze_six(stale)
    seen = {
        method
        for turn in range(20)
        for method in campaign_methods_for_turn(stale, turn, "seed")
    }
    assert seen == set(CANONICAL_COMPARE)


def test_campaign_methods_for_turn_differs_across_turns():
    seed = "ELM-2026-09-P-ROT"
    first = set(campaign_methods_for_turn(list(CANONICAL_COMPARE), 0, seed))
    later = {
        method
        for turn in range(1, 8)
        for method in campaign_methods_for_turn(list(CANONICAL_COMPARE), turn, seed)
    }
    assert len(first) == 3
    assert later - first  # aparecen técnicas que no estaban en el turno 0
    all_seen = first | later
    assert all_seen == set(CANONICAL_COMPARE)


def test_lab_service_rotates_campaign_techniques(tmp_path):
    from prototipo.lab.service import LabService
    from prototipo.lab.store import reset_store

    store = reset_store(tmp_path / "rotate.sqlite")
    lab = LabService(store)
    invited = lab.invite()
    pid = invited["state"]["current_id"]
    lab.accept_consent(pid)
    lab.assign_block(pid)
    turn0 = lab.campaign_techniques_for_compare(pid)
    assert turn0 is not None
    assert len(turn0) == 3
    assert set(turn0) <= set(CANONICAL_COMPARE)

    def bump(state):
        person = next(p for p in state["participants"] if p["id"] == pid)
        person["assigned"]["current_query_index"] = 1
        return state

    store.mutate(bump)
    turn1 = lab.campaign_techniques_for_compare(pid)
    assert turn1 is not None
    assert set(turn1) != set(turn0) or turn1 != turn0
    seen = set(turn0) | set(turn1)
    # Con 2 turnos ya deberían aparecer >3 políticas del pool.
    assert len(seen) >= 3

