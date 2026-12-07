"""Ensayo de campo: 500 testers × 10 respuestas, métricas S5 e integridad del registro.

No pega a Claude ni a Groq. Simula el volumen real del lab para detectar
pérdida de filas, IDs colisionados, métricas mezcladas entre técnicas o fugas
entre participantes.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prototipo.data.s5_metrics import ALL_KEYS, processing_speed
from prototipo.http.app import app
from prototipo.lab.seed import CANONICAL_COMPARE, GOLD
from prototipo.lab.service import LabService, now_iso
from prototipo.lab.stats import method_stats, totals, valid_traces
from prototipo.lab.store import reset_store

N_USERS = 500
N_RESPONSES = 10
TECHNIQUES = list(CANONICAL_COMPARE)

# Firma fija por técnica: si el mapper/mezcla filas, estos asserts fallan.
SIGNATURES: dict[str, dict[str, float | int]] = {
    "identity": {
        "retrieve_ms": 11,
        "reduce_ms": 2,
        "llm_ms": 40,
        "tokens_received": 120,
        "tokens_reduced_to": 120,
        "tokens_cut": 0,
        "compression_ratio": 1.0,
        "cost_claude_usd": 0.002,
        "cost_groq_usd": 0.0004,
    },
    "truncate_chars": {
        "retrieve_ms": 11,
        "reduce_ms": 6,
        "llm_ms": 32,
        "tokens_received": 120,
        "tokens_reduced_to": 45,
        "tokens_cut": 75,
        "compression_ratio": 0.375,
        "cost_claude_usd": 0.0011,
        "cost_groq_usd": 0.0002,
    },
    "llmlingua2": {
        "retrieve_ms": 11,
        "reduce_ms": 22,
        "llm_ms": 30,
        "tokens_received": 120,
        "tokens_reduced_to": 55,
        "tokens_cut": 65,
        "compression_ratio": 0.4583,
        "cost_claude_usd": 0.0013,
        "cost_groq_usd": 0.00022,
    },
    "pruning": {
        "retrieve_ms": 11,
        "reduce_ms": 14,
        "llm_ms": 31,
        "tokens_received": 120,
        "tokens_reduced_to": 58,
        "tokens_cut": 62,
        "compression_ratio": 0.4833,
        "cost_claude_usd": 0.00135,
        "cost_groq_usd": 0.00023,
    },
    "rerank_then_llmlingua2": {
        "retrieve_ms": 11,
        "reduce_ms": 27,
        "llm_ms": 29,
        "tokens_received": 120,
        "tokens_reduced_to": 52,
        "tokens_cut": 68,
        "compression_ratio": 0.4333,
        "cost_claude_usd": 0.00125,
        "cost_groq_usd": 0.00021,
    },
    "rerank_then_summarization": {
        "retrieve_ms": 11,
        "reduce_ms": 24,
        "llm_ms": 33,
        "tokens_received": 120,
        "tokens_reduced_to": 48,
        "tokens_cut": 72,
        "compression_ratio": 0.4,
        "cost_claude_usd": 0.0012,
        "cost_groq_usd": 0.0002,
    },
}


def _pid(index: int) -> str:
    return f"P-{2000 + index}"


def _metrics(method_id: str, slot: int) -> dict:
    spec = dict(SIGNATURES[method_id])
    retrieve = int(spec["retrieve_ms"])
    reduce = int(spec["reduce_ms"])
    llm = int(spec["llm_ms"])
    received = int(spec["tokens_received"])
    reduced = int(spec["tokens_reduced_to"])
    spec["reduce_done_from_t0_ms"] = retrieve + reduce
    spec["llm_send_from_t0_ms"] = retrieve + reduce
    spec["answer_from_t0_ms"] = retrieve + reduce + llm
    spec["processing_speed_tok_s"] = processing_speed(received, reduce)
    spec["tokens_in"] = reduced
    spec["tokens_out"] = 15 + (slot % 9)
    spec["latency_ms"] = retrieve + reduce + llm + slot
    # Contrato ALL_KEYS (cupos / cache / fallback) — valores sintéticos estables.
    spec.setdefault("queue_wait_ms", slot % 5)
    spec.setdefault("heavy_wait_ms", 0 if "llmlingua" not in method_id else 3 + slot % 4)
    spec.setdefault("reduce_ms_orig", reduce)
    spec.setdefault("s4_from_cache", False)
    spec.setdefault("s5_from_cache", False)
    spec.setdefault("llm_fallback", False)
    return spec


def _gold(slot: int) -> dict:
    return GOLD[slot % len(GOLD)]


def _populate(state: dict, *, n_users: int = N_USERS, n_responses: int = N_RESPONSES) -> dict:
    stamp = now_iso()
    people = list(state.get("participants") or [])
    traces = list(state.get("traces") or [])
    for user_i in range(n_users):
        pid = _pid(user_i)
        people.append(
            {
                "id": pid,
                "code": f"T-{user_i:04X}",
                "status": "complete" if user_i % 17 else "in_progress",
                "exclude_reason": None,
                "consent_at": stamp,
                "protocol_version": "v1.3",
                "first_name": f"Tester{user_i}",
                "last_name": "Ola",
                "email": f"tester{user_i}@lab.tesis",
                "dni": f"{30000000 + user_i}",
                "profile": {
                    "age_range": "18-24",
                    "role": "Estudiante",
                    "scope": "UGD",
                    "study_link": "",
                    "tramite_experience": "Media",
                    "chatbot_experience": "Baja",
                    "device": "Notebook",
                },
                "assigned": {
                    "seed": f"wave-{user_i}",
                    "protocol": "compare",
                    "gold_query_ids": [item["id"] for item in GOLD[:10]],
                    "method_ids": list(TECHNIQUES),
                    "current_query_index": n_responses,
                },
                "created_at": stamp,
            }
        )
        for slot in range(n_responses):
            method_id = TECHNIQUES[slot % len(TECHNIQUES)]
            gold = _gold(slot)
            metrics = _metrics(method_id, slot)
            chosen = slot % 2 == 0
            traces.append(
                {
                    "id": f"TR-WAVE-{user_i}-{slot}",
                    "session_id": f"S-{pid}",
                    "participant_id": pid,
                    "query_id": gold["id"],
                    "query": gold["prompt"],
                    "answer": f"respuesta {pid} slot {slot} {method_id}",
                    "method_id": method_id,
                    "tokens_in": metrics["tokens_in"],
                    "tokens_out": metrics["tokens_out"],
                    "latency_ms": metrics["latency_ms"],
                    "retrieve_ms": metrics["retrieve_ms"],
                    "reduce_ms": metrics["reduce_ms"],
                    "reduce_done_from_t0_ms": metrics["reduce_done_from_t0_ms"],
                    "llm_send_from_t0_ms": metrics["llm_send_from_t0_ms"],
                    "llm_ms": metrics["llm_ms"],
                    "answer_from_t0_ms": metrics["answer_from_t0_ms"],
                    "tokens_received": metrics["tokens_received"],
                    "tokens_reduced_to": metrics["tokens_reduced_to"],
                    "tokens_cut": metrics["tokens_cut"],
                    "processing_speed_tok_s": metrics["processing_speed_tok_s"],
                    "cost_claude_usd": metrics["cost_claude_usd"],
                    "cost_groq_usd": metrics["cost_groq_usd"],
                    "compression_ratio": metrics["compression_ratio"],
                    "queue_wait_ms": metrics["queue_wait_ms"],
                    "heavy_wait_ms": metrics["heavy_wait_ms"],
                    "reduce_ms_orig": metrics["reduce_ms_orig"],
                    "s4_from_cache": metrics["s4_from_cache"],
                    "s5_from_cache": metrics["s5_from_cache"],
                    "llm_fallback": metrics["llm_fallback"],
                    "retrieved": 5,
                    "kb_fingerprint": "kb:elmisio:resumido:a3f2",
                    "api_version": "v1",
                    "eval_kind": "compare" if chosen else "likert",
                    "likert": None
                    if chosen
                    else {
                        "utilidad": 4,
                        "claridad": 4,
                        "completitud": 3,
                        "confianza": 4,
                        "overall": 4,
                    },
                    "compare_choice": "A" if chosen else None,
                    "compare_winner_id": method_id if chosen else None,
                    "justification": "",
                    "s4_fallback": False,
                    "at": stamp,
                }
            )
    state["participants"] = people
    state["traces"] = traces
    state["current_id"] = _pid(0)
    return state


def test_field_wave_500x10_metrics_integrity_http_and_exclude(tmp_path: Path):
    db_path = tmp_path / "campo-ola.sqlite"
    store = reset_store(db_path)
    store.mutate(_populate)
    expected = N_USERS * N_RESPONSES
    snap = store.snapshot()
    people = snap["participants"]
    traces = snap["traces"]
    assert len(people) == N_USERS
    assert len(traces) == expected
    assert len({p["id"] for p in people}) == N_USERS
    assert len({p["email"] for p in people}) == N_USERS
    assert len({p["dni"] for p in people}) == N_USERS
    assert len({row["id"] for row in traces}) == expected

    by_user = Counter(row["participant_id"] for row in traces)
    assert len(by_user) == N_USERS
    assert set(by_user.values()) == {N_RESPONSES}
    assert set(by_user) == {_pid(i) for i in range(N_USERS)}

    for row in traces:
        method_id = row["method_id"]
        spec = SIGNATURES[method_id]
        assert row["query"]
        assert row["answer"]
        assert row["participant_id"] in row["session_id"]
        assert row["tokens_cut"] == row["tokens_received"] - row["tokens_reduced_to"]
        for key in ALL_KEYS:
            assert key in row, f"{row['id']} perdió {key}"
            assert row[key] is not None, f"{row['id']} tiene {key}=None"
        for key, value in spec.items():
            got = row[key]
            if isinstance(value, float):
                assert got == pytest.approx(value), f"{row['id']} {key}={got} ≠ {value} ({method_id})"
            else:
                assert got == value, f"{row['id']} {key}={got} ≠ {value} ({method_id})"

    stats = method_stats(snap)
    by_method = {row["method_id"]: row for row in stats}
    counts = Counter(row["method_id"] for row in traces)
    for method_id, n in counts.items():
        assert by_method[method_id]["n_responses"] == n
        assert by_method[method_id]["tokens_cut_mean"] == pytest.approx(
            float(SIGNATURES[method_id]["tokens_cut"])
        )
        assert by_method[method_id]["reduce_ms_mean"] == pytest.approx(
            float(SIGNATURES[method_id]["reduce_ms"])
        )
        assert by_method[method_id]["tokens_received_mean"] == pytest.approx(120)

    t = totals(snap)
    assert t["n_users"] == N_USERS
    assert t["n_responses"] == expected
    assert t["n_registered"] == N_USERS

    lab = LabService(store)
    overview = lab.metrics_overview()
    assert overview["totals"]["n_responses"] == expected
    assert len(overview["participants"]) == N_USERS

    for pid in (_pid(0), _pid(N_USERS // 2), _pid(N_USERS - 1)):
        particular = lab.metrics_for_participant(pid)
        own = particular["traces"]
        assert len(own) == N_RESPONSES
        assert {row["participant_id"] for row in own} == {pid}
        session = lab.session_metrics(pid)
        assert len(session["particular"]["traces"]) == N_RESPONSES
        assert all(row["participant_id"] == pid for row in session["particular"]["traces"])
        assert session["general"]["totals"]["n_responses"] == expected

    listed = lab.traces_query(method_id="identity", limit=50)
    assert listed["n"] == counts["identity"]
    assert all(row["method_id"] == "identity" for row in listed["traces"])

    reopened = reset_store(db_path)
    again = reopened.snapshot()
    assert len(again["participants"]) == N_USERS
    assert len(again["traces"]) == expected
    sample = next(row for row in again["traces"] if row["method_id"] == "truncate_chars")
    assert sample["tokens_cut"] == 75
    assert sample["reduce_ms"] == 6
    table_counts = reopened.counts()
    assert table_counts["lab_traces"] == expected
    assert table_counts["lab_participants"] == N_USERS
    assert table_counts["lab_audit_log"] >= 1

    from prototipo.lab.auth import login, reset_auth_state

    reset_auth_state()
    tokens = login("admin", "test-admin-pass")
    api = TestClient(app)
    api.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    metrics = api.get("/v1/lab/metrics").json()
    assert metrics["totals"]["n_responses"] == expected
    assert {row["method_id"] for row in metrics["techniques"]} == set(TECHNIQUES)
    pid = _pid(12)
    particular = api.get(f"/v1/lab/metrics/participants/{pid}").json()
    assert len(particular["traces"]) == N_RESPONSES
    assert all(row["participant_id"] == pid for row in particular["traces"])
    public = TestClient(app)
    session = public.get("/v1/lab/session/metrics", params={"participant_id": pid}).json()
    assert len(session["particular"]["traces"]) == N_RESPONSES
    csv_body = api.get("/v1/lab/export/trazas.csv")
    assert csv_body.status_code == 200
    lines = [line for line in csv_body.text.splitlines() if line.strip()]
    assert len(lines) == expected + 1
    assert "reduce_ms" in lines[0] and "tokens_cut" in lines[0]

    lab = LabService(reopened)
    victim = _pid(7)
    lab.exclude(victim, "ensayo de integridad")
    valid = valid_traces(reopened.snapshot())
    assert len(valid) == (N_USERS - 1) * N_RESPONSES
    assert all(row["participant_id"] != victim for row in valid)
    assert lab.metrics_overview()["totals"]["n_responses"] == (N_USERS - 1) * N_RESPONSES
    assert len(lab.metrics_for_participant(victim)["traces"]) == N_RESPONSES
    neighbor = lab.metrics_for_participant(_pid(8))
    assert {row["participant_id"] for row in neighbor["traces"]} == {_pid(8)}


def test_rapid_records_do_not_collide_or_drop_metrics(tmp_path: Path):
    store = reset_store(tmp_path / "rapido.sqlite")
    lab = LabService(store)

    def seed(state):
        state["participants"].append(
            {
                "id": "P-9001",
                "code": "T-FAST",
                "status": "in_progress",
                "exclude_reason": None,
                "consent_at": now_iso(),
                "protocol_version": "v1.3",
                "first_name": "Rápido",
                "last_name": "Burst",
                "email": "rapido@lab.tesis",
                "dni": "39999001",
                "profile": {"role": "Estudiante", "age_range": "18-24"},
                "assigned": None,
                "created_at": now_iso(),
            }
        )
        return state

    store.mutate(seed)
    n_burst = 30
    for i in range(n_burst):
        method_id = TECHNIQUES[i % len(TECHNIQUES)]
        metrics = _metrics(method_id, i % N_RESPONSES)
        lab.record_from_chat(
            participant_id="P-9001",
            question=f"consulta burst {i}",
            answer=f"respuesta burst {i}",
            method_id=method_id,
            conversation_id=9000 + i,
            retrieved=4,
            tokens_in=int(metrics["tokens_in"]),
            tokens_out=int(metrics["tokens_out"]),
            latency_ms=int(metrics["latency_ms"]),
            metrics=metrics,
        )
    rows = [row for row in store.snapshot()["traces"] if row["participant_id"] == "P-9001"]
    assert len(rows) == n_burst
    assert len({row["id"] for row in rows}) == n_burst
    assert all(row["reduce_ms"] == SIGNATURES[row["method_id"]]["reduce_ms"] for row in rows)
    assert all(row["tokens_cut"] == SIGNATURES[row["method_id"]]["tokens_cut"] for row in rows)

    lab.record_compare_runs(
        participant_id="P-9001",
        question="¿compare burst?",
        conversation_id=9999,
        retrieved=5,
        runs=[
            {
                "technique_id": method_id,
                "answer": f"brazo {method_id}",
                "tokens_in": SIGNATURES[method_id]["tokens_reduced_to"],
                "tokens_out": 8,
                "latency_ms": 50,
                **{k: SIGNATURES[method_id][k] for k in SIGNATURES[method_id]},
                "reduce_done_from_t0_ms": 11 + int(SIGNATURES[method_id]["reduce_ms"]),
                "llm_send_from_t0_ms": 11 + int(SIGNATURES[method_id]["reduce_ms"]),
                "answer_from_t0_ms": 50,
                "processing_speed_tok_s": processing_speed(
                    int(SIGNATURES[method_id]["tokens_received"]),
                    int(SIGNATURES[method_id]["reduce_ms"]),
                ),
            }
            for method_id in TECHNIQUES
        ],
    )
    after = store.snapshot()["traces"]
    extra = [row for row in after if row["query"] == "¿compare burst?"]
    assert len(extra) == len(TECHNIQUES)
    assert {row["method_id"] for row in extra} == set(TECHNIQUES)
    for row in extra:
        assert row["tokens_cut"] == SIGNATURES[row["method_id"]]["tokens_cut"]
        assert row["reduce_ms"] == SIGNATURES[row["method_id"]]["reduce_ms"]
    runs = (store.snapshot().get("data_ledger") or {}).get("compare_runs") or []
    assert runs
    arms = runs[-1]["arms"]
    assert len(arms) == len(TECHNIQUES)
    assert {arm["technique_id"] for arm in arms} == set(TECHNIQUES)
    assert all(arm.get("reduce_ms") == SIGNATURES[arm["technique_id"]]["reduce_ms"] for arm in arms)
    labels = [row.get("compare_label") for row in extra]
    assert set(labels) == {chr(65 + i) for i in range(len(extra))}
    assert all(row.get("compare_label") for row in extra)
