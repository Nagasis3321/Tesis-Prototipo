"""Banco gold: 15 ítems, 10 sorteadas por tester, consultas libres Lxx."""

from prototipo.lab.seed import (
    GOLD,
    GOLD_PER_SESSION,
    apply_canonical_campaign,
    empty_state,
    next_gold_id,
)
from prototipo.lab.service import LabService, _pick_gold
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


def test_assign_gives_each_tester_ten_distinct_draws(tmp_path):
    store = reset_store(tmp_path / "gold.sqlite")
    lab = LabService(store)
    draws: list[list[str]] = []
    for _ in range(3):
        invited = lab.invite()
        pid = invited["state"]["current_id"]
        lab.accept_consent(pid)
        assigned = lab.assign_block(pid)
        person = next(p for p in assigned["state"]["participants"] if p["id"] == pid)
        ids = person["assigned"]["gold_query_ids"]
        assert len(ids) == 10
        draws.append(ids)
    assert len({tuple(row) for row in draws}) >= 2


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
