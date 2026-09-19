"""Agente gestor de datos: cache, ledger partido, compare, cupos e insights."""

from pathlib import Path

import pytest

from prototipo.data import keys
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


def test_memory_cache_roundtrip_and_ttl(monkeypatch):
    cache = MemoryCache()
    cache.set("a", "1")
    assert cache.get("a") == "1"
    cache.set("b", "2", ttl_seconds=1)
    assert cache.get("b") == "2"
    assert cache.incr("n") == 1
    assert cache.incr("n") == 2
    cache.set("tesis:x", "ok")
    assert "tesis:x" in cache.keys("tesis:*")

    # Expiry por TTL: avanza monotonic sin sleep real.
    clock = {"now": 1000.0}

    def fake_monotonic():
        return clock["now"]

    monkeypatch.setattr("prototipo.data.cache.memory.time.monotonic", fake_monotonic)
    cache.set("ephemeral", "v", ttl_seconds=5)
    assert cache.get("ephemeral") == "v"
    clock["now"] = 1006.0
    assert cache.get("ephemeral") is None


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
    assert "42" in (ledger.get("pending_blind") or {})


def test_record_compare_choice_replace_swaps_winner_without_new_quota():
    state = empty_state()
    record_compare_run(
        state,
        conversation_id=42,
        participant_id="P-1",
        question="¿Cómo tramito el DNI?",
        retrieved=3,
        runs=[
            {"technique_id": "identity", "answer": "A", "latency_ms": 10},
            {"technique_id": "truncate_chars", "answer": "B", "latency_ms": 12},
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
    record_compare_choice(
        state,
        conversation_id=42,
        choice="A",
        winner_id="identity",
        participant_id="P-1",
    )
    record_compare_choice(
        state,
        conversation_id=42,
        choice="B",
        winner_id="truncate_chars",
        participant_id="P-1",
        replace_existing=True,
    )
    ledger = state["data_ledger"]
    assert "42" in (ledger.get("pending_blind") or {})
    assert ledger["client_quotas"]["P-1"]["n_choices"] == 1
    assert ledger["technique_ledger"]["identity"]["n_selected"] == 0
    assert ledger["technique_ledger"]["truncate_chars"]["n_selected"] == 1
    assert ledger["compare_runs"][0]["choice"] == "B"
    assert ledger["compare_runs"][0]["winner_id"] == "truncate_chars"
    assert len(ledger["compare_choices"]) == 2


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
    cache = MemoryCache()
    agent = reset_data_agent(cache)
    payload = {"answer": "RENAPER", "tokens_out": 2, "latency_ms": 42}
    agent.remember_answer("¿DNI?", "identity", "kb:1", payload)
    # Misma normalización de query_hash: espacios/mayúsculas no cambian la clave.
    assert query_hash("¿DNI?") == query_hash("  ¿dni?  ")
    hit = agent.recall_answer("  ¿dni?  ", "identity", "kb:1")
    assert hit["answer"] == "RENAPER"
    assert hit["latency_ms"] == 42
    assert agent.recall_answer("¿DNI?", "truncate_chars", "kb:1") is None
    hits = int(cache.get(keys.CACHE_HITS) or 0)
    misses = int(cache.get(keys.CACHE_MISSES) or 0)
    assert hits >= 1
    assert misses >= 1


def test_hydrate_conversation_seq_uses_max_of_ledger_and_cache():
    cache = MemoryCache()
    cache.set(keys.CONV_SEQ, "1500")
    agent = DataManagerAgent(cache)
    state = empty_state()
    state["data_ledger"] = empty_ledger()
    state["data_ledger"]["conversation_seq"] = 1200
    agent.hydrate_from_state(state)
    assert int(cache.get(keys.CONV_SEQ)) == 1500
    state["data_ledger"]["conversation_seq"] = 2000
    agent.hydrate_from_state(state)
    assert int(cache.get(keys.CONV_SEQ)) == 2000


def test_frequent_mirror_and_hot_frequent():
    cache = MemoryCache()
    agent = reset_data_agent(cache)
    state = empty_state()
    hit_query(state, "¿Cómo tramito el DNI?")
    hit_query(state, "¿Cómo tramito el DNI?")
    hit_query(state, "horario RENAPER")
    agent.hydrate_from_state(state)

    # Espejo por hash + top caliente.
    mirrored = agent.recall_frequent("¿Cómo tramito el DNI?")
    assert mirrored is not None
    assert int(mirrored["n_hits"]) >= 2
    top = agent.hot_frequent(state, limit=5)
    assert top
    assert int(top[0]["n_hits"]) >= int(top[-1]["n_hits"])
    # Segundo hot_frequent debe pegar FREQ_TOP (hit).
    hits_before = int(cache.get(keys.CACHE_HITS) or 0)
    again = agent.hot_frequent(state, limit=5)
    assert again == top[:5] or again[0]["hash"] == top[0]["hash"]
    assert int(cache.get(keys.CACHE_HITS) or 0) > hits_before


def test_s4_candidates_cache_roundtrip_and_counters():
    cache = MemoryCache()
    agent = reset_data_agent(cache)
    payload = {"candidates": [{"id": "c1", "text": "doc", "score": 0.9}], "kb_fingerprint": "kb:1"}
    agent.remember_s4("¿DNI?", "kb:1", payload)
    assert agent.recall_s4("  ¿dni?  ", "kb:1")["candidates"][0]["id"] == "c1"
    assert agent.recall_s4("¿DNI?", "kb:other") is None
    assert int(cache.get(keys.CACHE_HITS) or 0) >= 1
    assert int(cache.get(keys.CACHE_MISSES) or 0) >= 1


def test_s5_reduced_cache_roundtrip(monkeypatch):
    monkeypatch.setenv("TESIS_S5_CACHE", "1")
    cache = MemoryCache()
    agent = reset_data_agent(cache)
    payload = {
        "kind": "TEXT",
        "text": "horario 8 a 14",
        "method_id": "llmlingua2",
        "params": {"target_tokens": 400},
        "tokens_in": 200,
        "tokens_out": 40,
        "ratio": 0.2,
        "latency_ms": 1200,
        "warnings": [],
    }
    agent.remember_s5("abc123deadbeef00", payload)
    hit = agent.recall_s5("abc123deadbeef00")
    assert hit["method_id"] == "llmlingua2"
    assert hit["tokens_out"] == 40
    assert agent.recall_s5("missing") is None


def test_hot_session_and_quota_cache():
    cache = MemoryCache()
    agent = reset_data_agent(cache)
    state = empty_state()
    assign_techniques(state, "P-9", ["identity", "pruning"], seed="q")
    agent.hydrate_from_state(state)

    calls = {"n": 0}

    def compute():
        calls["n"] += 1
        return {"participant_id": "P-9", "ok": True}

    first = agent.hot_session(state, "P-9", compute)
    second = agent.hot_session(state, "P-9", compute)
    assert first == second == {"participant_id": "P-9", "ok": True}
    assert calls["n"] == 1

    hits_before = int(cache.get(keys.CACHE_HITS) or 0)
    quota = agent.quota_of(state, "P-9")
    assert quota["participant_id"] == "P-9"
    assert int(cache.get(keys.CACHE_HITS) or 0) == hits_before + 1
    again = agent.quota_of(state, "P-9")
    assert again["participant_id"] == "P-9"
    assert int(cache.get(keys.CACHE_HITS) or 0) == hits_before + 2


def test_auth_refresh_roundtrip_via_memory_cache():
    import prototipo.data.cache.factory as factory
    from prototipo.data.cache.factory import reset_cache
    from prototipo.lab import auth as lab_auth

    cache = reset_cache("")
    assert isinstance(cache, MemoryCache)
    factory._cache = cache
    lab_auth.reset_auth_state()
    jti = "jti-cache-qa-1"
    lab_auth._refresh_store(jti, "admin", ttl_sec=60)
    assert cache.get(keys.auth_refresh(jti)) == "admin"
    # Simula multi-worker: solo cache compartida, sin dict local.
    lab_auth._REFRESH.clear()
    taken = lab_auth._refresh_take(jti)
    assert taken is not None
    assert taken["sub"] == "admin"
    assert cache.get(keys.auth_refresh(jti)) is None


def test_cached_compare_runs_preserve_latency():
    from prototipo.http.compare import _cached_compare_runs

    agent = reset_data_agent()
    agent.remember_answer(
        "q1",
        "identity",
        "kb:x",
        {"answer": "a", "latency_ms": 77, "tokens_out": 2},
    )
    runs = _cached_compare_runs("q1", ["identity"], "kb:x")
    assert runs is not None
    assert runs[0]["latency_ms"] == 77
    assert runs[0]["from_cache"] is True
    # Sin hit completo (técnica faltante) no inventa latency.
    assert _cached_compare_runs("q1", ["identity", "pruning"], "kb:x") is None


def test_invalidate_stale_hot_keeps_current_revision():
    cache = MemoryCache()
    agent = DataManagerAgent(cache)
    cache.set(keys.hot_bundle(1), '{"old":true}', ttl_seconds=120)
    cache.set(keys.hot_bundle(2), '{"keep":true}', ttl_seconds=120)
    cache.set(keys.insights(1), '{"old":true}', ttl_seconds=120)
    cache.set(keys.hot_session("P-1", 1), '{"old":true}', ttl_seconds=120)
    cache.set(keys.hot_session("P-1", 2), '{"keep":true}', ttl_seconds=120)
    deleted = agent.invalidate_stale_hot(2)
    assert deleted >= 3
    assert cache.get(keys.hot_bundle(2)) == '{"keep":true}'
    assert cache.get(keys.hot_session("P-1", 2)) == '{"keep":true}'
    assert cache.get(keys.hot_bundle(1)) is None
    assert cache.get(keys.insights(1)) is None


def test_hydrate_warms_frequent_quotas_and_compare_runs():
    cache = MemoryCache()
    agent = DataManagerAgent(cache)
    state = empty_state()
    hit_query(state, "¿Cómo tramito el DNI?")
    record_compare_run(
        state,
        conversation_id=9,
        participant_id="P-9",
        question="¿Cómo tramito el DNI?",
        retrieved=2,
        runs=[{"technique_id": "identity", "answer": "A", "latency_ms": 11}],
        labels=["A"],
    )
    state["data_ledger"]["revision"] = 3
    cache.set(keys.hot_bundle(1), '{"stale":true}', ttl_seconds=120)
    agent.hydrate_from_state(state)
    assert agent.recall_frequent("¿Cómo tramito el DNI?") is not None
    assert cache.get(keys.FREQ_TOP) is not None
    assert agent.quota_of(state, "P-9")["n_compare_runs"] == 1
    run_id = state["data_ledger"]["compare_runs"][0]["id"]
    assert agent.recall_compare_run(run_id)["id"] == run_id
    assert cache.get(keys.hot_bundle(1)) is None
    assert cache.get(keys.insights(3)) is not None
    status = agent.cache_status()
    assert "cache_hit_rate" in status
    assert status["ttl"]["answer_s"] == 3600


def test_memory_set_many_pipeline_shape():
    cache = MemoryCache()
    cache.set_many(
        [
            ("tesis:a", "1", 60),
            ("tesis:b", "2", None),
        ]
    )
    assert cache.get("tesis:a") == "1"
    assert cache.get("tesis:b") == "2"


def _redis_available() -> bool:
    try:
        import redis  # type: ignore
    except ImportError:
        return False
    try:
        client = redis.Redis(host="127.0.0.1", port=6379, decode_responses=True, socket_connect_timeout=0.4)
        return bool(client.ping())
    except Exception:
        return False


@pytest.mark.skipif(not _redis_available(), reason="Redis local no responde PING o falta paquete redis")
def test_redis_cache_port_roundtrip_optional():
    from prototipo.data.cache.redis_cache import RedisCache

    cache = RedisCache("redis://127.0.0.1:6379/15")
    key = "tesis:qa:optional:ping"
    try:
        cache.set(key, "ok", ttl_seconds=30)
        assert cache.get(key) == "ok"
        cache.set_many([(f"{key}:m", "batch", 30)])
        assert cache.get(f"{key}:m") == "batch"
        assert cache.incr(f"{key}:n") >= 1
        assert cache.ping() is True
        assert cache.backend_name() == "redis"
    finally:
        cache.delete(key)
        cache.delete(f"{key}:m")
        cache.delete(f"{key}:n")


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
    assert "cache" in overview
    assert "cache_hit_rate" in overview["cache"]
    assert overview["compare"]["n_runs"] == 1
    assert overview["compare"]["n_choices"] == 1
    assert overview["quotas"][0]["participant_id"] == pid
    assert overview["quotas"][0]["n_choices"] == 1
    assert overview["frequent"]
    frequent = client.get("/v1/lab/data/frequent").json()
    assert frequent["frequent"]
    health = client.get("/v1/health").json()
    assert "cache_hits" in health
    assert "cache_hit_rate" in health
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
