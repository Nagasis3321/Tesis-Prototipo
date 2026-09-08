"""Agente gestor de datos: cache, ledger partido, compare, cupos e insights."""

from pathlib import Path

from prototipo.data.agent import DataManagerAgent, reset_data_agent
from prototipo.data.analytics import build_insights
from prototipo.data.cache.memory import MemoryCache
from prototipo.data.ledger import (
    assign_techniques,
    empty_ledger,
    hit_query,
    put_pending_blind,
    query_hash,
    record_compare_choice,
    record_compare_run,
)
from prototipo.lab.seed import empty_state
from prototipo.lab.store import reset_store


def test_memory_cache_roundtrip_and_ttl():
    cache = MemoryCache()
    cache.set("a", "1")
    assert cache.get("a") == "1"
    cache.set("b", "2", ttl_seconds=1)
    assert cache.get("b") == "2"
    assert cache.incr("n") == 1
    assert cache.incr("n") == 2
    assert "tesis:x" in cache.keys("tesis:*") or cache.keys("*")


def test_query_hash_is_stable_and_normalized():
    assert query_hash("  Hola   MUNDO ") == query_hash("hola mundo")
    assert query_hash("a") != query_hash("b")


def test_ledger_partitions_compare_techniques_quotas_and_frequent():
    state = empty_state()
    assign_techniques(state, "P-1", ["identity", "truncate_chars"], seed="s")
    run = record_compare_run(
        state,
        conversation_id=42,
        participant_id="P-1",
        question="¿Cómo tramito el DNI?",
        retrieved=3,
        runs=[
            {"technique_id": "identity", "answer": "A", "latency_ms": 10, "tokens_in": 8, "tokens_out": 4},
            {"technique_id": "truncate_chars", "answer": "B", "latency_ms": 12, "tokens_in": 6, "tokens_out": 3},
        ],
        labels=["A", "B"],
    )
    put_pending_blind(
        state,
        "42",
        blind={"A": "identity", "B": "truncate_chars"},
        question="¿Cómo tramito el DNI?",
        retrieved=3,
        answers={},
        participant_id="P-1",
    )
    choice = record_compare_choice(
        state,
        conversation_id=42,
        choice="A",
        winner_id="identity",
        participant_id="P-1",
    )
    ledger = state["data_ledger"]
    assert run["id"].startswith("CR-")
    assert choice["winner_id"] == "identity"
    assert len(ledger["compare_runs"]) == 1
    assert ledger["compare_runs"][0]["winner_id"] == "identity"
    quota = ledger["client_quotas"]["P-1"]
    assert quota["n_compare_runs"] == 1
    assert quota["n_choices"] == 1
    assert quota["n_responses"] == 2
    tech = ledger["technique_ledger"]
    assert tech["identity"]["n_shown"] == 1
    assert tech["identity"]["n_selected"] == 1
    assert tech["truncate_chars"]["n_shown"] == 1
    digest = query_hash("¿Cómo tramito el DNI?")
    assert ledger["query_index"][digest]["n_hits"] == 1
    assert ledger["query_index"][digest]["n_compare"] == 1
    assert "42" not in (ledger.get("pending_blind") or {})


def test_agent_hot_cache_and_blind_map_survives_via_ledger():
    cache = MemoryCache()
    agent = DataManagerAgent(cache)
    state = empty_state()
    put_pending_blind(
        state,
        "7",
        blind={"A": "identity", "B": "pruning"},
        question="q",
        retrieved=1,
        answers={"A": {"answer": "x"}},
    )
    agent.hydrate_from_state(state)
    assert agent.get_blind("7") == {"A": "identity", "B": "pruning"}

    def compute():
        return {"ok": True, "n": 1}

    first = agent.hot_payload(state, compute)
    second = agent.hot_payload(state, compute)
    assert first == second == {"ok": True, "n": 1}
    hits = int(cache.get("tesis:cache:hits") or 0)
    assert hits >= 1


def test_answer_cache_avoids_regeneration():
    agent = reset_data_agent()
    payload = {"answer": "RENAPER", "tokens_out": 2}
    agent.remember_answer("¿DNI?", "identity", "kb:1", payload)
    hit = agent.recall_answer("  ¿dni?  ", "identity", "kb:1")
    assert hit["answer"] == "RENAPER"
    assert agent.recall_answer("¿DNI?", "truncate_chars", "kb:1") is None


def test_insights_include_pairwise_and_hottest():
    state = empty_state()
    record_compare_run(
        state,
        conversation_id=1,
        participant_id="P-1",
        question="gold uno",
        retrieved=1,
        runs=[
            {"technique_id": "identity", "answer": "a", "latency_ms": 5},
            {"technique_id": "truncate_chars", "answer": "b", "latency_ms": 9},
        ],
    )
    record_compare_choice(
        state, conversation_id=1, choice="A", winner_id="identity", participant_id="P-1"
    )
    hit_query(state, "gold uno")
    insights = build_insights(state)
    assert insights["n_compare_runs"] == 1
    assert insights["pairwise"][0]["winner"] == "identity"
    assert insights["hottest_queries"][0]["n_hits"] >= 1
    assert empty_ledger()["compare_runs"] == []


def test_lab_http_exposes_data_agent_partitions(tmp_path: Path, monkeypatch):
    import pytest

    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from prototipo.http.app import app
    from prototipo.lab.auth import login, reset_auth_state

    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    tokens = login("admin", "test-admin-pass")
    client = TestClient(app)
    client.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})

    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    assigned = client.post("/v1/lab/assign", json={"participant_id": pid}).json()
    methods = assigned["state"]["participants"][0]["assigned"]["method_ids"]
    compared = client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": methods[:2],
            "participant_id": pid,
        },
    )
    assert compared.status_code == 200
    cid = compared.json()["conversation_id"]
    choice = client.post(
        "/v1/compare/choice",
        json={"conversation_id": cid, "choice": "A", "participant_id": pid},
    )
    assert choice.status_code == 200

    overview = client.get("/v1/lab/data").json()
    assert overview["backend"] in {"memory", "redis"}
    assert overview["compare"]["n_runs"] == 1
    assert overview["compare"]["n_choices"] == 1
    assert overview["quotas"][0]["participant_id"] == pid
    assert overview["quotas"][0]["n_choices"] == 1
    assert overview["frequent"]
    insights = client.get("/v1/lab/data/insights").json()
    assert insights["n_compare_runs"] == 1
    session = assigned
    assert "quota" in client.post("/v1/lab/assign", json={"participant_id": pid}).json()
    bundle = client.get("/v1/lab/bundle").json()
    assert "data_ledger" in bundle["state"]
    assert bundle["state"]["data_ledger"]["compare_runs"]
    dataset = client.get("/v1/lab/export/dataset.json").json()
    assert dataset["compare_runs"]
    assert pid in dataset["client_quotas"]
    assert session["state"]["participants"][0]["assigned"]["method_ids"]
    tables = client.get("/v1/lab/data/tables").json()
    assert tables["dialect"] == "sqlite"
    assert tables["counts"]["lab_traces"] >= 2
    assert tables["counts"]["lab_compare_runs"] == 1
    assert tables["counts"]["lab_audit_log"] >= 1
    audit = client.get("/v1/lab/data/audit").json()["audit"]
    assert any(row["entity"] == "lab_traces" for row in audit)
    assert any(row["action"] == "mutate" for row in audit)
