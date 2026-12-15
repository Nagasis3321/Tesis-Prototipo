"""Servidor HTTP stdlib (ThreadingHTTPServer) para simular /v1/* en puerto 8000."""

from __future__ import annotations

import csv
import io
import json
import os
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .auth import decode_username, token_response
from .seed import (
    CATALOG_SEED,
    KB_FINGERPRINT,
    PROMPTS_SEED,
    build_host_history_rows,
    build_ops_logs_rows,
    build_salud_payload,
    iso_ago,
)
from .state import MockState
from .streaming import iter_compare_sse


class MockApiServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], state: MockState | None = None) -> None:
        self.state = state or MockState()
        self.delay_ms = int(os.environ.get("MOCK_DELAY_MS", "0") or 0)
        super().__init__(server_address, MockRequestHandler)


class MockRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: MockApiServer

    def log_message(self, format: str, *args: Any) -> None:
        if os.environ.get("MOCK_QUIET") == "1":
            return
        super().log_message(format, *args)

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _send_json(self, status: int, body: Any) -> None:
        if self.server.delay_ms > 0:
            time.sleep(self.server.delay_ms / 1000.0)
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self._cors_headers()
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, status: int, content_type: str, data: bytes, filename: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self._cors_headers()
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _parse(self) -> tuple[str, dict[str, list[str]]]:
        parsed = urlparse(self.path)
        return parsed.path.rstrip("/") or "/", parse_qs(parsed.query)

    def _q1(self, qs: dict[str, list[str]], key: str, default: str = "") -> str:
        vals = qs.get(key)
        return vals[0] if vals else default

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self._cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        path, qs = self._parse()
        st = self.server.state

        if path in {"/v1/health", "/health"}:
            return self._send_json(200, {"ok": True, "release": "1.2-mock", "mode": "mock"})
        if path == "/v1/catalog":
            return self._send_json(200, CATALOG_SEED)
        if path == "/v1/prompts":
            return self._send_json(200, PROMPTS_SEED)
        if path in {"/v1/phases", "/phases"}:
            return self._send_json(
                200,
                [
                    {"id": f"S{i}", "name": f"Fase S{i}", "in_container": True, "summary": f"Simulación mock S{i}"}
                    for i in range(1, 8)
                ],
            )
        if path == "/v1/libraries":
            return self._send_json(200, {"api_version": "v1", "note": "Mock mode activo", "phases": [], "frontend": {"used_now": []}})
        if path in {"/v1/knowledge", "/v1/runtime", "/v1/ops/ingress"}:
            return self._send_json(200, {"ok": True, "mock": True, "kb_fingerprint": KB_FINGERPRINT})

        # Auth
        if path == "/v1/auth/me":
            auth_h = self.headers.get("Authorization") or ""
            tok = auth_h.removeprefix("Bearer ").strip()
            return self._send_json(200, {"username": decode_username(tok)})

        # Compare helpers
        if path == "/v1/compare/pending":
            conv_raw = self._q1(qs, "conversation_id")
            if conv_raw and conv_raw.isdigit() and int(conv_raw) in st.pending_compares:
                p = st.pending_compares[int(conv_raw)]
                return self._send_json(200, {"conversation_id": p["conversation_id"], "question": p["question"], "answers": p["answers"], "participant_id": p["participant_id"]})
            return self._send_json(200, {"conversation_id": None, "question": "", "answers": []})

        if path == "/v1/compare/ragas":
            conv_raw = self._q1(qs, "conversation_id")
            if conv_raw and conv_raw.isdigit() and int(conv_raw) in st.pending_compares:
                p = st.pending_compares[int(conv_raw)]
                arms = [{"label": a["label"], "technique_id": a["technique_id"], "question": p["question"], "ragas": a["ragas"]} for a in p["arms"]]
                return self._send_json(200, {"conversation_id": int(conv_raw), "arms": arms})
            return self._send_json(200, {"conversation_id": None, "arms": []})

        # Lab: sesión y admin
        if path == "/v1/lab/session/metrics":
            return self._send_json(200, st.session_metrics(self._q1(qs, "participant_id")))
        if path == "/v1/lab/bundle":
            return self._send_json(200, st.bundle())
        if path == "/v1/lab/stats":
            return self._send_json(200, {"totals": st.totals(), "methods": st.method_stats()})
        if path == "/v1/lab/metrics":
            return self._send_json(200, {"totals": st.totals(), "techniques": st.method_stats()})
        if path == "/v1/lab/data/audit":
            return self._send_json(200, {"audit": st.audit[:200]})
        if path == "/v1/lab/security/ips":
            return self._send_json(200, {"blocked": st.blocked_ips})
        if path == "/v1/lab/decision":
            return self._send_json(200, st.decision_dashboard())
        if path == "/v1/lab/admin/views":
            views = ["panel", "usuarios", "banco", "trazas", "contextos", "analisis", "hipotesis", "exportacion"]
            return self._send_json(200, {"views": {v: {"view": v, "ready": True, "revision": st.revision} for v in views}})
        if path.startswith("/v1/lab/admin/views/"):
            view_id = unquote(path.removeprefix("/v1/lab/admin/views/")).split("/")[0]
            return self._send_json(200, st.admin_view(view_id))

        # Research & Contextos
        if path == "/v1/lab/research/dashboard":
            vol = int(self._q1(qs, "monthly_volume", "50000") or 50000)
            return self._send_json(200, st.research_dashboard(vol))
        if path == "/v1/lab/research/dashboard/consultations":
            users_only = self._q1(qs, "users_only").lower() in {"1", "true", "yes"}
            return self._send_json(200, st.consultations_list(users_only=users_only))
        if path.startswith("/v1/lab/research/dashboard/consultations/"):
            cid = unquote(path.removeprefix("/v1/lab/research/dashboard/consultations/"))
            return self._send_json(200, st.consultation_detail(cid))
        if path == "/v1/lab/research/dashboard/side-by-side":
            qh = self._q1(qs, "query_hash", "demo")
            cols = [
                {
                    "score_id": t["id"],
                    "technique_id": t["method_id"],
                    "participant_id": t["participant_id"],
                    "conversation_id": t["conversation_id"],
                    "trace_id": t["id"],
                    "at": t["at"],
                    "retrieved_context": "\n\n".join(t.get("retrieved_context") or []),
                    "compressed_context_raw": t.get("compressed_context_raw") or "",
                    "compressed_context": t.get("compressed_context") or "",
                    "answer": t.get("answer") or "",
                    "ragas": t.get("ragas"),
                }
                for t in st.traces[:3]
            ]
            return self._send_json(200, {"query_hash": qh, "question": st.traces[0]["question"] if st.traces else "", "technique_ids": [c["technique_id"] for c in cols], "columns": cols})
        if path.startswith("/v1/lab/research/dashboard/inspect/"):
            sid = unquote(path.removeprefix("/v1/lab/research/dashboard/inspect/"))
            row = next((t for t in st.traces if t["id"] == sid), st.traces[0] if st.traces else {})
            return self._send_json(200, {"score_id": sid, **row})
        if path == "/v1/lab/research/dashboard/config.json":
            cfg = json.dumps(st.research_dashboard()["view5"]["pipeline_config"], indent=2).encode("utf-8")
            return self._send_bytes(200, "application/json", cfg, filename="pipeline_config.json")
        if path in {"/v1/lab/research/p1", "/v1/lab/research/p2", "/v1/lab/research/p3", "/v1/lab/research/instances", "/v1/lab/research/audit"} or path.startswith("/v1/lab/research/audit/"):
            return self._send_json(200, {"rows": st.traces[:10], "methods": st.method_stats(), "mock": True})

        # Salud & Ops logs
        if path == "/v1/lab/salud":
            return self._send_json(200, build_salud_payload())
        if path == "/v1/lab/host-metrics/history":
            mins = float(self._q1(qs, "minutes", "60") or 60)
            rows = build_host_history_rows(mins)
            return self._send_json(200, {"minutes": mins, "count": len(rows), "rows": rows})
        if path == "/v1/lab/ops-logs":
            rows = build_ops_logs_rows()
            return self._send_json(
                200,
                {
                    "rows": rows,
                    "count": len(rows),
                    "summary": {"by_level": {"INFO": 2, "WARNING": 1}, "by_service": {"api": 3}, "error_count": 0, "warn_count": 1, "total": 3},
                    "sparkline": {"buckets": 12, "error": [0] * 12, "warn": [0, 0, 0, 0, 1] + [0] * 7},
                    "timeline": None,
                },
            )
        if path == "/v1/lab/ops-logs/timeline":
            cid = self._q1(qs, "corr_id", "corr-mock-001")
            return self._send_json(200, {"corr_id": cid, "count": 2, "wall_ms": 230, "hops": build_ops_logs_rows()[:2]})

        # Exportaciones
        if path == "/v1/lab/export/tablas":
            from .state import EXPORT_TABLES

            return self._send_json(200, {"tables": EXPORT_TABLES})
        if path.startswith("/v1/lab/export/"):
            name = unquote(path.removeprefix("/v1/lab/export/"))
            if name.endswith(".zip"):
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("health.json", json.dumps({"ok": True, "mode": "mock"}))
                    zf.writestr("incidente.md", "# Corte mock\n\nSin errores.\n")
                return self._send_bytes(200, "application/zip", buf.getvalue(), filename=name)
            csv_buf = io.StringIO()
            writer = csv.writer(csv_buf)
            writer.writerow(["id", "participant_id", "method_id", "tokens_in", "tokens_out", "latency_ms"])
            for t in st.traces:
                writer.writerow([t["id"], t["participant_id"], t["method_id"], t["tokens_in"], t["tokens_out"], t["latency_ms"]])
            return self._send_bytes(200, "text/csv; charset=utf-8", csv_buf.getvalue().encode("utf-8"), filename=name)

        return self._send_json(404, {"detail": {"code": "MOCK_NOT_FOUND", "message": f"Ruta no mockeada: {path}"}})

    def do_POST(self) -> None:
        path, _ = self._parse()
        body = self._read_json()
        st = self.server.state

        if path == "/v1/mock/reset":
            st.reset()
            return self._send_json(200, {"ok": True, "reset": True})

        # Auth
        if path == "/v1/auth/login":
            user = str(body.get("username") or "").strip()
            pwd = str(body.get("password") or "").strip()
            if not user or not pwd:
                return self._send_json(401, {"detail": {"code": "AUTH_INVALID", "message": "Ingresá usuario y contraseña (en mock vale cualquiera)."}})
            return self._send_json(200, token_response(user))
        if path == "/v1/auth/refresh":
            user = decode_username(str(body.get("refresh_token") or ""))
            return self._send_json(200, token_response(user))
        if path == "/v1/auth/logout":
            return self._send_json(200, {"ok": True})

        # Chat & Compare
        if path in {"/v1/chat", "/chat"}:
            msg = str(body.get("message") or "")
            mid = str(body.get("method_id") or "rerank_then_llmlingua2")
            conv_id, answers, _ = st.build_compare_arms(msg, [mid], body.get("participant_id"))
            return self._send_json(
                200,
                {
                    "conversation_id": conv_id,
                    "reply": answers[0]["answer"],
                    "prompt_built": False,
                    "generate": False,
                    "phases": {
                        "S1": {"status": "ok", "text": msg, "history_turns": len(body.get("history") or []), "conversation_id": conv_id, "user_id": 1},
                        "S2": {"status": "ok", "query_tokens": max(4, len(msg.split()) * 2), "tokenizer": "mock-tiktoken"},
                        "S3": {"status": "ok", "index": "mock-faiss", "kb_fingerprint": KB_FINGERPRINT, "reused_existing_index": True, "note": "mock"},
                        "S4": {"status": "ok", "retrieved": 4, "route": "tramite", "sources": [{"id": "beeg-1", "score": 0.91, "excerpt": "Boleto estudiantil...", "category": "BEEG"}], "fallback_reason": None},
                    },
                    "libraries": "mock",
                    "method_id": mid,
                    "method_kind": "sequence" if "_" in mid else "technique",
                    "mode": "context",
                    "intent": "tramite",
                    "needs_rating": True,
                },
            )

        if path == "/v1/compare":
            msg = str(body.get("message") or "")
            techs = body.get("techniques") or ["identity", "rerank_then_llmlingua2", "rerank_then_truncate"]
            conv_id, answers, _ = st.build_compare_arms(msg, list(techs), body.get("participant_id"))
            return self._send_json(200, {"conversation_id": conv_id, "question": msg, "mode": "context", "intent": "tramite", "reply": "", "answers": answers, "technique_count": len(answers), "needs_rating": True})

        if path == "/v1/compare/stream":
            msg = str(body.get("message") or "")
            techs = body.get("techniques") or ["identity", "rerank_then_llmlingua2", "rerank_then_truncate"]
            conv_id, answers, arms = st.build_compare_arms(msg, list(techs), body.get("participant_id"))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self._cors_headers()
            self.end_headers()
            self.close_connection = True
            try:
                for chunk in iter_compare_sse(
                    conversation_id=conv_id,
                    question=msg,
                    answers=answers,
                    arms=arms,
                    delay_ms=self.server.delay_ms,
                ):
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            return

        if path == "/v1/compare/choice":
            return self._send_json(200, st.choose_compare(body))

        if path == "/v1/compare/ragas":
            conv_id = body.get("conversation_id")
            if conv_id is not None and int(conv_id) in st.pending_compares:
                p = st.pending_compares[int(conv_id)]
                arms = [{"label": a["label"], "technique_id": a["technique_id"], "question": p["question"], "ragas": a["ragas"]} for a in p["arms"]]
                return self._send_json(200, {"conversation_id": int(conv_id), "arms": arms, "forced": True})
            return self._send_json(200, {"conversation_id": conv_id, "arms": [], "forced": True})

        if path in {"/v1/chat/rating", "/chat/rating"}:
            return self._send_json(200, {"ok": True})

        # Lab: flujo participante & mutaciones admin
        if path == "/v1/lab/identify":
            return self._send_json(200, st.identify(body))
        if path == "/v1/lab/consent":
            return self._send_json(200, st.accept_consent(body.get("participant_id")))
        if path == "/v1/lab/profile":
            return self._send_json(200, st.save_profile(body))
        if path == "/v1/lab/assign":
            return self._send_json(200, st.assign_block(body.get("participant_id")))
        if path == "/v1/lab/feedback":
            return self._send_json(200, st.save_feedback(body))
        if path in {"/v1/lab/likert", "/v1/lab/compare"}:
            return self._send_json(200, st.bundle())

        if path == "/v1/lab/participants":
            return self._send_json(200, st.invite_participant())
        if path.startswith("/v1/lab/participants/"):
            rest = path.removeprefix("/v1/lab/participants/").split("/")
            if len(rest) == 2:
                return self._send_json(200, st.admin_participant_action(rest[0], rest[1], str(body.get("reason") or "")))

        if path == "/v1/lab/protocol/freeze":
            return self._send_json(200, st.freeze_protocol())
        if path == "/v1/lab/gold":
            return self._send_json(200, st.add_gold(body))
        if path == "/v1/lab/snapshots":
            return self._send_json(200, st.create_snapshot())
        if path == "/v1/lab/security/block":
            ip = str(body.get("ip") or "").strip()
            if ip:
                st.blocked_ips.append({"ip": ip, "reason": str(body.get("reason") or ""), "created_by": "admin", "created_at": iso_ago(), "last_hit_at": None})
            return self._send_json(200, {"blocked": True, "ips": st.blocked_ips})

        return self._send_json(404, {"detail": {"code": "MOCK_NOT_FOUND", "message": f"POST no mockeado: {path}"}})

    def do_PUT(self) -> None:
        path, _ = self._parse()
        body = self._read_json()
        if path == "/v1/lab/protocol":
            return self._send_json(200, self.server.state.update_protocol(body))
        return self._send_json(404, {"detail": {"code": "MOCK_NOT_FOUND", "message": f"PUT no mockeado: {path}"}})

    def do_DELETE(self) -> None:
        path, _ = self._parse()
        st = self.server.state
        if path.startswith("/v1/lab/security/block/"):
            ip = unquote(path.removeprefix("/v1/lab/security/block/"))
            st.blocked_ips = [b for b in st.blocked_ips if b.get("ip") != ip]
            return self._send_json(200, {"unblocked": ip, "ips": st.blocked_ips})
        return self._send_json(404, {"detail": {"code": "MOCK_NOT_FOUND", "message": f"DELETE no mockeado: {path}"}})
