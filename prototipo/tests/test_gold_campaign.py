"""Banco gold: 15 ítems, 10 sorteadas por tester, consultas libres Lxx."""

from prototipo.lab.seed import (
    GOLD,
    GOLD_PER_SESSION,
    apply_canonical_campaign,
    empty_state,
    next_gold_id,
)
from collections import Counter

from prototipo.lab.service import LabService, _gold_exposure_counts, _pick_gold
from prototipo.lab.store import reset_store


def test_gold_pool_is_larger_than_session_quota():
    ids = [item["id"] for item in GOLD]
    assert len(ids) == 15
    assert len(set(ids)) == 15
    assert GOLD_PER_SESSION == 10
    assert len(GOLD) > GOLD_PER_SESSION


def test_pick_gold_varies_by_seed_and_always_returns_ten():
    a = _pick_gold(GOLD, GOLD_PER_SESSION, "ELM-2026-09-P-1001")
    b = _pick_gold(GOLD, GOLD_PER_SESSION, "ELM-2026-09-P-1002")
    assert len(a) == 10
    assert len(b) == 10
    assert len(set(a)) == 10
    assert set(a).issubset({item["id"] for item in GOLD})
    assert a != b


def test_pick_gold_with_exposure_covers_underused_first():
    pool_ids = {item["id"] for item in GOLD}
    first = _pick_gold(GOLD, GOLD_PER_SESSION, "rot-a", exposure={})
    assert len(first) == 10
    exposure = {gid: 0 for gid in pool_ids}
    for gid in first:
        exposure[gid] += 1
    second = _pick_gold(GOLD, GOLD_PER_SESSION, "rot-b", exposure=exposure)
    missed = pool_ids - set(first)
    assert missed
    assert missed.issubset(set(second))
    assert first != second


def test_assign_rotates_gold_blocks_across_testers(tmp_path):
    store = reset_store(tmp_path / "gold.sqlite")
    lab = LabService(store)
    draws: list[list[str]] = []
    for _ in range(6):
        invited = lab.invite()
        pid = invited["state"]["current_id"]
        lab.accept_consent(pid)
        assigned = lab.assign_block(pid)
        person = next(p for p in assigned["state"]["participants"] if p["id"] == pid)
        ids = person["assigned"]["gold_query_ids"]
        assert len(ids) == 10
        assert len(set(ids)) == 10
        draws.append(ids)
    assert len({tuple(row) for row in draws}) >= 2
    counts = Counter(gid for row in draws for gid in row)
    assert set(counts) == {item["id"] for item in GOLD}
    assert max(counts.values()) - min(counts.values()) <= 1
    snap_counts = _gold_exposure_counts(store.snapshot())
    assert snap_counts == dict(counts)


def test_add_gold_continues_from_g16(tmp_path):
    store = reset_store(tmp_path / "gold-add.sqlite")
    lab = LabService(store)
    snap = store.snapshot()
    assert next_gold_id(snap["gold"]) == "G16"
    out = lab.add_gold({"prompt": "¿Cómo pago la factura de EMSA?", "category": "Energía"})
    ids = [item["id"] for item in out["state"]["gold"]]
    assert "G16" in ids


def test_bootstrap_upgrades_old_three_question_protocol(tmp_path):
    path = tmp_path / "upgrade.sqlite"
    store = reset_store(path)

    def shrink(state):
        state["gold"] = [dict(item) for item in GOLD[:6]]
        state["protocol"]["gold_per_session"] = 3
        state["protocol"]["version"] = "v1.3"
        return state

    store.mutate(shrink)
    again = reset_store(path)
    snap = again.snapshot()
    assert len(snap["gold"]) >= 15
    assert snap["protocol"]["gold_per_session"] == 10
    assert snap["protocol"]["version"] == "v1.4"


def test_bootstrap_upgrades_stale_compare_triple_to_freeze_six(tmp_path):
    path = tmp_path / "upgrade-methods.sqlite"
    store = reset_store(path)

    def stale(state):
        state["participants"] = [
            {
                "id": "P-STALE",
                "code": "T-STALE",
                "status": "in_progress",
                "exclude_reason": None,
                "first_name": "",
                "last_name": "",
                "email": "",
                "dni": "",
                "consent_at": "2026-09-13T12:00:00.000Z",
                "protocol_version": "v1.4",
                "profile": None,
                "assigned": {
                    "seed": "ELM-2026-09-P-STALE",
                    "protocol": "compare",
                    "gold_query_ids": ["G01", "G02", "G03"],
                    "method_ids": ["identity", "truncate_chars", "rerank_then_truncate"],
                    "current_query_index": 0,
                },
                "created_at": "2026-09-13T12:00:00.000Z",
            }
        ]
        return state

    store.mutate(stale)
    again = reset_store(path)
    person = next(p for p in again.snapshot()["participants"] if p["id"] == "P-STALE")
    methods = person["assigned"]["method_ids"]
    assert len(methods) == 6
    assert set(methods) == {
        "identity",
        "truncate_chars",
        "llmlingua2",
        "pruning",
        "rerank_then_llmlingua2",
        "rerank_then_summarization",
    }
    assert "rerank_then_truncate" not in methods


def test_catalog_pick_keeps_gold_id_during_assigned_block(tmp_path):
    store = reset_store(tmp_path / "catalog-pick.sqlite")
    lab = LabService(store)
    invited = lab.invite()
    pid = invited["state"]["current_id"]
    lab.accept_consent(pid)
    lab.assign_block(pid)
    person = next(p for p in store.snapshot()["participants"] if p["id"] == pid)
    assigned = set(person["assigned"]["gold_query_ids"])
    other = next(item for item in GOLD if item["id"] not in assigned)
    lab.record_from_chat(
        participant_id=pid,
        question=other["prompt"],
        answer="Respuesta de un modelo elegido en el catálogo.",
        method_id="identity",
        conversation_id=1,
        retrieved=2,
        tokens_in=10,
        tokens_out=8,
        latency_ms=12,
    )
    traces = [row for row in store.snapshot()["traces"] if row["participant_id"] == pid]
    assert traces
    assert traces[-1]["query_id"] == other["id"]
    assert traces[-1]["query"] == other["prompt"]


def test_libre_query_id_after_gold_block(tmp_path):
    store = reset_store(tmp_path / "libre.sqlite")
    lab = LabService(store)
    invited = lab.invite()
    pid = invited["state"]["current_id"]
    lab.accept_consent(pid)
    lab.assign_block(pid)

    def finish_gold(state):
        person = next(p for p in state["participants"] if p["id"] == pid)
        person["assigned"]["current_query_index"] = len(person["assigned"]["gold_query_ids"])
        return state

    store.mutate(finish_gold)
    lab.record_from_chat(
        participant_id=pid,
        question="¿Dónde denuncio un pozo en mi calle de Posadas?",
        answer="Eso se gestiona en el municipio, no está en el bloque gold.",
        method_id="identity",
        conversation_id=1,
        retrieved=2,
        tokens_in=10,
        tokens_out=8,
        latency_ms=12,
    )
    traces = [row for row in store.snapshot()["traces"] if row["participant_id"] == pid]
    assert traces
    assert traces[-1]["query_id"] == "L01"


def test_apply_canonical_keeps_custom_g16():
    state = empty_state()
    state["gold"].append(
        {
            "id": "G16",
            "category": "General",
            "difficulty": "media",
            "prompt": "Consulta extra del tesista",
            "expected_hint": "",
            "gold_answer": "",
        }
    )
    out, changed = apply_canonical_campaign(state)
    ids = [item["id"] for item in out["gold"]]
    assert changed is True or "G16" in ids
    assert "G01" in ids and "G15" in ids and "G16" in ids


def test_pick_gold_skips_duplicate_prompts():
    cloned = dict(GOLD[0], id="G99")
    picked = _pick_gold([*GOLD, cloned], 15, "dup-seed")
    assert "G99" not in picked
    assert len(picked) == 15
    assert len(set(picked)) == 15


def test_assign_block_does_not_reset_in_progress_index(tmp_path):
    store = reset_store(tmp_path / "idempotent.sqlite")
    lab = LabService(store)
    invited = lab.invite()
    pid = invited["state"]["current_id"]
    lab.accept_consent(pid)
    first = lab.assign_block(pid)
    person = next(p for p in first["state"]["participants"] if p["id"] == pid)
    original = list(person["assigned"]["gold_query_ids"])

    def bump(state):
        row = next(p for p in state["participants"] if p["id"] == pid)
        row["assigned"]["current_query_index"] = 2
        return state

    store.mutate(bump)
    again = lab.assign_block(pid)
    person = next(p for p in again["state"]["participants"] if p["id"] == pid)
    assert person["assigned"]["gold_query_ids"] == original
    assert person["assigned"]["current_query_index"] == 2


def test_identify_assigns_ten_distinct_gold(tmp_path):
    store = reset_store(tmp_path / "identify-gold.sqlite")
    lab = LabService(store)
    out = lab.identify(
        email="nuevo@ugd.edu.ar",
        dni="30111222",
        first_name="Ana",
        last_name="Pérez",
        create=True,
    )
    person = out["state"]["participants"][0]
    ids = person["assigned"]["gold_query_ids"]
    assert len(ids) == 10
    assert len(set(ids)) == 10


def test_repeated_gold_question_does_not_skip_the_next_slot(tmp_path):
    store = reset_store(tmp_path / "repeat-g01.sqlite")
    lab = LabService(store)
    invited = lab.invite()
    pid = invited["state"]["current_id"]
    lab.accept_consent(pid)
    lab.assign_block(pid)

    def force_order(state):
        person = next(p for p in state["participants"] if p["id"] == pid)
        rest = [gid for gid in person["assigned"]["gold_query_ids"] if gid != "G01"]
        person["assigned"]["gold_query_ids"] = ["G01", *rest]
        person["assigned"]["current_query_index"] = 0
        return state

    store.mutate(force_order)
    g01 = next(item for item in GOLD if item["id"] == "G01")
    lab.record_from_chat(
        participant_id=pid,
        question=g01["prompt"],
        answer="primera",
        method_id="identity",
        conversation_id=1,
        retrieved=2,
        tokens_in=10,
        tokens_out=8,
        latency_ms=12,
    )
    lab.save_likert({"utilidad": 4, "completitud": 4}, pid)
    after_first = next(p for p in store.snapshot()["participants"] if p["id"] == pid)
    assert after_first["assigned"]["current_query_index"] == 1

    lab.record_from_chat(
        participant_id=pid,
        question=g01["prompt"],
        answer="segunda, la misma",
        method_id="identity",
        conversation_id=2,
        retrieved=2,
        tokens_in=10,
        tokens_out=8,
        latency_ms=12,
    )
    lab.save_likert({"utilidad": 3, "completitud": 3}, pid)
    after_repeat = next(p for p in store.snapshot()["participants"] if p["id"] == pid)
    assert after_repeat["assigned"]["current_query_index"] == 1
    traces = [row for row in store.snapshot()["traces"] if row["participant_id"] == pid]
    assert all(row["query_id"] == "G01" or row["query"] == g01["prompt"] for row in traces if row["query"] == g01["prompt"])


def test_unmatched_question_during_gold_block_is_libre(tmp_path):
    store = reset_store(tmp_path / "libre-mid.sqlite")
    lab = LabService(store)
    invited = lab.invite()
    pid = invited["state"]["current_id"]
    lab.accept_consent(pid)
    lab.assign_block(pid)
    lab.record_from_chat(
        participant_id=pid,
        question="informacion sobre dni",
        answer="no era la consulta gold",
        method_id="identity",
        conversation_id=1,
        retrieved=1,
        tokens_in=8,
        tokens_out=6,
        latency_ms=9,
    )
    traces = [row for row in store.snapshot()["traces"] if row["participant_id"] == pid]
    assert traces[-1]["query_id"] == "L01"
    person = next(p for p in store.snapshot()["participants"] if p["id"] == pid)
    assert person["assigned"]["current_query_index"] == 0

