"""Plan BIBD + rotación de ternas sobre el pool freeze_six."""

from __future__ import annotations

from itertools import combinations

from prototipo.lab.seed import (
    CANONICAL_COMPARE,
    COMPARE_PARALLEL,
    GLOBAL_EXPOSURE_MAX_SPREAD,
    USER_EXPOSURE_MAX_SPREAD,
    campaign_methods_for_turn,
    compare_triple,
    compare_triple_balanced,
    covers_freeze_six,
    freeze_six_compare_plan,
    method_exposure_counts,
    pair_exposure_counts,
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
    assert len(seen) >= 3


def test_bibd_plan_is_total_comparison():
    """10 ternas: cada técnica 5 veces; cada par exactamente 2; 10 ternas distintas."""
    plan = freeze_six_compare_plan("bibd-check")
    assert len(plan) == 10
    frozen = [frozenset(t) for t in plan]
    assert len(set(frozen)) == 10

    exposure = {m: 0 for m in CANONICAL_COMPARE}
    for triple in plan:
        assert len(triple) == 3
        for mid in triple:
            exposure[mid] += 1
    assert set(exposure.values()) == {5}
    assert max(exposure.values()) - min(exposure.values()) <= USER_EXPOSURE_MAX_SPREAD

    pairs = pair_exposure_counts(frozen)
    assert len(pairs) == 15  # C(6,2)
    assert set(pairs.values()) == {2}


def test_bibd_session_via_campaign_methods():
    seed = "balance-user-BIBD"
    counts = {m: 0 for m in CANONICAL_COMPARE}
    triples: list[frozenset[str]] = []
    for turn in range(10):
        triple = campaign_methods_for_turn(list(CANONICAL_COMPARE), turn, seed)
        assert len(triple) == COMPARE_PARALLEL
        triples.append(frozenset(triple))
        for mid in triple:
            counts[mid] += 1
    assert sum(counts.values()) == 30
    assert set(counts.values()) == {5}
    assert len(set(triples)) == 10
    assert set(pair_exposure_counts(triples).values()) == {2}


def test_bibd_not_two_fixed_factions():
    """Ningún trío se repite; ninguna técnica pelea solo contra el mismo dúo."""
    plan = freeze_six_compare_plan("no-factions")
    partners: dict[str, set[frozenset[str]]] = {m: set() for m in CANONICAL_COMPARE}
    for triple in plan:
        frozen = frozenset(triple)
        for mid in triple:
            partners[mid].add(frozen - {mid})
    for mid, rival_sets in partners.items():
        # Con λ=2 y r=5, cada técnica ve 5 dúos distintos (uno por bloque).
        assert len(rival_sets) == 5, mid


def test_balanced_prefers_new_pairs_after_bibd():
    """Tras el BIBD: greedy evita reusar las 10 ternas del plan."""
    seed = "extra-turn"
    plan = freeze_six_compare_plan(seed)
    used = [frozenset(t) for t in plan]
    counts = {m: 5 for m in CANONICAL_COMPARE}
    extra = compare_triple_balanced(
        list(CANONICAL_COMPARE),
        10,
        seed,
        user_counts=counts,
        used_triples=used,
    )
    assert frozenset(extra) not in set(used)


def test_continuous_phase_keeps_balance_and_rotation():
    """Después de 10 gold, 20 compares más: spread ≤7 y más ternas distintas."""
    seed = "continuous-phase"
    plan = freeze_six_compare_plan(seed)
    used = [frozenset(t) for t in plan]
    counts = {m: 5 for m in CANONICAL_COMPARE}
    for step in range(20):
        triple = compare_triple_balanced(
            list(CANONICAL_COMPARE),
            10 + step,
            seed,
            user_counts=counts,
            used_triples=used,
        )
        frozen = frozenset(triple)
        used.append(frozen)
        for mid in triple:
            counts[mid] += 1
    vals = list(counts.values())
    assert max(vals) - min(vals) <= USER_EXPOSURE_MAX_SPREAD
    # Con 30 compares hay 20 ternas posibles: deben aparecer las 20.
    assert len(set(used)) == 20
    pair_vals = list(pair_exposure_counts(used).values())
    assert max(pair_vals) - min(pair_vals) <= 2


def test_bibd_indexed_by_used_triples_not_only_turn():
    """Si ya hay 10 ternas en historial, turn=0 no vuelve al BIBD[0]."""
    seed = "idx-by-history"
    plan = freeze_six_compare_plan(seed)
    used = [frozenset(t) for t in plan]
    nxt = compare_triple_balanced(
        list(CANONICAL_COMPARE),
        0,
        seed,
        user_counts={m: 5 for m in CANONICAL_COMPARE},
        used_triples=used,
    )
    assert frozenset(nxt) not in set(used)


def test_method_exposure_counts_filters_participant():
    traces = [
        {"participant_id": "P1", "method_id": "identity"},
        {"participant_id": "P1", "method_id": "pruning"},
        {"participant_id": "P2", "method_id": "identity"},
    ]
    assert method_exposure_counts(traces, participant_id="P1")["identity"] == 1
    assert method_exposure_counts(traces, participant_id="P1")["pruning"] == 1
    assert method_exposure_counts(traces)["identity"] == 2


def test_global_spread_constant_still_defined():
    assert GLOBAL_EXPOSURE_MAX_SPREAD == 20
