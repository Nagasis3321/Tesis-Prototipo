#!/usr/bin/env python3
"""Latencia REAL de producción (tesis.ibstudiosoluciones.cloud).

Mide lo que espera el tester en /participante/chat: POST /api/v1/compare
hasta A/B/C, más desglose S4/S5/S6 vía /compare/choice.
No imprime secretos ni textos largos de respuesta.
"""

from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.request
from typing import Any

BASE = "https://tesis.ibstudiosoluciones.cloud/api/v1"
OUT = "prototipo/evaluation/speed_probe_prod.json"
NONCE = f"prodprobe-{int(time.time())}"
LIGHT = ["identity", "truncate_chars", "pruning"]
CAMPAIGN = ["identity", "llmlingua2", "pruning"]
HEAVY = ["rerank_then_llmlingua2", "llmlingua2", "rerank_then_summarization"]


def http(method: str, path: str, body: dict | None = None, timeout: float = 180.0) -> dict[str, Any]:
    url = BASE + path
    data = None
    headers = {"Accept": "application/json", "User-Agent": "tesis-speed-probe/1.0"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    code = 0
    raw = ""
    err = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        code = exc.code
        err = f"HTTPError {code}"
    except Exception as exc:
        err = type(exc).__name__ + ": " + str(exc)
        return {
            "ok": False,
            "status": code,
            "http_wall_ms": int((time.perf_counter() - t0) * 1000),
            "error": err,
            "body": {},
        }
    wall = int((time.perf_counter() - t0) * 1000)
    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {"raw": raw[:300]}
    return {
        "ok": 200 <= code < 300,
        "status": code,
        "http_wall_ms": wall,
        "error": err,
        "body": parsed if isinstance(parsed, dict) else {"value": parsed},
    }


def summarize(xs: list[int]) -> dict[str, Any]:
    if not xs:
        return {"n": 0}
    ordered = sorted(xs)
    n = len(ordered)
    return {
        "n": n,
        "min_ms": min(ordered),
        "p50_ms": ordered[n // 2],
        "mean_ms": int(statistics.mean(ordered)),
        "max_ms": max(ordered),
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
                "tokens_received": arm.get("tokens_received"),
                "tokens_reduced_to": arm.get("tokens_reduced_to"),
                "tokens_in": arm.get("tokens_in"),
                "tokens_out": arm.get("tokens_out"),
                "cost_claude_usd": arm.get("cost_claude_usd"),
                "occupied_ms": occupied,
                "pipeline_gap_ms": max(0, wall - occupied),
            }
        )
    return arms


def categorize(http_wall: int, arms: list[dict[str, Any]], cached: bool) -> dict[str, Any]:
    if not arms:
        return {"http_wall_ms": http_wall, "cached": cached}
    retrieve = max(int(a.get("retrieve_ms") or 0) for a in arms)
    reduce_max = max(int(a.get("reduce_ms") or 0) for a in arms)
    llm_max = max(int(a.get("llm_ms") or 0) for a in arms)
    arm_wall_max = max(int(a.get("answer_from_t0_ms") or 0) for a in arms)
    http_overhead = max(0, http_wall - arm_wall_max)
    pipeline_gap = max(0, arm_wall_max - (retrieve + reduce_max + llm_max))
    return {
        "cached": cached,
        "http_wall_ms": http_wall,
        "retrieve_ms": retrieve,
        "reduce_max_ms": reduce_max,
        "llm_max_ms": llm_max,
        "arm_wall_max_ms": arm_wall_max,
        "occupied_cpu_ms": retrieve + reduce_max,
        "wait_llm_ms": llm_max,
        "pipeline_gap_ms": pipeline_gap,
        "http_overhead_ms": http_overhead,
        "shares_pct": {
            "s4_retrieve": round(100.0 * retrieve / http_wall, 1) if http_wall else 0,
            "s5_reduce": round(100.0 * reduce_max / http_wall, 1) if http_wall else 0,
            "s6_llm_wait": round(100.0 * llm_max / http_wall, 1) if http_wall else 0,
            "http_overhead": round(100.0 * http_overhead / http_wall, 1) if http_wall else 0,
        },
        "verdict": (
            "cache_hit"
            if cached and http_wall < 800
            else "llm_bound"
            if llm_max >= retrieve and llm_max >= reduce_max and llm_max > 1500
            else "retrieve_bound"
            if retrieve >= llm_max and retrieve >= reduce_max and retrieve > 1500
            else "s5_bound"
            if reduce_max >= llm_max and reduce_max >= retrieve and reduce_max > 1500
            else "mixed"
        ),
    }


def compare_once(name: str, question: str, techniques: list[str], cached_expected: bool) -> dict[str, Any]:
    print(f"-> {name}: {question[:70]} | {techniques}", flush=True)
    hit = http(
        "POST",
        "/compare",
        {"message": question, "history": [], "techniques": techniques},
        timeout=240,
    )
    body = hit.get("body") or {}
    cid = body.get("conversation_id")
    answers = body.get("answers") or []
    arms: list[dict[str, Any]] = []
    choice_ms = None
    if hit["ok"] and cid is not None and body.get("mode") != "simple":
        choice = http("POST", "/compare/choice", {"conversation_id": cid, "choice": "A"}, timeout=30)
        choice_ms = choice["http_wall_ms"]
        if choice["ok"]:
            arms = slim_choice(choice.get("body") or {})
    cats = categorize(hit["http_wall_ms"], arms, cached_expected)
    row = {
        "name": name,
        "question": question,
        "techniques": techniques,
        "status": hit["status"],
        "ok": hit["ok"],
        "mode": body.get("mode"),
        "n_answers": len(answers),
        "answer_chars": [len(str(a.get("answer") or "")) for a in answers if isinstance(a, dict)],
        "http_wall_ms": hit["http_wall_ms"],
        "choice_ms": choice_ms,
        "arms": arms,
        "cost": cats,
        "error": hit.get("error"),
    }
    print(
        json.dumps(
            {
                "name": name,
                "status": hit["status"],
                "wait_s": round(hit["http_wall_ms"] / 1000, 2),
                "verdict": cats.get("verdict"),
                "retrieve_ms": cats.get("retrieve_ms"),
                "reduce_max_ms": cats.get("reduce_max_ms"),
                "llm_max_ms": cats.get("llm_max_ms"),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return row


def main() -> int:
    report: dict[str, Any] = {
        "meta": {
            "base": BASE,
            "nonce": NONCE,
            "at_unix": int(time.time()),
            "ingress": "public_https",
            "page": "https://tesis.ibstudiosoluciones.cloud/participante/chat",
        },
        "cheap": {},
        "runs": [],
    }

    health = http("GET", "/health", timeout=20)
    body = health.get("body") or {}
    report["health"] = {
        "http_wall_ms": health["http_wall_ms"],
        "status": health["status"],
        "llm": body.get("llm"),
        "release": body.get("release"),
        "db_ok": body.get("db_ok"),
        "redis_ok": body.get("redis_ok"),
        "cache_backend": body.get("cache_backend"),
        "cache_hits": body.get("cache_hits"),
        "cache_misses": body.get("cache_misses"),
        "cache_hit_rate": body.get("cache_hit_rate"),
        "ragas_engine": body.get("ragas_engine"),
    }
    print("health", json.dumps(report["health"], ensure_ascii=False), flush=True)

    for path, timeout, reps in (
        ("/health", 15.0, 5),
        ("/catalog", 20.0, 3),
        ("/knowledge", 30.0, 2),
        ("/runtime", 60.0, 1),
    ):
        walls = []
        last = None
        for _ in range(reps):
            last = http("GET", path, timeout=timeout)
            walls.append(last["http_wall_ms"])
        extra: dict[str, Any] = {"summary": summarize(walls), "last_status": last["status"] if last else None}
        if path == "/runtime" and last and isinstance(last.get("body"), dict):
            rt = last["body"]
            extra["runtime_keys"] = list(rt)[:16]
            extra["llm"] = rt.get("llm") or rt.get("model")
        report["cheap"][path] = extra
        print(path, extra["summary"], "status", extra["last_status"], flush=True)

    simple = http("POST", "/chat", {"message": "hola", "history": []}, timeout=30)
    sbody = simple.get("body") or {}
    report["chat_simple"] = {
        "http_wall_ms": simple["http_wall_ms"],
        "status": simple["status"],
        "mode": sbody.get("mode"),
        "intent": sbody.get("intent"),
        "reply_chars": len(str(sbody.get("reply") or "")),
    }
    print("chat.simple", report["chat_simple"], flush=True)

    s4q = f"¿Cómo tramito el DNI en RENAPER? [{NONCE}-s4]"
    s4 = http(
        "POST",
        "/chat",
        {"message": s4q, "history": [], "generate": False, "method_id": "identity"},
        timeout=90,
    )
    s4b = s4.get("body") or {}
    phases = s4b.get("phases") or {}
    s4phase = phases.get("S4") or {}
    report["chat_s4"] = {
        "http_wall_ms": s4["http_wall_ms"],
        "status": s4["status"],
        "mode": s4b.get("mode"),
        "retrieved": s4phase.get("retrieved"),
        "s4_status": s4phase.get("status"),
        "index": (phases.get("S3") or {}).get("index"),
        "reply_chars": len(str(s4b.get("reply") or "")),
    }
    print("chat.s4", report["chat_s4"], flush=True)

    q1 = f"¿Cómo tramito el DNI en RENAPER? [{NONCE}-cmp-1]"
    q2 = f"¿Dónde saco el certificado de domicilio? [{NONCE}-cmp-2]"
    q3 = "¿Cómo solicito un certificado de alumno regular?"
    q4 = f"¿Cuál es el horario de atención de bedelía? [{NONCE}-cmp-heavy]"

    report["runs"].append(compare_once("compare.light.cold", q1, LIGHT, False))
    report["runs"].append(compare_once("compare.light.warm_cache", q1, LIGHT, True))
    report["runs"].append(compare_once("compare.light.cold2", q2, LIGHT, False))
    report["runs"].append(compare_once("compare.light.maybe_cached_real", q3, LIGHT, False))
    report["runs"].append(compare_once("compare.campaign.llmlingua2", q4, CAMPAIGN, False))
    report["runs"].append(compare_once("compare.heavy.rerank", f"{q2} extra", HEAVY, False))

    waits = [r["http_wall_ms"] for r in report["runs"] if r.get("ok") and r.get("mode") == "context"]
    report["compare_summary"] = summarize(waits)
    verdicts = [((r.get("cost") or {}).get("verdict")) for r in report["runs"]]
    report["verdicts"] = verdicts

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print("WROTE", OUT, flush=True)
    print(json.dumps({"health": report["health"], "cheap": report["cheap"], "chat_simple": report["chat_simple"], "chat_s4": report["chat_s4"], "compare_summary": report["compare_summary"], "verdicts": verdicts, "runs": [{"name": r["name"], "wait_ms": r["http_wall_ms"], "ok": r["ok"], "cost": r.get("cost")} for r in report["runs"]]}, ensure_ascii=False, indent=2), flush=True)
    return 0 if all(r.get("ok") for r in report["runs"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
