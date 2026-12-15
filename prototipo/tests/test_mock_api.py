"""Pruebas de contrato del servidor mock (`prototipo.mock_api`) sin modelos ni DB."""

from __future__ import annotations

import base64
import json
import threading
import time
import urllib.request

from prototipo.mock_api.server import MockApiServer


def _req(base: str, method: str, path: str, body: dict | None = None, headers: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{base}{path}", data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read()


def test_mock_api_full_contract() -> None:
    srv = MockApiServer(("127.0.0.1", 0))
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        # 1. Públicos
        st, _, raw = _req(base, "GET", "/v1/health")
        assert st == 200 and json.loads(raw)["ok"] is True

        st, _, raw = _req(base, "GET", "/v1/catalog")
        cat = json.loads(raw)
        assert st == 200 and len(cat["techniques"]) >= 5 and len(cat["sequences"]) >= 5

        st, _, raw = _req(base, "GET", "/v1/prompts")
        assert st == 200 and len(json.loads(raw)["topics"]) == 9

        # 2. Participante: identify -> consent -> profile -> assign -> metrics -> feedback
        st, _, raw = _req(
            base,
            "POST",
            "/v1/lab/identify",
            {"dni": "41999888", "email": "test@example.com", "first_name": "Ana", "last_name": "Pérez", "create": True},
        )
        ident = json.loads(raw)
        assert st == 200 and ident["found"] is True and ident["created"] is True
        pid = ident["state"]["current_id"]
        assert pid.startswith("P-")

        for path, payload in [
            ("/v1/lab/consent", {"participant_id": pid}),
            ("/v1/lab/profile", {"participant_id": pid, "role": "Ciudadano", "age_range": "25-34"}),
            ("/v1/lab/assign", {"participant_id": pid}),
        ]:
            st, _, raw = _req(base, "POST", path, payload)
            assert st == 200 and "state" in json.loads(raw)

        st, _, raw = _req(base, "GET", f"/v1/lab/session/metrics?participant_id={pid}")
        sm = json.loads(raw)
        assert st == 200 and sm["participant_id"] == pid and "general" in sm

        # 3. Compare SSE streaming + choice + ragas
        st, ctype, raw = _req(
            base,
            "POST",
            "/v1/compare/stream",
            {"message": "¿Cómo tramito el boleto estudiantil?", "techniques": ["identity", "rerank_then_llmlingua2", "rerank_then_truncate"], "participant_id": pid},
        )
        assert st == 200 and "text/event-stream" in ctype
        sse_text = raw.decode("utf-8")
        for ev in ("event: phase", "event: answer_delta", "event: answer_done", "event: meta", "event: done"):
            assert ev in sse_text, f"Falta evento SSE {ev}"

        # Extraer conversation_id del evento meta
        conv_id = None
        for block in sse_text.split("\n\n"):
            if "event: meta" in block:
                for line in block.splitlines():
                    if line.startswith("data:"):
                        conv_id = json.loads(line[5:])["conversation_id"]
        assert conv_id is not None

        st, _, raw = _req(base, "POST", "/v1/compare/choice", {"conversation_id": conv_id, "choice": "B", "participant_id": pid})
        ch = json.loads(raw)
        assert st == 200 and ch["ok"] is True and ch["technique_id"] == "rerank_then_llmlingua2"

        st, _, raw = _req(base, "GET", f"/v1/compare/ragas?conversation_id={conv_id}")
        assert st == 200 and len(json.loads(raw)["arms"]) == 3

        # 4. Admin Auth JWT + todas las vistas admin
        st, _, raw = _req(base, "POST", "/v1/auth/login", {"username": "admin", "password": "secret"})
        tok = json.loads(raw)
        assert st == 200 and tok["access_token"]
        payload_b64 = tok["access_token"].split(".")[1]
        payload_b64 += "=" * ((4 - len(payload_b64) % 4) % 4)
        jwt_body = json.loads(base64.urlsafe_b64decode(payload_b64))
        assert jwt_body["exp"] > time.time() + 3600

        auth_hdr = {"Authorization": f"Bearer {tok['access_token']}"}
        for view in ("panel", "usuarios", "banco", "trazas", "contextos", "analisis", "hipotesis", "exportacion"):
            st, _, raw = _req(base, "GET", f"/v1/lab/admin/views/{view}", headers=auth_hdr)
            assert st == 200 and json.loads(raw)

        for ep in (
            "/v1/lab/salud",
            "/v1/lab/host-metrics/history?minutes=60",
            "/v1/lab/ops-logs",
            "/v1/lab/decision",
            "/v1/lab/research/dashboard",
            "/v1/lab/research/dashboard/consultations",
            "/v1/lab/export/tablas",
        ):
            st, _, _ = _req(base, "GET", ep, headers=auth_hdr)
            assert st == 200

        st, ctype, raw = _req(base, "GET", "/v1/lab/export/traces.csv", headers=auth_hdr)
        assert st == 200 and "text/csv" in ctype and b"method_id" in raw
    finally:
        srv.shutdown()
        srv.server_close()
