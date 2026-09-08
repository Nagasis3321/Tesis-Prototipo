#!/usr/bin/env python3
"""Campaña V1: 3 testers × 5 preguntas + verificación de persistencia Postgres.

Uso (stack Docker arriba, desde la raíz del repo):

  py -3 prototipo/deploy/scripts/orquestador_v1_campaign.py
  py -3 prototipo/deploy/scripts/orquestador_v1_campaign.py --base http://localhost:8000

Credenciales admin: TESIS_ADMIN_USER / TESIS_ADMIN_PASSWORD (env o prototipo/.env).
No imprime secretos.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = ROOT / "prototipo" / ".env"
COMPOSE = ROOT / "prototipo" / "deploy" / "docker-compose.yml"

QUESTIONS = [
    "¿Cuándo abren las inscripciones a materias?",
    "¿Cómo solicito un certificado de alumno regular?",
    "¿Dónde consulto el calendario académico?",
    "¿Qué documentación necesito para reinscripción?",
    "¿Cómo tramito el título o constancia de egreso?",
    "¿Cuál es el horario de atención de bedelía?",
    "¿Cómo pido equivalencias de materias?",
    "¿Dónde veo las correlatividades de mi carrera?",
    "¿Cómo me anoto a un final?",
    "¿Qué hago si perdí el plazo de inscripción?",
    "¿Cómo solicito una constancia de materias aprobadas?",
    "¿Hay turnos para trámites de alumnos?",
    "¿Cómo actualizo mis datos personales en el sistema?",
    "¿Dónde consulto aranceles o cuotas?",
    "¿Cómo presento un reclamo por una nota?",
]


def _load_dotenv() -> None:
    if not ENV_FILE.is_file():
        return
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _http(method: str, url: str, body: dict | None = None, token: str | None = None) -> tuple[int, dict | list | str]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw = resp.read().decode("utf-8")
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        code = exc.code
    try:
        parsed: dict | list | str = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = raw
    return code, parsed


def _docker(*args: str) -> str:
    exe = os.environ.get("DOCKER_BIN") or "docker"
    cmd = [exe, *args]
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
    except FileNotFoundError:
        exe = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
        cmd = [exe, *args]
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
    return out


def _sql_counts() -> dict[str, int]:
    sql = (
        "SELECT 'lab_participants' AS t, COUNT(*)::int FROM lab_participants "
        "UNION ALL SELECT 'lab_traces', COUNT(*)::int FROM lab_traces "
        "UNION ALL SELECT 'lab_audit_log', COUNT(*)::int FROM lab_audit_log "
        "UNION ALL SELECT 'lab_compare_runs', COUNT(*)::int FROM lab_compare_runs "
        "ORDER BY 1;"
    )
    out = _docker(
        "exec",
        "deploy-postgres-1",
        "psql",
        "-U",
        "tesis",
        "-d",
        "tesis_lab",
        "-At",
        "-F",
        ",",
        "-c",
        sql,
    )
    counts: dict[str, int] = {}
    for line in out.strip().splitlines():
        if "," not in line:
            continue
        name, n = line.split(",", 1)
        counts[name] = int(n)
    return counts


def _wait_health(base: str, tries: int = 40) -> None:
    for i in range(tries):
        try:
            code, body = _http("GET", f"{base}/v1/health")
            if code == 200 and isinstance(body, dict) and body.get("ok"):
                return
        except Exception:
            pass
        time.sleep(3)
    raise RuntimeError("API health no respondió a tiempo tras el restart")


def main() -> int:
    p = argparse.ArgumentParser(description="Campaña orquestador V1 (15 preguntas)")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", "http://localhost:8000"))
    p.add_argument("--skip-restart", action="store_true")
    args = p.parse_args()
    base = args.base.rstrip("/")

    _load_dotenv()
    user = (os.environ.get("TESIS_ADMIN_USER") or "admin").strip()
    password = (os.environ.get("TESIS_ADMIN_PASSWORD") or "").strip()
    if not password:
        print("FAIL: falta TESIS_ADMIN_PASSWORD (env o prototipo/.env)", file=sys.stderr)
        return 2

    print("=== Orquestador V1 — campaña 3×5 ===")
    code, health = _http("GET", f"{base}/v1/health")
    db_ok = health.get("db_ok") if isinstance(health, dict) else None
    print(f"health {code}: ok={isinstance(health, dict) and health.get('ok')} db_ok={db_ok}")
    if code != 200:
        print("FAIL: API no healthy")
        return 1

    before = _sql_counts()
    print(f"SQL antes: {before}")

    code, tokens = _http("POST", f"{base}/v1/auth/login", {"username": user, "password": password})
    if code != 200 or not isinstance(tokens, dict) or not tokens.get("access_token"):
        print(f"FAIL: login admin HTTP {code}")
        return 1
    token = str(tokens["access_token"])
    print("login admin: OK")

    rows: list[dict] = []
    q_idx = 0
    for t_i in range(3):
        code, invited = _http("POST", f"{base}/v1/lab/participants", {}, token=token)
        if code != 200 or not isinstance(invited, dict):
            print(f"FAIL: invite tester {t_i+1} HTTP {code} {invited!r}")
            return 1
        state = invited.get("state") or {}
        pid = state.get("current_id")
        if not pid and isinstance(invited.get("participant"), dict):
            pid = invited["participant"].get("id")
        if not pid:
            parts = (state.get("participants") or []) if isinstance(state, dict) else []
            if parts:
                pid = parts[-1].get("id")
        if not pid:
            print(f"FAIL: no participant_id en invite: {json.dumps(invited)[:400]}")
            return 1

        steps = [
            ("/v1/lab/consent", {"participant_id": pid}),
            (
                "/v1/lab/profile",
                {
                    "participant_id": pid,
                    "first_name": f"Tester{t_i+1}",
                    "last_name": "V1",
                    "dni": f"400000{t_i+1:02d}",
                    "role": "Estudiante",
                    "age_range": "18-24",
                    "device": "desktop",
                },
            ),
            ("/v1/lab/assign", {"participant_id": pid}),
        ]
        assigned: dict | list | str = {}
        for path, body in steps:
            c, resp = _http("POST", f"{base}{path}", body)
            if c >= 400:
                c, resp = _http("POST", f"{base}{path}", body, token=token)
            if c >= 400:
                print(f"FAIL: {path} HTTP {c} {resp!r}")
                return 1
            if path.endswith("/assign"):
                assigned = resp

        method = "identity"
        if isinstance(assigned, dict):
            parts = (assigned.get("state") or {}).get("participants") or []
            for pobj in parts:
                if pobj.get("id") == pid and (pobj.get("assigned") or {}).get("method_ids"):
                    method = pobj["assigned"]["method_ids"][0]
                    break

        print(f"tester {t_i+1} id={pid} method={method}")

        for _ in range(5):
            question = QUESTIONS[q_idx]
            q_idx += 1
            c, chat = _http(
                "POST",
                f"{base}/v1/chat",
                {
                    "message": question,
                    "history": [],
                    "method_id": method,
                    "participant_id": pid,
                },
            )
            ok = c == 200
            trace_id = None
            if isinstance(chat, dict):
                trace_id = chat.get("trace_id") or chat.get("id") or (chat.get("trace") or {}).get("id")
            c2, _likert = _http(
                "POST",
                f"{base}/v1/lab/likert",
                {
                    "participant_id": pid,
                    "utilidad": 4,
                    "claridad": 4,
                    "completitud": 3,
                    "confianza": 4,
                    "overall": 4,
                },
            )
            rows.append(
                {
                    "tester": t_i + 1,
                    "participant_id": pid,
                    "question": question,
                    "chat_status": c,
                    "likert_status": c2,
                    "trace_id": trace_id,
                    "ok": ok and c2 < 400,
                }
            )
            print(f"  Q{q_idx:02d} chat={c} likert={c2} ok={ok and c2 < 400}")

    after = _sql_counts()
    print(f"SQL después: {after}")

    delta_traces = after.get("lab_traces", 0) - before.get("lab_traces", 0)
    delta_parts = after.get("lab_participants", 0) - before.get("lab_participants", 0)
    chat_ok = sum(1 for r in rows if r["chat_status"] == 200)
    print(f"chats_ok={chat_ok}/15 delta_traces={delta_traces} delta_participants={delta_parts}")

    post_restart = dict(after)
    if not args.skip_restart:
        print("Reiniciando deploy-api-1 ...")
        _docker("restart", "deploy-api-1")
        _wait_health(base)
        post_restart = _sql_counts()
        print(f"SQL post-restart API: {post_restart}")

    persist_ok = (
        post_restart.get("lab_traces", 0) >= after.get("lab_traces", 0)
        and post_restart.get("lab_participants", 0) >= after.get("lab_participants", 0)
        and delta_traces >= 15
        and chat_ok == 15
        and delta_parts >= 3
    )

    report = {
        "verdict": "PASS" if persist_ok else "FAIL",
        "before": before,
        "after": after,
        "post_restart": post_restart,
        "chats_ok": chat_ok,
        "delta_traces": delta_traces,
        "delta_participants": delta_parts,
        "rows": rows,
    }
    out_path = ROOT / "prototipo" / "deploy" / "scripts" / "orquestador_v1_last_report.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"reporte: {out_path}")
    print(f"VEREDICTO: {report['verdict']}")
    return 0 if persist_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
