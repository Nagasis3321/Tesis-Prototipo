"""Persistencia relacional: tablas, roundtrip y bitacora de auditoria."""

from prototipo.data.db.engine import dialect_name, make_engine
from prototipo.data.db.mapper import load_state, persist_state, table_counts
from prototipo.data.db.models import Base, LabAuditLog, LabTrace
from prototipo.lab.seed import empty_state
from prototipo.lab.store import reset_store


def test_lab_store_uses_sqlite_tables(tmp_path):
    store = reset_store(tmp_path / "campo.sqlite")
    assert store.dialect == "sqlite"
    assert store.ping() is True
    counts = store.counts()
    assert counts["lab_protocol"] == 1
    assert counts["lab_gold_queries"] >= 1
    assert counts["lab_participants"] == 0
    assert "lab_audit_log" in counts
    assert "lab_traces" in counts
    assert "lab_compare_runs" in counts
    assert "lab_ragas_scores" in counts
    assert counts["lab_ragas_scores"] == 0


def test_mutate_persists_participant_and_audit(tmp_path):
    store = reset_store(tmp_path / "campo.sqlite")

    def add_person(state):
        state["participants"].append(
            {
                "id": "P-1001",
                "code": "T-1",
                "status": "in_progress",
                "exclude_reason": None,
                "consent_at": "2026-09-07T00:00:00Z",
                "protocol_version": "v1.3",
                "first_name": "Ana",
                "last_name": "P├®rez",
                "email": "ana@ugd.edu.ar",
                "dni": "30111222",
                "profile": {"role": "Estudiante", "age_range": "18-24"},
                "assigned": None,
                "created_at": "2026-09-07T00:00:00Z",
            }
        )
        state["current_id"] = "P-1001"
        return state

    store.mutate(add_person)
    again = reset_store(tmp_path / "campo.sqlite")
    snap = again.snapshot()
    assert snap["participants"][0]["email"] == "ana@ugd.edu.ar"
    assert snap["participants"][0]["profile"]["role"] == "Estudiante"
    audit = again.audit_rows(limit=50)
    actions = {row["action"] for row in audit}
    assert "mutate" in actions
    assert "insert" in actions
    entities = {row["entity"] for row in audit}
    assert "lab_participants" in entities


def test_trace_survives_reopen(tmp_path):
    store = reset_store(tmp_path / "campo.sqlite")
    store.mutate(lambda state: (
        state["participants"].append(
            {
                "id": "P-1001",
                "code": "T-1",
                "status": "in_progress",
                "exclude_reason": None,
                "consent_at": "2026-09-07T00:00:00Z",
                "protocol_version": "v1.3",
                "first_name": "Ana",
                "last_name": "P├®rez",
                "email": "ana@ugd.edu.ar",
                "dni": "30111222",
                "profile": None,
                "assigned": None,
                "created_at": "2026-09-07T00:00:00Z",
            }
        )
        or state
    ))
    store.mutate(
        lambda state: (
            state["traces"].append(
                {
                    "id": "TR-1",
                    "session_id": "S-P-1001",
                    "participant_id": "P-1001",
                    "query_id": "G01",
                    "query": "┬┐DNI?",
                    "answer": "RENAPER",
                    "method_id": "identity",
                    "tokens_in": 10,
                    "tokens_out": 4,
                    "latency_ms": 12,
                    "retrieved": 3,
                    "kb_fingerprint": "kb:x",
                    "api_version": "v1",
                    "eval_kind": None,
                    "likert": None,
                    "compare_choice": None,
                    "compare_winner_id": None,
                    "justification": "",
                    "s4_fallback": False,
                    "at": "2026-09-07T00:00:01Z",
                }
            )
            or state
        )
    )
    reopened = reset_store(tmp_path / "campo.sqlite")
    traces = reopened.snapshot()["traces"]
    assert len(traces) == 1
    assert traces[0]["answer"] == "RENAPER"
    assert reopened.counts()["lab_traces"] == 1


def test_s5_metrics_survive_reopen(tmp_path):
    store = reset_store(tmp_path / "campo.sqlite")
    store.mutate(
        lambda state: (
            state["participants"].append(
                {
                    "id": "P-1001",
                    "code": "T-1",
                    "status": "in_progress",
                    "exclude_reason": None,
                    "consent_at": "2026-09-07T00:00:00Z",
                    "protocol_version": "v1.3",
                    "first_name": "Ana",
                    "last_name": "P├®rez",
                    "email": "ana@ugd.edu.ar",
                    "dni": "30111222",
                    "profile": None,
                    "assigned": None,
                    "created_at": "2026-09-07T00:00:00Z",
                }
            )
            or state
        )
    )
    store.mutate(
        lambda state: (
            state["traces"].append(
                {
                    "id": "TR-s5",
                    "session_id": "S-P-1001",
                    "participant_id": "P-1001",
                    "query_id": "G01",
                    "query": "┬┐DNI?",
                    "answer": "RENAPER",
                    "method_id": "truncate_chars",
                    "tokens_in": 80,
                    "tokens_out": 20,
                    "latency_ms": 40,
                    "retrieve_ms": 12,
                    "reduce_ms": 8,
                    "tokens_received": 80,
                    "tokens_reduced_to": 40,
                    "tokens_cut": 40,
                    "processing_speed_tok_s": 10000.0,
                    "cost_claude_usd": 0.0012,
                    "compression_ratio": 0.5,
                    "retrieved": 3,
                    "kb_fingerprint": "kb:x",
                    "api_version": "v1",
                    "eval_kind": None,
                    "likert": None,
                    "compare_choice": None,
                    "compare_winner_id": None,
                    "justification": "",
                    "s4_fallback": False,
                    "at": "2026-09-07T00:00:01Z",
                }
            )
            or state
        )
    )
    reopened = reset_store(tmp_path / "campo.sqlite")
    row = reopened.snapshot()["traces"][0]
    assert row["reduce_ms"] == 8
    assert row["tokens_cut"] == 40
    assert row["tokens_received"] == 80
    assert row["cost_claude_usd"] == 0.0012


def test_audit_rows_include_actor_ip_columns(tmp_path):
    store = reset_store(tmp_path / "campo.sqlite")
    store.append_audit(action="insert", entity="lab_participants", entity_id="P-1", summary="alta test")
    rows = store.audit_rows(limit=10)
    assert rows
    assert "ip" in rows[0]
    assert "actor" in rows[0]
    assert "user_agent" in rows[0]


def test_database_url_prefers_postgres_env(monkeypatch):
    monkeypatch.setenv("TESIS_DATABASE_URL", "postgresql://tesis:tesis@postgres:5432/tesis_lab")
    from prototipo.data.db.engine import database_url

    url = database_url()
    assert dialect_name(url) == "postgresql"
    assert "tesis_lab" in url


def test_mapper_roundtrip_empty_protocol(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'x.sqlite').as_posix()}")
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import Session

    with Session(engine) as session:
        persist_state(session, empty_state(), previous=None)
        session.commit()
        loaded = load_state(session)
        counts = table_counts(session)
    assert loaded["protocol"]["version"]
    assert loaded["gold"]
    assert counts["lab_gold_queries"] == len(loaded["gold"])
    assert LabTrace.__tablename__ == "lab_traces"
    assert LabAuditLog.__tablename__ == "lab_audit_log"


def test_mutate_append_traces_uses_cache_and_diff(tmp_path):
    """Append-only no debe reescribir todo: cache + sync diferencial."""
    store = reset_store(tmp_path / "campo.sqlite")

    def add_person(state):
        state["participants"].append(
            {
                "id": "P-2001",
                "code": "T-2",
                "status": "in_progress",
                "exclude_reason": None,
                "consent_at": "2026-09-07T00:00:00Z",
                "protocol_version": "v1.3",
                "first_name": "Bo",
                "last_name": "Li",
                "email": "bo@ugd.edu.ar",
                "dni": "30999888",
                "profile": None,
                "assigned": None,
                "created_at": "2026-09-07T00:00:00Z",
            }
        )
        return state

    store.mutate(add_person)
    assert store._cache is not None
    n0 = len(store.snapshot()["traces"])

    def add_many(state):
        for i in range(30):
            state["traces"].append(
                {
                    "id": f"TR-bulk-{i}",
                    "session_id": "S-P-2001",
                    "participant_id": "P-2001",
                    "query_id": "G01",
                    "query": f"q{i}",
                    "answer": f"a{i}",
                    "method_id": "identity",
                    "tokens_in": 1,
                    "tokens_out": 1,
                    "latency_ms": 1,
                    "retrieved": 1,
                    "kb_fingerprint": "kb:x",
                    "api_version": "v1",
                    "eval_kind": None,
                    "likert": None,
                    "compare_choice": None,
                    "compare_winner_id": None,
                    "justification": "",
                    "s4_fallback": False,
                    "at": f"2026-09-07T00:00:{i:02d}Z",
                }
            )
        return state

    store.mutate(add_many)
    snap = store.snapshot()
    assert len(snap["traces"]) == n0 + 30
    assert store.counts()["lab_traces"] == n0 + 30

    def patch_one(state):
        for row in state["traces"]:
            if row.get("id") == "TR-bulk-0":
                row["compare_choice"] = "A"
                row["compare_winner_id"] = "identity"
                break
        return state

    store.mutate(patch_one)
    again = reset_store(tmp_path / "campo.sqlite")
    patched = [t for t in again.snapshot()["traces"] if t["id"] == "TR-bulk-0"][0]
    assert patched["compare_choice"] == "A"
    assert len(again.snapshot()["traces"]) == n0 + 30
