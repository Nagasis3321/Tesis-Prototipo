"""HTTP del laboratorio: consentimiento, trazas, stats y export. Sin ElMisio."""

from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.http.app import app
from prototipo.lab.store import reset_store


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    from prototipo.lab.auth import login, reset_auth_state

    reset_auth_state()
    path = tmp_path / "lab.json"
    reset_store(path)
    tokens = login("admin", "test-admin-pass")
    api = TestClient(app)
    api.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    return api


def test_lab_bundle_starts_empty(client):
    body = client.get("/v1/lab/bundle").json()
    assert body["totals"]["n_users"] == 0
    assert body["state"]["gold"]
    assert body["methods"] == []


def test_lab_flow_consent_chat_likert_stats(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    assert pid
    client.post("/v1/lab/consent", json={"participant_id": pid})
    client.post(
        "/v1/lab/profile",
        json={
            "participant_id": pid,
            "first_name": "Lucía",
            "last_name": "Ferreira",
            "dni": "40111222",
            "role": "Estudiante",
            "age_range": "18-24",
        },
    )
    assigned = client.post("/v1/lab/assign", json={"participant_id": pid}).json()
    method = assigned["state"]["participants"][0]["assigned"]["method_ids"][0]
    chat = client.post(
        "/v1/chat",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "method_id": method,
            "participant_id": pid,
        },
    )
    assert chat.status_code == 200
    likert = client.post(
        "/v1/lab/likert",
        json={
            "participant_id": pid,
            "utilidad": 4,
            "claridad": 4,
            "completitud": 3,
            "confianza": 4,
            "overall": 4,
        },
    )
    assert likert.status_code == 200
    stats = client.get("/v1/lab/stats").json()
    assert stats["totals"]["n_responses"] >= 1
    assert stats["totals"]["n_registered"] == 1
    assert any(row["n_likert"] >= 1 for row in stats["methods"])
    csv_body = client.get("/v1/lab/export/tecnicas.csv")
    assert csv_body.status_code == 200
    assert "n_responses" in csv_body.text
    tex = client.get("/v1/lab/export/tabla.tex")
    assert "tab:tecnicas" in tex.text


def test_lab_compare_choice_records_trace(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    compared = client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": ["identity", "truncate_chars"],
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
    bundle = client.get("/v1/lab/bundle").json()
    traces = bundle["state"]["traces"]
    assert len(traces) == 2
    assert {row["method_id"] for row in traces} == {"identity", "truncate_chars"}
    assert all(isinstance(row["latency_ms"], int) for row in traces)
    picked = next(row for row in traces if row.get("compare_choice") == "A")
    assert picked["participant_id"] == pid
    assert picked["method_id"] == "identity"
    assert picked["query"]
    assert picked.get("answer")


def test_compare_pending_reopens_answers_without_recompute(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    compared = client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": ["identity", "truncate_chars"],
            "participant_id": pid,
        },
    )
    assert compared.status_code == 200
    body = compared.json()
    cid = body["conversation_id"]
    pending = client.get(
        "/v1/compare/pending",
        params={"conversation_id": cid, "participant_id": pid},
    )
    assert pending.status_code == 200
    data = pending.json()
    assert data["conversation_id"] == cid
    assert data["question"]
    assert len(data["answers"]) >= 2
    assert {row["label"] for row in data["answers"]} <= {"A", "B", "C"}
    assert all((row.get("answer") or "").strip() for row in data["answers"])


def test_lab_assign_is_unified_compare_and_likert_shares_trace(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    assigned = client.post("/v1/lab/assign", json={"participant_id": pid}).json()
    block = assigned["state"]["participants"][0]["assigned"]
    methods = block["method_ids"]
    assert block["protocol"] == "compare"
    assert len(block["gold_query_ids"]) == 10
    assert len(methods) == 6
    assert set(methods) == {
        "identity",
        "truncate_chars",
        "llmlingua2",
        "pruning",
        "rerank_then_llmlingua2",
        "rerank_then_summarization",
    }
    from prototipo.lab.seed import campaign_methods_for_turn

    expected_turn0 = set(
        campaign_methods_for_turn(methods, 0, block["seed"] or "elm")
    )
    # Cliente manda terna fija vieja: la API debe rotar sobre freeze_six.
    compared = client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": ["identity", "truncate_chars", "rerank_then_truncate"],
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
    likert = client.post(
        "/v1/lab/likert",
        json={"participant_id": pid, "utilidad": 5, "completitud": 3},
    )
    assert likert.status_code == 200
    traces = likert.json()["state"]["traces"]
    assert len(traces) == 3
    assert {row["method_id"] for row in traces} == expected_turn0
    assert "rerank_then_truncate" not in {row["method_id"] for row in traces}
    rated = next(row for row in traces if row.get("likert"))
    assert rated["compare_choice"] == "A"
    assert rated["likert"]["utilidad"] == 5
    assert rated["likert"]["completitud"] == 3
    assert rated["likert"]["overall"] == 4
    assert rated["eval_kind"] == "compare"
    assert all(isinstance(row["latency_ms"], int) for row in traces)
    stats = client.get("/v1/lab/stats").json()
    assert stats["totals"]["n_likert"] >= 1
    assert stats["totals"]["n_compare"] >= 1
    assert stats["totals"]["n_selections"] >= 1


def test_lab_compare_and_likert_can_be_revised_without_new_turn(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    client.post("/v1/lab/assign", json={"participant_id": pid})
    compared = client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": ["identity", "truncate_chars", "rerank_then_truncate"],
            "participant_id": pid,
        },
    )
    assert compared.status_code == 200
    cid = compared.json()["conversation_id"]
    first = client.post(
        "/v1/compare/choice",
        json={"conversation_id": cid, "choice": "A", "participant_id": pid},
    )
    assert first.status_code == 200
    winner_a = first.json()["technique_id"]
    likert = client.post(
        "/v1/lab/likert",
        json={"participant_id": pid, "utilidad": 5, "completitud": 3},
    )
    assert likert.status_code == 200
    before = likert.json()["state"]
    person_before = next(p for p in before["participants"] if p["id"] == pid)
    index_before = person_before["assigned"]["current_query_index"]
    n_traces = len(before["traces"])
    quota_before = ((before.get("data_ledger") or {}).get("client_quotas") or {}).get(pid) or {}

    revised = client.post(
        "/v1/compare/choice",
        json={"conversation_id": cid, "choice": "B", "participant_id": pid},
    )
    assert revised.status_code == 200, revised.text
    winner_b = revised.json()["technique_id"]
    assert winner_b != winner_a
    scored = client.post(
        "/v1/lab/likert",
        json={
            "participant_id": pid,
            "utilidad": 2,
            "completitud": 1,
            "query": "¿Cómo tramito el DNI en RENAPER?",
            "conversation_id": cid,
        },
    )
    assert scored.status_code == 200
    after = scored.json()["state"]
    traces = after["traces"]
    assert len(traces) == n_traces
    picked = [row for row in traces if row.get("compare_choice")]
    assert len(picked) == 1
    assert picked[0]["compare_choice"] == "B"
    assert picked[0]["method_id"] == winner_b
    assert picked[0]["likert"]["utilidad"] == 2
    assert picked[0]["likert"]["completitud"] == 1
    assert all(not row.get("likert") for row in traces if not row.get("compare_choice"))
    person_after = next(p for p in after["participants"] if p["id"] == pid)
    assert person_after["assigned"]["current_query_index"] == index_before
    quota_after = ((after.get("data_ledger") or {}).get("client_quotas") or {}).get(pid) or {}
    if quota_before.get("n_choices") is not None:
        assert quota_after.get("n_choices") == quota_before.get("n_choices")
    if quota_before.get("n_likert") is not None:
        assert quota_after.get("n_likert") == quota_before.get("n_likert")


def test_lab_identify_reuses_existing_email_or_dni(client):
    first = client.post(
        "/v1/lab/identify",
        json={
            "email": "ana@ugd.edu.ar",
            "dni": "30.111.222",
            "first_name": "Ana",
            "last_name": "Pérez",
            "create": True,
        },
    )
    assert first.status_code == 200
    body = first.json()
    assert body["created"] is True
    assert body["found"] is False
    pid = body["state"]["current_id"]
    assert len(body["state"]["participants"]) == 1

    again = client.post(
        "/v1/lab/identify",
        json={
            "email": "ANA@ugd.edu.ar",
            "dni": "30111222",
            "first_name": "Ana",
            "last_name": "Pérez",
            "create": True,
        },
    )
    assert again.status_code == 200
    reused = again.json()
    assert reused["found"] is True
    assert reused["created"] is False
    assert reused["state"]["current_id"] == pid
    assert len(reused["state"]["participants"]) == 1


def test_lab_identify_login_unknown_does_not_create(client):
    miss = client.post(
        "/v1/lab/identify",
        json={"email": "nadie@ugd.edu.ar", "dni": "11111111", "create": False},
    )
    assert miss.status_code == 200
    body = miss.json()
    assert body["found"] is False
    assert body["created"] is False
    assert body["state"]["participants"] == []


def test_lab_identify_login_requires_email_and_dni(client):
    created = client.post(
        "/v1/lab/identify",
        json={
            "email": "ana@ugd.edu.ar",
            "dni": "30111222",
            "first_name": "Ana",
            "last_name": "Pérez",
            "create": True,
        },
    ).json()
    pid = created["state"]["current_id"]

    ok = client.post(
        "/v1/lab/identify",
        json={"email": "ANA@ugd.edu.ar", "dni": "30.111.222", "create": False},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["found"] is True
    assert body["created"] is False
    assert body["state"]["current_id"] == pid

    wrong = client.post(
        "/v1/lab/identify",
        json={"email": "ana@ugd.edu.ar", "dni": "99999999", "create": False},
    )
    assert wrong.status_code == 200
    missed = wrong.json()
    assert missed["found"] is False
    assert missed["created"] is False
    assert missed["state"]["participants"] == []
    stored = client.get("/v1/lab/bundle").json()
    assert len(stored["state"]["participants"]) == 1


def test_lab_identify_login_by_dni_only(client):
    created = client.post(
        "/v1/lab/identify",
        json={
            "email": "ana@ugd.edu.ar",
            "dni": "30111222",
            "first_name": "Ana",
            "last_name": "Pérez",
            "create": True,
        },
    ).json()
    pid = created["state"]["current_id"]

    ok = client.post("/v1/lab/identify", json={"dni": "30.111.222", "create": False})
    assert ok.status_code == 200
    body = ok.json()
    assert body["found"] is True
    assert body["created"] is False
    assert body["state"]["current_id"] == pid

    miss = client.post("/v1/lab/identify", json={"dni": "99999999", "create": False})
    assert miss.status_code == 200
    missed = miss.json()
    assert missed["found"] is False
    assert missed["created"] is False


def test_lab_identify_session_bundle_is_lean(client):
    """identify/profile no deben devolver ledger/traces/stats globales (login rápido)."""
    created = client.post(
        "/v1/lab/identify",
        json={
            "email": "lean@ugd.edu.ar",
            "dni": "40111222",
            "first_name": "Lean",
            "last_name": "User",
            "create": True,
        },
    )
    assert created.status_code == 200
    body = created.json()
    state = body["state"]
    assert state["participants"]
    assert state.get("traces") == []
    ledger = state.get("data_ledger") or {}
    assert ledger.get("compare_runs") == []
    assert ledger.get("pending_blind") in ({}, None) or ledger.get("pending_blind") == {}
    assert body.get("methods") == []
    assert body.get("users") == []
    assert body.get("totals") in ({}, None) or body.get("totals") == {}

    profile = client.post(
        "/v1/lab/profile",
        json={
            "participant_id": state["current_id"],
            "first_name": "Lean",
            "last_name": "User",
            "dni": "40111222",
            "role": "Estudiante",
            "age_range": "18-24",
        },
    )
    assert profile.status_code == 200
    pstate = profile.json()["state"]
    assert (pstate.get("data_ledger") or {}).get("compare_runs") == []
    assert pstate.get("traces") == []


def test_lab_profile_requires_name_and_dni(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    missing = client.post(
        "/v1/lab/profile",
        json={"participant_id": pid, "role": "Estudiante", "age_range": "18-24"},
    )
    assert missing.status_code == 400

    ok = client.post(
        "/v1/lab/profile",
        json={
            "participant_id": pid,
            "first_name": "Lucía",
            "last_name": "Ferreira",
            "dni": "40.111.222",
            "age_range": "25-34",
            "role": "Estudiante",
            "scope": "Posadas",
            "study_link": "Independiente",
            "tramite_experience": "Varios",
            "chatbot_experience": "Alguna vez",
            "device": "Notebook",
        },
    )
    assert ok.status_code == 200
    person = ok.json()["state"]["participants"][0]
    assert person["first_name"] == "Lucía"
    assert person["last_name"] == "Ferreira"
    assert person["dni"] == "40111222"
    assert person["profile"]["scope"] == "Posadas"
    assert person["profile"]["study_link"] == "Independiente"
    assert person["profile"]["tramite_experience"] == "Varios"
    users = client.get("/v1/lab/stats").json()["users"]
    assert users[0]["dni"] == "40111222"
    assert users[0]["first_name"] == "Lucía"


def test_lab_profile_rejects_duplicate_dni(client):
    first = client.post(
        "/v1/lab/identify",
        json={
            "email": "ana@ugd.edu.ar",
            "dni": "30111222",
            "first_name": "Ana",
            "last_name": "Pérez",
            "create": True,
        },
    ).json()
    assert first["created"] is True
    second = client.post(
        "/v1/lab/identify",
        json={
            "email": "lucia@ugd.edu.ar",
            "dni": "40111222",
            "first_name": "Lucía",
            "last_name": "Ferreira",
            "create": True,
        },
    ).json()
    pid = second["state"]["current_id"]
    clash = client.post(
        "/v1/lab/profile",
        json={
            "participant_id": pid,
            "first_name": "Lucía",
            "dni": "30111222",
        },
    )
    assert clash.status_code == 409


def test_lab_exclude_and_invite(client):
    first = client.post("/v1/lab/participants").json()
    pid = first["state"]["current_id"]
    client.post(f"/v1/lab/participants/{pid}/exclude", json={"reason": "Prueba"})
    stats = client.get("/v1/lab/stats").json()
    assert stats["totals"]["n_users"] == 1
    assert stats["users"][0]["status"] == "excluded"
    included = client.post(f"/v1/lab/participants/{pid}/include")
    assert included.status_code == 200
    stats2 = client.get("/v1/lab/stats").json()
    assert stats2["users"][0]["status"] in {"invited", "in_progress", "complete"}


def test_lab_delete_participant_drops_from_valid_traces(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": ["identity", "truncate_chars"],
            "participant_id": pid,
        },
    )
    before = client.get("/v1/lab/metrics").json()
    assert before["totals"]["n_responses"] >= 2
    deleted = client.post(f"/v1/lab/participants/{pid}/delete")
    assert deleted.status_code == 200
    after = client.get("/v1/lab/metrics").json()
    assert after["totals"]["n_responses"] == 0
    users = client.get("/v1/lab/stats").json()["users"]
    assert users[0]["status"] == "deleted"
    tables = client.get("/v1/lab/export/tablas").json()
    assert "lab_audit_log" in tables["tables"]
    assert "lab_participants" in tables["tables"]
    csv_users = client.get("/v1/lab/export/usuarios.csv")
    assert csv_users.status_code == 200
    assert "codigo" in csv_users.text
    csv_tech = client.get("/v1/lab/export/tecnicas-resultados.csv")
    assert "winrate_pct" in csv_tech.text
    csv_table = client.get("/v1/lab/export/tablas/lab_participants.csv")
    assert csv_table.status_code == 200
    assert "participant_id" in csv_table.text
    csv_logs = client.get("/v1/lab/export/logs.csv")
    assert "user_agent" in csv_logs.text
    for window in ("logs-24h.csv", "logs-8h.csv", "logs-4h.csv", "logs-1h.csv", "logs-20m.csv"):
        windowed = client.get(f"/v1/lab/export/{window}")
        assert windowed.status_code == 200, window
        assert "user_agent" in windowed.text
    csv_ans = client.get("/v1/lab/export/respuestas.csv")
    assert "respuestas_ofrecidas" in csv_ans.text
    metricas = client.get("/v1/lab/export/respuestas-metricas.csv")
    assert metricas.status_code == 200
    assert "ragas_faithfulness_por_tecnica" in metricas.text
    assert "usuario" not in metricas.text.splitlines()[0]
    usuarios = client.get("/v1/lab/export/respuestas-usuarios.csv")
    assert "usuario" in usuarios.text.splitlines()[0]
    assert "likert_utilidad" not in usuarios.text.splitlines()[0]
    both = client.get("/v1/lab/export/respuestas-metricas-usuario.csv")
    assert "usuario" in both.text.splitlines()[0]
    assert "likert_utilidad" in both.text.splitlines()[0]
    completo = client.get("/v1/lab/export/respuestas-completo.csv")
    assert "tokens_in_seleccion" in completo.text.splitlines()[0]
    detail_txt = client.get("/v1/lab/export/respuestas-detalle.txt")
    assert detail_txt.status_code == 200
    assert "Detalle de respuestas generadas" in detail_txt.text
    detail_csv = client.get("/v1/lab/export/respuestas-detalle.csv")
    assert detail_csv.status_code == 200
    assert "pipeline_id" in detail_csv.text
    assert "tokens_cut" in detail_csv.text


def test_compare_persists_s5_metrics_and_metrics_endpoints(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    compared = client.post(
        "/v1/compare",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "techniques": ["identity", "truncate_chars"],
            "participant_id": pid,
        },
    )
    assert compared.status_code == 200
    bundle = client.get("/v1/lab/bundle").json()
    traces = bundle["state"]["traces"]
    assert len(traces) == 2
    assert all("reduce_ms" in row for row in traces)
    assert all(row.get("tokens_received") is not None for row in traces)
    overview = client.get("/v1/lab/metrics").json()
    assert "techniques" in overview
    assert "participants" in overview
    assert any(row["method_id"] in {"identity", "truncate_chars"} for row in overview["techniques"])
    particular = client.get(f"/v1/lab/metrics/participants/{pid}").json()
    assert particular["participant"]["id"] == pid
    assert len(particular["traces"]) == 2
    listed = client.get("/v1/lab/traces", params={"participant_id": pid}).json()
    assert listed["n"] == 2
    session = client.get("/v1/lab/session/metrics", params={"participant_id": pid}).json()
    assert session["participant_id"] == pid
    assert session["particular"]["traces"]
    assert session["general"]["techniques"]


def test_session_metrics_without_admin_token(tmp_path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    from prototipo.lab.auth import login, reset_auth_state

    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    tokens = login("admin", "test-admin-pass")
    authed = TestClient(app)
    authed.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    invited = authed.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    authed.post("/v1/lab/consent", json={"participant_id": pid})
    public = TestClient(app)
    body = public.get("/v1/lab/session/metrics", params={"participant_id": pid})
    assert body.status_code == 200
    assert body.json()["participant_id"] == pid


def test_audit_captures_ip_and_block_rejects(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    audit = client.get("/v1/lab/data/audit", params={"limit": 20}).json()["audit"]
    assert audit
    assert any(row.get("ip") for row in audit)
    blocked = client.post(
        "/v1/lab/security/block",
        json={"ip": "203.0.113.9", "reason": "prueba"},
    )
    assert blocked.status_code == 200
    denied = client.get("/v1/lab/bundle", headers={"X-Forwarded-For": "203.0.113.9"})
    assert denied.status_code == 403
    health = client.get("/v1/health", headers={"X-Forwarded-For": "203.0.113.9"})
    assert health.status_code == 200


def test_likert_does_not_clone_last_turn_on_simple_chat(client):
    invited = client.post("/v1/lab/participants").json()
    pid = invited["state"]["current_id"]
    client.post("/v1/lab/consent", json={"participant_id": pid})
    gold = client.post(
        "/v1/chat",
        json={
            "message": "¿Cómo tramito el DNI en RENAPER?",
            "history": [],
            "method_id": "identity",
            "participant_id": pid,
        },
    )
    assert gold.status_code == 200
    assert gold.json()["mode"] != "simple"
    client.post(
        "/v1/lab/likert",
        json={"participant_id": pid, "utilidad": 4, "completitud": 4, "overall": 4},
    )
    off = client.post(
        "/v1/chat",
        json={
            "message": "¿Qué documentación necesito para reinscripción?",
            "history": [],
            "method_id": "identity",
            "participant_id": pid,
        },
    )
    assert off.status_code == 200
    assert off.json()["mode"] == "simple"
    likert = client.post(
        "/v1/lab/likert",
        json={
            "participant_id": pid,
            "utilidad": 2,
            "completitud": 2,
            "overall": 2,
            "query": "¿Qué documentación necesito para reinscripción?",
        },
    )
    assert likert.status_code == 200
    traces = likert.json()["state"]["traces"]
    mine = [row for row in traces if row["participant_id"] == pid]
    assert len(mine) == 1
    assert mine[0]["query"] == "¿Cómo tramito el DNI en RENAPER?"
    assert mine[0]["likert"]["overall"] == 4


def test_invite_ids_skip_gaps(client):
    first = client.post("/v1/lab/participants").json()["state"]["current_id"]
    second = client.post("/v1/lab/participants").json()["state"]["current_id"]
    assert first != second
    assert first.startswith("P-")
    assert int(second.split("-")[1]) == int(first.split("-")[1]) + 1


def test_lab_decision_dashboard(client):
    body = client.get("/v1/lab/decision").json()
    assert body["schema"] == "tesis.decision.v1"
    assert set(body["windows"]) == {
        "fidelity",
        "human",
        "efficiency",
        "operability",
        "synthesis",
    }
    assert len(body["windows"]["fidelity"]["rows"]) == 6
    assert body["thresholds"]["fact_recall_min"] == 0.85

