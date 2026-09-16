#!/usr/bin/env python3
"""Segunda tanda: preguntas de trámite claras con índice ya caliente."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
OUT = "/app/prototipo/evaluation/speed_probe_questions_warm.json"
NONCE = f"qprobe2-{int(time.time())}"
TECHS = ["identity", "truncate_chars", "pruning"]
QUESTIONS = [
    "Como tramito el DNI en RENAPER paso a paso?",
    "Donde saco el certificado de domicilio en la municipalidad?",
    "Como solicito certificado de alumno regular en la facultad?",
    "Cual es el horario de atencion de bedelia para tramites?",
    "Como consulto situacion fiscal en ATM con clave fiscal?",
]


def http(method: str, path: str, body: dict | None = None, timeout: float = 180.0):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode(errors="replace")
        code = exc.code
    wall = int((time.perf_counter() - t0) * 1000)
    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {}
    return wall, code, parsed


def main() -> int:
    rows = []
    for i, qbase in enumerate(QUESTIONS):
        q = f"{qbase} [{NONCE}-{i}]"
        wall, code, body = http(
            "POST",
            "/v1/compare",
            {"message": q, "history": [], "techniques": TECHS},
        )
        cid = body.get("conversation_id")
        arms = []
        if code == 200 and cid is not None and body.get("mode") != "simple":
            _, ccode, cbody = http(
                "POST",
                "/v1/compare/choice",
                {"conversation_id": cid, "choice": "A"},
                timeout=30,
            )
            if ccode == 200:
                for arm in cbody.get("arms") or []:
                    retrieve = int(arm.get("retrieve_ms") or 0)
                    reduce = int(arm.get("reduce_ms") or 0)
                    llm = int(arm.get("llm_ms") or 0)
                    awall = int(arm.get("answer_from_t0_ms") or arm.get("latency_ms") or 0)
                    arms.append(
                        {
                            "technique": arm.get("technique_id"),
                            "wall_ms": awall,
                            "retrieve_ms": retrieve,
                            "reduce_ms": reduce,
                            "llm_ms": llm,
                            "tokens_received": arm.get("tokens_received"),
                            "tokens_reduced_to": arm.get("tokens_reduced_to"),
                        }
                    )
        llm_max = max((a["llm_ms"] for a in arms), default=0)
        retrieve = max((a["retrieve_ms"] for a in arms), default=0)
        reduce_max = max((a["reduce_ms"] for a in arms), default=0)
        arm_wall_max = max((a["wall_ms"] for a in arms), default=0)
        row = {
            "i": i + 1,
            "question": qbase,
            "wait_ms": wall,
            "status": code,
            "mode": body.get("mode"),
            "n_answers": len(body.get("answers") or []),
            "retrieve_ms": retrieve,
            "reduce_max_ms": reduce_max,
            "llm_max_ms": llm_max,
            "llm_pct": round(100.0 * llm_max / wall, 1) if wall else 0,
            "overhead_ms": max(0, wall - arm_wall_max),
            "arms": arms,
        }
        rows.append(row)
        print(
            f"Q{i + 1}: mode={row['mode']} wait={wall}ms llm={llm_max} retrieve={retrieve}",
            flush=True,
        )

    ctx = [r for r in rows if r["mode"] == "context"]
    waits = [r["wait_ms"] for r in ctx]
    out = {
        "batch": "warm_after_cold",
        "nonce": NONCE,
        "summary": {
            "n_context": len(ctx),
            "min_ms": min(waits) if waits else None,
            "p50_ms": sorted(waits)[len(waits) // 2] if waits else None,
            "mean_ms": int(sum(waits) / len(waits)) if waits else None,
            "max_ms": max(waits) if waits else None,
            "mean_llm_pct": (
                round(sum(r["llm_pct"] for r in ctx) / len(ctx), 1) if ctx else None
            ),
        },
        "questions": rows,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"summary": out["summary"], "per_q": [
        {k: r[k] for k in ("i", "question", "wait_ms", "llm_max_ms", "llm_pct", "retrieve_ms", "reduce_max_ms", "overhead_ms")}
        for r in rows
    ]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
