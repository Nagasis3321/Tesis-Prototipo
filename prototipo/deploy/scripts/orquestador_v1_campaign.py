#!/usr/bin/env python3
"""Campaña V1: 5 testers × 5 preguntas + verificación de persistencia Postgres.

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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from prototipo.lab.seed import GOLD  # noqa: E402

QUESTIONS = [str(item["prompt"]) for item in GOLD]

_POSTGRES_CANDIDATES = ("ELMISIO-TESIS-DB", "tesis-postgres")
_API_CANDIDATES = ("ELMISIO-TESIS-API", "tesis-api")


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


def _container(service: str) -> str:
    names = _POSTGRES_CANDIDATES if service == "postgres" else _API_CANDIDATES
    for name in names:
        try:
            status = _docker("inspect", "-f", "{{.State.Running}}", name).strip().lower()
        except subprocess.CalledProcessError:
            continue
        if status == "true":
            return name
    cid = _docker("compose", "-f", str(COMPOSE), "ps", "-q", service).strip()
    if cid:
        return cid.splitlines()[0]
    raise RuntimeError(f"No hay contenedor en ejecución para {service}")


def _sql_counts() -> dict[str, int]:
    sql = (
        "SELECT 'lab_participants' AS t, COUNT(*)::int FROM lab_participants "
        "UNION ALL SELECT 'lab_traces', COUNT(*)::int FROM lab_traces "
        "UNION ALL SELECT 'lab_audit_log', COUNT(*)::int FROM lab_audit_log "
        "UNION ALL SELECT 'lab_compare_runs', COUNT(*)::int FROM lab_compare_runs "
        "UNION ALL SELECT 'lab_feedback', COUNT(*)::int FROM lab_feedback "
        "ORDER BY 1;"
    )
    out = _docker(
        "exec",
        _container("postgres"),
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


def _unique_pairs(pids: list[str]) -> int:
    if not pids:
        return 0
    quoted = ",".join("'" + pid.replace("'", "''") + "'" for pid in pids)
    sql = (
        "SELECT COUNT(*)::int FROM ("
        "SELECT DISTINCT participant_id, query FROM lab_traces "
        f"WHERE participant_id IN ({quoted})"
        ") s;"
    )
    out = _docker(
        "exec",
        _container("postgres"),
        "psql",
        "-U",
        "tesis",
        "-d",
        "tesis_lab",
        "-At",
        "-c",
        sql,
    )
    return int(out.strip().splitlines()[-1])


def main() -> int:
    p = argparse.ArgumentParser(description="Campaña orquestador 1.2 (testers × gold)")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", "http://localhost:8000"))
    p.add_argument("--skip-restart", action="store_true")
    p.add_argument("--testers", type=int, default=5)
    p.add_argument("--questions", type=int, default=5)
    args = p.parse_args()
    base = args.base.rstrip("/")
    n_testers = max(1, args.testers)
    n_q = max(1, min(args.questions, len(QUESTIONS)))
    expected = n_testers * n_q

    _load_dotenv()
    user = (os.environ.get("TESIS_ADMIN_USER") or "admin").strip()
    password = (os.environ.get("TESIS_ADMIN_PASSWORD") or "").strip()
    if not password:
        print("FAIL: falta TESIS_ADMIN_PASSWORD (env o prototipo/.env)", file=sys.stderr)
        return 2

    print(f"=== Orquestador 1.2 — campaña {n_testers}×{n_q} gold ===")
    code, health = _http("GET", f"{base}/v1/health")
    db_ok = health.get("db_ok") if isinstance(health, dict) else None
    release = health.get("release") if isinstance(health, dict) else None
    print(f"health {code}: ok={isinstance(health, dict) and health.get('ok')} db_ok={db_ok} release={release}")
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
    pids: list[str] = []
    for t_i in range(n_testers):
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
        pids.append(str(pid))

        steps = [
            ("/v1/lab/consent", {"participant_id": pid}),
            (
                "/v1/lab/profile",
                {
                    "participant_id": pid,
                    "first_name": f"Tester{t_i+1}",
                    "last_name": "V12",
                    "dni": f"410000{t_i+1:02d}",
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
                    method = "identity"
                    break

        print(f"tester {t_i+1} id={pid} method={method}")

        for q_i in range(n_q):
            question = QUESTIONS[(t_i * n_q + q_i) % len(QUESTIONS)]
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
            mode = chat.get("mode") if isinstance(chat, dict) else None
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
                    "query": question,
                },
            )
            rows.append(
                {
                    "tester": t_i + 1,
                    "participant_id": pid,
                    "question": question,
                    "chat_status": c,
                    "likert_status": c2,
                    "mode": mode,
                    "ok": ok and c2 < 400 and mode != "simple",
                }
            )
            print(f"  T{t_i+1}Q{q_i+1} chat={c} mode={mode} likert={c2} ok={ok and c2 < 400}")

    after = _sql_counts()
    print(f"SQL después: {after}")

    delta_traces = after.get("lab_traces", 0) - before.get("lab_traces", 0)
    delta_parts = after.get("lab_participants", 0) - before.get("lab_participants", 0)
    chat_ok = sum(1 for r in rows if r["chat_status"] == 200 and r.get("mode") != "simple")
    unique_pairs = _unique_pairs(pids)
    print(
        f"chats_ok={chat_ok}/{expected} unique_pairs={unique_pairs} "
        f"delta_traces={delta_traces} delta_participants={delta_parts}"
    )

    post_restart = dict(after)
    if not args.skip_restart:
        api_name = _container("api")
        print(f"Reiniciando {api_name} ...")
        _docker("restart", api_name)
        _wait_health(base)
        post_restart = _sql_counts()
        print(f"SQL post-restart API: {post_restart}")

    persist_ok = (
        post_restart.get("lab_traces", 0) >= after.get("lab_traces", 0)
        and post_restart.get("lab_participants", 0) >= after.get("lab_participants", 0)
        and delta_traces == expected
        and chat_ok == expected
        and unique_pairs >= expected
        and delta_parts >= n_testers
        and all(r["ok"] for r in rows)
    )

    report = {
        "verdict": "PASS" if persist_ok else "FAIL",
        "before": before,
        "after": after,
        "post_restart": post_restart,
        "chats_ok": chat_ok,
        "expected": expected,
        "unique_pairs": unique_pairs,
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
