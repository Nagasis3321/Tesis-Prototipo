"""Tiempos cold (pregunta nueva = miss Redis) por tecnica, 1 brazo por compare.

Evita T2 triple que OOM en Docker Desktop con poca RAM.
"""
from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
RUN = str(int(time.time()))
TECHS = [
    "identity",
    "truncate_chars",
    "llmlingua2",
    "pruning",
    "rerank_then_llmlingua2",
    "rerank_then_summarization",
]
QUESTIONS = [
    ("G01", "Como tramito el DNI en RENAPER?"),
    ("G02", "Que es el boleto estudiantil provincial?"),
    ("G07", "Cual es el horario de la oficina comercial de EMSA en Posadas?"),
    ("G09", "Que tramites relacionados con el DNI se pueden realizar?"),
]


def http(method: str, path: str, body: dict | None = None, timeout: float = 420.0):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode()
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
    except Exception as exc:
        return int((time.perf_counter() - t0) * 1000), 0, {"error": str(exc)}
    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {"raw": raw[:500]}
    return int((time.perf_counter() - t0) * 1000), code, parsed


def wait_ready(timeout_s: float = 240.0) -> bool:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        _, code, body = http("GET", "/v1/health", timeout=12)
        if isinstance(body, dict) and code == 200 and body.get("ok"):
            w = body.get("warmup") if isinstance(body.get("warmup"), dict) else {}
            if w.get("stack") in {"ready", "skipped"} and w.get("models") in {
                "ready",
                "skipped",
            }:
                return True
        time.sleep(3)
    return False


def arm_metrics(body: dict) -> dict:
    answers = body.get("answers") or []
    if not answers:
        return {}
    a0 = answers[0] if isinstance(answers[0], dict) else {}
    # Prefer metrics from choice if present later; answers may be slim.
    return {
        "technique_id": a0.get("technique_id") or a0.get("id"),
        "retrieve_ms": a0.get("retrieve_ms"),
        "reduce_ms": a0.get("reduce_ms"),
        "llm_ms": a0.get("llm_ms") or a0.get("latency_ms"),
        "answer_from_t0_ms": a0.get("answer_from_t0_ms") or a0.get("latency_ms"),
    }


def enrich_via_choice(cid, fallback: dict) -> dict:
    if cid is None:
        return fallback
    _, code, body = http(
        "POST",
        "/v1/compare/choice",
        {"conversation_id": cid, "choice": "A"},
        timeout=60,
    )
    if code != 200:
        return fallback
    arms = body.get("arms") or []
    if not arms:
        return fallback
    a = arms[0]
    return {
        "technique_id": a.get("technique_id") or fallback.get("technique_id"),
        "retrieve_ms": a.get("retrieve_ms"),
        "reduce_ms": a.get("reduce_ms"),
        "llm_ms": a.get("llm_ms"),
        "answer_from_t0_ms": a.get("answer_from_t0_ms") or a.get("latency_ms"),
        "tokens_received": a.get("tokens_received"),
        "tokens_reduced_to": a.get("tokens_reduced_to"),
    }


def mean(vals: list) -> float | None:
    nums = [float(v) for v in vals if v is not None]
    if not nums:
        return None
    return round(statistics.mean(nums), 1)


def main() -> int:
    print(f"cold latency run={RUN} (preguntas NUEVAS, 1 tecnica/compare, sin RAGAS)", flush=True)
    if not wait_ready():
        print("API no lista")
        return 2

    rows = []
    print(
        f"{'q':4s} {'tech':32s} {'wall_s':7s} {'recv':6s} {'red_ms':8s} {'llm_ms':8s} {'ans_ms':8s}",
        flush=True,
    )
    print("-" * 90, flush=True)

    for qid, prompt in QUESTIONS:
        for tech in TECHS:
            msg = f"{prompt} [cold-{RUN}-{qid}-{tech}]"
            wall, code, body = http(
                "POST",
                "/v1/compare",
                {"message": msg, "history": [], "techniques": [tech]},
                timeout=420,
            )
            m = arm_metrics(body)
            if code == 200:
                m = enrich_via_choice(body.get("conversation_id"), m)
            else:
                print(
                    f"{qid:4s} {tech:32s} FAIL {body.get('error') or body.get('detail') or code}",
                    flush=True,
                )
                # breve pausa si API se cayo
                wait_ready(120)
                continue

            row = {
                "qid": qid,
                "tech": tech,
                "wall_ms": wall,
                **m,
            }
            rows.append(row)
            print(
                f"{qid:4s} {tech:32s} {wall/1000:6.2f}  "
                f"{str(m.get('retrieve_ms') or '—'):>6} "
                f"{str(m.get('reduce_ms') or '—'):>8} "
                f"{str(m.get('llm_ms') or '—'):>8} "
                f"{str(m.get('answer_from_t0_ms') or '—'):>8}",
                flush=True,
            )
            time.sleep(0.5)

    print()
    print("RESUMEN por tecnica (media de 4 preguntas, cold Redis-miss)")
    print(f"{'tecnica':32s} n  wall_s  recv  reduce_ms  llm_ms  ans_ms")
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["tech"], []).append(r)
    summary = {}
    for tech in TECHS:
        rs = by.get(tech) or []
        s = {
            "n": len(rs),
            "wall_s": round(mean([r["wall_ms"] for r in rs]) / 1000, 2) if rs else None,
            "retrieve_ms": mean([r.get("retrieve_ms") for r in rs]),
            "reduce_ms": mean([r.get("reduce_ms") for r in rs]),
            "llm_ms": mean([r.get("llm_ms") for r in rs]),
            "answer_from_t0_ms": mean([r.get("answer_from_t0_ms") for r in rs]),
        }
        summary[tech] = s
        print(
            f"{tech:32s} {s['n']:2d}  "
            f"{s['wall_s'] if s['wall_s'] is not None else '—':>6}  "
            f"{s['retrieve_ms'] if s['retrieve_ms'] is not None else '—':>5}  "
            f"{s['reduce_ms'] if s['reduce_ms'] is not None else '—':>9}  "
            f"{s['llm_ms'] if s['llm_ms'] is not None else '—':>7}  "
            f"{s['answer_from_t0_ms'] if s['answer_from_t0_ms'] is not None else '—'}"
        )

    dest = "prototipo/evaluation/probe_cold_latency.json"
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(
            {"run": RUN, "n": len(rows), "rows": rows, "summary": summary},
            fh,
            ensure_ascii=False,
            indent=2,
        )
    print(f"\nGuardado {dest}")
    return 0 if len(rows) >= len(TECHS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
