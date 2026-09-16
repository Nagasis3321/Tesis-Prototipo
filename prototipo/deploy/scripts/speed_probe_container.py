#!/usr/bin/env python3
"""Latencia REAL de la API desde DENTRO del contenedor (loopback 127.0.0.1).

Mide wall HTTP del cliente interno y, cuando existe, el desglose S4/S5/S6
(retrieve / reduce / LLM) para categorizar tiempo ocupado vs holgura.

No imprime secretos. Credenciales admin: TESIS_ADMIN_USER / TESIS_ADMIN_PASSWORD.
"""

from __future__ import annotations

import json
import os
import statistics
import time
import urllib.error
import urllib.request
from typing import Any

BASE = os.environ.get("TESIS_PROBE_BASE", "http://127.0.0.1:8000")
OUT = os.environ.get("TESIS_PROBE_OUT", "/app/prototipo/evaluation/speed_probe_local.json")
NONCE = f"probe-{int(time.time())}"

QUESTIONS = [
    "¿Cómo tramito el DNI en RENAPER?",
    "¿Dónde saco el certificado de domicilio?",
    "¿Cómo solicito un certificado de alumno regular?",
    "¿Cuál es el horario de atención de bedelía?",
    "¿Cómo consulto la situación fiscal en ATM con clave fiscal?",
]


def _admin() -> tuple[str, str]:
    user = (os.environ.get("TESIS_ADMIN_USER") or "admin").strip()
    password = (os.environ.get("TESIS_ADMIN_PASSWORD") or "").strip()
    if not password:
        raise SystemExit("Falta TESIS_ADMIN_PASSWORD en el entorno del contenedor")
    return user, password


def http(
    method: str,
    path: str,
    body: dict | None = None,
    token: str | None = None,
    timeout: float = 180.0,
) -> dict[str, Any]:
    url = BASE + path
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    code = 0
    parsed: Any = None
    err = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        code = exc.code
        err = f"HTTPError {code}"
    except Exception as exc:
        raw = ""
        err = type(exc).__name__ + ": " + str(exc)
        parsed = {"error": err}
        return {
            "ok": False,
            "status": code,
            "http_wall_ms": int((time.perf_counter() - t0) * 1000),
            "error": err,
            "body": parsed,
            "bytes": 0,
        }
    wall = int((time.perf_counter() - t0) * 1000)
    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {"raw": raw[:400]}
    return {
        "ok": 200 <= code < 300,
        "status": code,
        "http_wall_ms": wall,
        "error": err,
        "body": parsed,
        "bytes": len(raw.encode("utf-8")) if raw else 0,
    }


def summarize(xs: list[int]) -> dict[str, Any]:
    if not xs:
        return {"n": 0}
    ordered = sorted(xs)
    n = len(ordered)
    p50 = ordered[n // 2]
    return {
        "n": n,
        "min_ms": min(ordered),
        "p50_ms": p50,
        "mean_ms": int(statistics.mean(ordered)),
        "max_ms": max(ordered),
    }


def pick_pid(payload: dict[str, Any]) -> str:
    state = payload.get("state") if isinstance(payload.get("state"), dict) else {}
    pid = str(state.get("current_id") or payload.get("current_id") or "")
    if pid:
        return pid
    people = state.get("participants") or payload.get("participants") or []
    if people and isinstance(people[-1], dict):
        return str(people[-1].get("id") or "")
    return ""


def slim_chat(body: dict[str, Any]) -> dict[str, Any]:
    phases = body.get("phases") or {}
    s4 = phases.get("S4") or {}
    s3 = phases.get("S3") or {}
    return {
        "mode": body.get("mode"),
        "intent": body.get("intent"),
        "prompt_built": body.get("prompt_built"),
        "generate": body.get("generate"),
        "method_id": body.get("method_id"),
        "retrieved": s4.get("retrieved"),
        "s4_status": s4.get("status"),
        "index": s3.get("index"),
        "reply_chars": len(str(body.get("reply") or "")),
        "conversation_id": body.get("conversation_id"),
    }


def slim_choice(body: dict[str, Any]) -> list[dict[str, Any]]:
    arms = []
    for arm in body.get("arms") or []:
        retrieve = int(arm.get("retrieve_ms") or 0)
        reduce = int(arm.get("reduce_ms") or 0)
        llm = int(arm.get("llm_ms") or 0)
        wall = int(arm.get("answer_from_t0_ms") or arm.get("latency_ms") or 0)
        occupied = retrieve + reduce + llm
        arms.append(
            {
                "label": arm.get("label"),
                "technique_id": arm.get("technique_id"),
                "retrieve_ms": retrieve,
                "reduce_ms": reduce,
                "llm_ms": llm,
                "answer_from_t0_ms": wall,
                "latency_ms": arm.get("latency_ms"),
                "tokens_received": arm.get("tokens_received"),
                "tokens_reduced_to": arm.get("tokens_reduced_to"),
                "tokens_cut": arm.get("tokens_cut"),
                "tokens_in": arm.get("tokens_in"),
                "tokens_out": arm.get("tokens_out"),
                "cost_claude_usd": arm.get("cost_claude_usd"),
                "occupied_ms": occupied,
                "pipeline_gap_ms": max(0, wall - occupied),
            }
        )
    return arms


def categorize_compare(http_wall: int, arms: list[dict[str, Any]], cached: bool) -> dict[str, Any]:
    if not arms:
        return {"http_wall_ms": http_wall, "cached": cached}
    retrieve = max(int(a.get("retrieve_ms") or 0) for a in arms)
    reduce_max = max(int(a.get("reduce_ms") or 0) for a in arms)
    llm_max = max(int(a.get("llm_ms") or 0) for a in arms)
    arm_wall_max = max(int(a.get("answer_from_t0_ms") or 0) for a in arms)
    reduce_sum = sum(int(a.get("reduce_ms") or 0) for a in arms)
    llm_sum = sum(int(a.get("llm_ms") or 0) for a in arms)
    # Tres brazos en paralelo: el reloj de pared sigue al más lento, no a la suma.
    parallel_slack = max(0, (reduce_sum + llm_sum) - (reduce_max + llm_max))
    http_overhead = max(0, http_wall - arm_wall_max)
    pipeline_gap = max(0, arm_wall_max - (retrieve + reduce_max + llm_max))
    occupied_cpu = retrieve + reduce_max
    wait_llm = llm_max
    accounted = occupied_cpu + wait_llm + pipeline_gap + http_overhead
    return {
        "cached": cached,
        "http_wall_ms": http_wall,
        "retrieve_ms": retrieve,
        "reduce_max_ms": reduce_max,
        "llm_max_ms": llm_max,
        "arm_wall_max_ms": arm_wall_max,
        "occupied_cpu_ms": occupied_cpu,
        "wait_llm_ms": wait_llm,
        "pipeline_gap_ms": pipeline_gap,
        "http_overhead_ms": http_overhead,
        "parallel_slack_ms": parallel_slack,
        "unaccounted_ms": max(0, http_wall - accounted),
        "shares_pct": {
            "s4_retrieve": round(100.0 * retrieve / http_wall, 1) if http_wall else 0,
            "s5_reduce": round(100.0 * reduce_max / http_wall, 1) if http_wall else 0,
            "s6_llm_wait": round(100.0 * wait_llm / http_wall, 1) if http_wall else 0,
            "pipeline_gap": round(100.0 * pipeline_gap / http_wall, 1) if http_wall else 0,
            "http_overhead": round(100.0 * http_overhead / http_wall, 1) if http_wall else 0,
        },
    }


def main() -> int:
    user, password = _admin()
    report: dict[str, Any] = {
        "meta": {
            "base": BASE,
            "nonce": NONCE,
            "at_unix": int(time.time()),
            "ingress": "docker_exec_loopback",
            "note": "Cliente HTTP corre dentro de ELMISIO-TESIS-API contra 127.0.0.1:8000",
        },
        "runs": [],
    }

    health = http("GET", "/v1/health", timeout=15)
    body = health.get("body") if isinstance(health.get("body"), dict) else {}
    report["health"] = {
        "http_wall_ms": health["http_wall_ms"],
        "status": health["status"],
        "llm": body.get("llm"),
        "db_ok": body.get("db_ok"),
        "redis_ok": body.get("redis_ok"),
        "cache_backend": body.get("cache_backend"),
        "cache_hits": body.get("cache_hits"),
        "cache_misses": body.get("cache_misses"),
        "ragas_engine": body.get("ragas_engine"),
    }

    cheap_specs = [
        ("GET", "/v1/health", None, 15.0, 5),
        ("GET", "/v1/catalog", None, 20.0, 3),
        ("GET", "/v1/knowledge", None, 20.0, 2),
        ("GET", "/v1/runtime", None, 30.0, 2),
    ]
    cheap: dict[str, Any] = {}
    for method, path, payload, timeout, reps in cheap_specs:
        walls = []
        last = None
        for _ in range(reps):
            last = http(method, path, payload, timeout=timeout)
            walls.append(last["http_wall_ms"])
        cheap[path] = {"summary": summarize(walls), "last_status": last["status"] if last else None}
    report["cheap_endpoints"] = cheap

    login_walls = []
    token = None
    for i in range(3):
        hit = http(
            "POST",
            "/v1/auth/login",
            {"username": user, "password": password},
            timeout=20,
        )
        login_walls.append(hit["http_wall_ms"])
        report["runs"].append(
            {
                "name": f"auth.login.{i}",
                "http_wall_ms": hit["http_wall_ms"],
                "status": hit["status"],
                "ok": hit["ok"],
            }
        )
        if hit["ok"] and isinstance(hit["body"], dict):
            token = hit["body"].get("access_token") or token
    report["auth_login"] = summarize(login_walls)
    if not token:
        report["error"] = "login_failed"
        _dump(report)
        print(json.dumps({"error": "login_failed", "status": report["runs"][-1]}, ensure_ascii=False))
        return 1

    me = http("GET", "/v1/auth/me", token=token, timeout=15)
    report["auth_me"] = {"http_wall_ms": me["http_wall_ms"], "status": me["status"], "ok": me["ok"]}

    invited = http("POST", "/v1/lab/participants", {}, token=token, timeout=20)
    pid = pick_pid(invited["body"] if isinstance(invited["body"], dict) else {})
    report["participant"] = {
        "invite_ms": invited["http_wall_ms"],
        "status": invited["status"],
        "id": pid or None,
    }
    if pid:
        consent = http(
            "POST",
            "/v1/lab/consent",
            {"participant_id": pid},
            timeout=20,
        )
        report["participant"]["consent_ms"] = consent["http_wall_ms"]
        report["participant"]["consent_ok"] = consent["ok"]

    # --- Chat simple (sin KB) ---
    simple_walls = []
    for i in range(3):
        hit = http(
            "POST",
            "/v1/chat",
            {
                "message": "hola",
                "history": [],
                "participant_id": pid or None,
            },
            timeout=30,
        )
        simple_walls.append(hit["http_wall_ms"])
        body = hit["body"] if isinstance(hit["body"], dict) else {}
        report["runs"].append(
            {
                "name": f"chat.simple.{i}",
                "http_wall_ms": hit["http_wall_ms"],
                "status": hit["status"],
                "ok": hit["ok"],
                "chat": slim_chat(body) if hit["ok"] else {"error": hit.get("error")},
            }
        )
    report["chat_simple"] = summarize(simple_walls)

    # --- Chat S1–S4 (sin LLM) frío vs caliente ---
    s4_cold = []
    s4_warm = []
    s4_questions: list[str] = []
    for i in range(3):
        q = f"{QUESTIONS[i]} [{NONCE}-s4-{i}]"
        s4_questions.append(q)
        hit = http(
            "POST",
            "/v1/chat",
            {
                "message": q,
                "history": [],
                "generate": False,
                "method_id": "identity",
                "participant_id": pid or None,
            },
            timeout=60,
        )
        s4_cold.append(hit["http_wall_ms"])
        body = hit["body"] if isinstance(hit["body"], dict) else {}
        report["runs"].append(
            {
                "name": f"chat.s4.cold.{i}",
                "question": q,
                "http_wall_ms": hit["http_wall_ms"],
                "status": hit["status"],
                "ok": hit["ok"],
                "chat": slim_chat(body) if hit["ok"] else {"error": hit.get("error"), "body": body if not hit["ok"] else None},
            }
        )
    for i in range(2):
        q = s4_questions[0]
        hit = http(
            "POST",
            "/v1/chat",
            {
                "message": q,
                "history": [],
                "generate": False,
                "method_id": "identity",
                "participant_id": pid or None,
            },
            timeout=60,
        )
        s4_warm.append(hit["http_wall_ms"])
        body = hit["body"] if isinstance(hit["body"], dict) else {}
        report["runs"].append(
            {
                "name": f"chat.s4.warm.{i}",
                "question": q,
                "http_wall_ms": hit["http_wall_ms"],
                "status": hit["status"],
                "ok": hit["ok"],
                "chat": slim_chat(body) if hit["ok"] else {"error": hit.get("error")},
            }
        )
    report["chat_s4_cold"] = summarize(s4_cold)
    report["chat_s4_warm"] = summarize(s4_warm)

    # --- Chat generate=true (S6) ---
    gen_rows = []
    for i, method in enumerate(["identity", "truncate_chars"]):
        q = f"{QUESTIONS[i]} [{NONCE}-gen-{method}]"
        hit = http(
            "POST",
            "/v1/chat",
            {
                "message": q,
                "history": [],
                "generate": True,
                "method_id": method,
                "participant_id": pid or None,
            },
            timeout=120,
        )
        body = hit["body"] if isinstance(hit["body"], dict) else {}
        row = {
            "name": f"chat.generate.{method}",
            "question": q,
            "method_id": method,
            "http_wall_ms": hit["http_wall_ms"],
            "status": hit["status"],
            "ok": hit["ok"],
            "chat": slim_chat(body) if hit["ok"] else {"error": hit.get("error"), "body_keys": list(body)[:12]},
        }
        gen_rows.append(row)
        report["runs"].append(row)
    report["chat_generate"] = gen_rows

    # --- Compare frío / caliente (sin participant_id para no rotar terna de campaña) ---
    techniques = ["identity", "truncate_chars", "pruning"]
    compare_rows = []
    for kind, q in (
        ("cold", f"{QUESTIONS[0]} [{NONCE}-cmp-1]"),
        ("cold", f"{QUESTIONS[1]} [{NONCE}-cmp-2]"),
        ("warm", None),
    ):
        if kind == "warm":
            q = compare_rows[0]["question"] if compare_rows else f"{QUESTIONS[0]} [{NONCE}-cmp-1]"
        hit = http(
            "POST",
            "/v1/compare",
            {
                "message": q,
                "history": [],
                "techniques": techniques,
            },
            timeout=180,
        )
        body = hit["body"] if isinstance(hit["body"], dict) else {}
        cid = body.get("conversation_id") if isinstance(body, dict) else None
        choice = None
        arms: list[dict[str, Any]] = []
        if hit["ok"] and cid is not None and body.get("mode") != "simple":
            choice = http(
                "POST",
                "/v1/compare/choice",
                {"conversation_id": cid, "choice": "A"},
                timeout=30,
            )
            if choice["ok"] and isinstance(choice["body"], dict):
                arms = slim_choice(choice["body"])
        cats = categorize_compare(hit["http_wall_ms"], arms, cached=(kind == "warm"))
        row = {
            "name": f"compare.{kind}.{len(compare_rows)}",
            "kind": kind,
            "question": q,
            "http_wall_ms": hit["http_wall_ms"],
            "status": hit["status"],
            "ok": hit["ok"],
            "mode": body.get("mode") if isinstance(body, dict) else None,
            "technique_count": body.get("technique_count") if isinstance(body, dict) else None,
            "conversation_id": cid,
            "choice_ms": choice["http_wall_ms"] if choice else None,
            "arms": arms,
            "cost": cats,
            "error": None if hit["ok"] else (hit.get("error") or body),
        }
        compare_rows.append(row)
        report["runs"].append(row)
    report["compare"] = compare_rows

    # --- Trazas persistidas (desglose interno del chat) ---
    traces_hit = http(
        "GET",
        f"/v1/lab/traces?participant_id={pid}&limit=50" if pid else "/v1/lab/traces?limit=20",
        token=token,
        timeout=20,
    )
    traces = []
    if traces_hit["ok"] and isinstance(traces_hit["body"], dict):
        for row in traces_hit["body"].get("traces") or []:
            if NONCE not in str(row.get("query") or "") and str(row.get("query") or "") != "hola":
                continue
            retrieve = int(row.get("retrieve_ms") or 0)
            reduce = int(row.get("reduce_ms") or 0)
            llm = int(row.get("llm_ms") or 0)
            wall = int(row.get("answer_from_t0_ms") or row.get("latency_ms") or 0)
            traces.append(
                {
                    "query": row.get("query"),
                    "method_id": row.get("method_id"),
                    "latency_ms": row.get("latency_ms"),
                    "retrieve_ms": retrieve,
                    "reduce_ms": reduce,
                    "llm_ms": llm,
                    "answer_from_t0_ms": wall,
                    "tokens_received": row.get("tokens_received"),
                    "tokens_reduced_to": row.get("tokens_reduced_to"),
                    "tokens_in": row.get("tokens_in"),
                    "tokens_out": row.get("tokens_out"),
                    "occupied_ms": retrieve + reduce + llm,
                    "gap_ms": max(0, wall - (retrieve + reduce + llm)),
                }
            )
    report["traces"] = traces
    report["traces_fetch_ms"] = traces_hit["http_wall_ms"]

    _dump(report)
    print(json.dumps(_public_summary(report), ensure_ascii=False, indent=2))
    return 0


def _public_summary(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "meta": report.get("meta"),
        "health": report.get("health"),
        "cheap_endpoints": report.get("cheap_endpoints"),
        "auth_login": report.get("auth_login"),
        "auth_me": report.get("auth_me"),
        "participant": report.get("participant"),
        "chat_simple": report.get("chat_simple"),
        "chat_s4_cold": report.get("chat_s4_cold"),
        "chat_s4_warm": report.get("chat_s4_warm"),
        "chat_generate": [
            {k: r.get(k) for k in ("name", "method_id", "http_wall_ms", "status", "ok", "chat")}
            for r in report.get("chat_generate") or []
        ],
        "compare": [
            {
                "name": r.get("name"),
                "kind": r.get("kind"),
                "http_wall_ms": r.get("http_wall_ms"),
                "status": r.get("status"),
                "ok": r.get("ok"),
                "mode": r.get("mode"),
                "cost": r.get("cost"),
                "arms": r.get("arms"),
                "error": r.get("error"),
            }
            for r in report.get("compare") or []
        ],
        "traces": report.get("traces"),
    }


def _dump(report: dict[str, Any]) -> None:
    try:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


if __name__ == "__main__":
    raise SystemExit(main())
