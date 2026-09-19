"""10 gold × freeze_six: dos ternas A/B/C para cubrir las 6 técnicas."""

from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
TRIPLE_1 = ["identity", "truncate_chars", "llmlingua2"]
TRIPLE_2 = ["pruning", "rerank_then_llmlingua2", "rerank_then_summarization"]
QUESTIONS = [
    ("G01", "¿Cómo tramito el DNI en RENAPER?"),
    ("G02", "¿Qué es el boleto estudiantil provincial?"),
    ("G03", "¿Dónde saco el certificado de domicilio?"),
    ("G04", "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?"),
    ("G05", "¿Cómo saco un turno en un hospital público?"),
    ("G06", "¿Qué necesito para renovar la licencia de conducir?"),
    ("G07", "¿Cuál es el horario de la oficina comercial de EMSA en Posadas?"),
    ("G08", "¿Cómo puedo contactar a la Municipalidad de Posadas?"),
    ("G09", "¿Qué trámites relacionados con el DNI se pueden realizar?"),
    ("G10", "¿Cómo consulto la situación fiscal en ATM con clave fiscal?"),
]
# Sufijo único por compare: miss de Redis (S4, S5 y respuestas). Pregunta nueva.
RUN_ID = str(int(time.time()))


def http(method: str, path: str, body: dict | None = None, timeout: float = 300.0):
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
    wall = int((time.perf_counter() - t0) * 1000)
    try:
        parsed = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = {"raw": raw[:800]}
    return wall, code, parsed


def ragas_ready(arms: list) -> tuple[bool, int, int]:
    ready = 0
    pending = 0
    for arm in arms or []:
        ragas = arm.get("ragas") if isinstance(arm.get("ragas"), dict) else {}
        status = str(ragas.get("status") or "")
        if status == "ready":
            ready += 1
        else:
            pending += 1
    return pending == 0 and ready > 0, ready, pending


def wait_ragas(cid, t0: float, options_done: float) -> dict:
    _, rcode, rbody = http(
        "GET", f"/v1/compare/ragas?conversation_id={cid}", timeout=180
    )
    arms = rbody.get("arms") or [] if rcode == 200 else []
    ok, _, _ = ragas_ready(arms)
    if not ok:
        deadline = time.perf_counter() + 180
        while time.perf_counter() < deadline:
            time.sleep(1.0)
            _, rcode, rbody = http(
                "GET", f"/v1/compare/ragas?conversation_id={cid}", timeout=180
            )
            arms = rbody.get("arms") or [] if rcode == 200 else []
            ok, _, _ = ragas_ready(arms)
            if ok:
                break
    return {
        "ready": ok,
        "ready_at_options": ok and (time.perf_counter() - options_done) < 1.5,
        "ragas_from_t0_ms": int((time.perf_counter() - t0) * 1000),
        "ragas_after_options_ms": int((time.perf_counter() - options_done) * 1000),
        "arms": arms,
    }


def arm_metrics(arm: dict) -> dict:
    ragas = arm.get("ragas") if isinstance(arm.get("ragas"), dict) else {}
    return {
        "label": arm.get("label"),
        "technique_id": arm.get("technique_id"),
        "retrieve_ms": arm.get("retrieve_ms"),
        "reduce_ms": arm.get("reduce_ms"),
        "llm_ms": arm.get("llm_ms"),
        "answer_from_t0_ms": arm.get("answer_from_t0_ms") or arm.get("latency_ms"),
        "tokens_in": arm.get("tokens_in"),
        "tokens_out": arm.get("tokens_out"),
        "tokens_received": arm.get("tokens_received"),
        "tokens_reduced_to": arm.get("tokens_reduced_to"),
        "compression_ratio": arm.get("compression_ratio"),
        "ragas_status": ragas.get("status"),
        "faithfulness": ragas.get("faithfulness"),
        "answer_relevancy": ragas.get("answer_relevancy"),
        "context_precision": ragas.get("context_precision"),
        "judge_model": ragas.get("judge_model"),
    }


def wait_health(timeout_s: float = 120.0) -> bool:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        _, code, body = http("GET", "/v1/health", timeout=15)
        if not isinstance(body, dict):
            time.sleep(2)
            continue
        warmup = body.get("warmup") if isinstance(body.get("warmup"), dict) else {}
        stack_ok = warmup.get("stack") in {"ready", "skipped"}
        models_ok = warmup.get("models") in {"ready", "skipped"}
        if code == 200 and body.get("ok") and stack_ok and models_ok:
            return True
        time.sleep(2)
    return False


def compare_with_retry(prompt: str, triple: list[str], attempts: int = 3) -> tuple[int, int, dict]:
    last = (0, 0, {"error": "sin intento"})
    for attempt in range(1, attempts + 1):
        # T2 (pruning + rerank arms) puede superar 5 min en cold/local.
        opt_ms, code, body = http(
            "POST",
            "/v1/compare",
            {"message": prompt, "history": [], "techniques": triple},
            timeout=600,
        )
        last = (opt_ms, code, body)
        if code == 200 and (body.get("answers") or body.get("mode") == "simple"):
            return last
        err = body.get("error") or body.get("detail") or f"HTTP {code}"
        print(f"    retry {attempt}/{attempts} compare fail: {err}", flush=True)
        if not wait_health(90):
            print("    API no lista tras fallo; aborto retries", flush=True)
            return last
        time.sleep(1)
    return last


def run_triple(qid: str, prompt: str, triple: list[str], slot: int) -> dict:
    unique = f"{prompt} [nueva-{RUN_ID}-{qid}-T{slot}]"
    t0 = time.perf_counter()
    opt_ms, code, body = compare_with_retry(unique, triple)
    options_done = time.perf_counter()
    cid = body.get("conversation_id")
    n_answers = len(body.get("answers") or [])
    mode = body.get("mode")
    ragas_info = {
        "ready": False,
        "ready_at_options": False,
        "ragas_from_t0_ms": None,
        "ragas_after_options_ms": None,
        "arms": [],
    }
    if code == 200 and cid is not None and mode != "simple":
        ragas_info = wait_ragas(cid, t0, options_done)

    arms_out: list[dict] = []
    retrieve = llm = gen_t0 = None
    if code == 200 and cid is not None and mode != "simple":
        _, ccode, cbody = http(
            "POST",
            "/v1/compare/choice",
            {"conversation_id": cid, "choice": "A"},
            timeout=30,
        )
        if ccode == 200:
            carms = cbody.get("arms") or []
            arms_out = [arm_metrics(a) for a in carms]
            if carms:
                retrieve = max(int(a.get("retrieve_ms") or 0) for a in carms)
                llm = max(int(a.get("llm_ms") or 0) for a in carms)
                gen_t0 = max(int(a.get("answer_from_t0_ms") or a.get("latency_ms") or 0) for a in carms)
            by_tech = {a.get("technique_id"): a for a in carms}
            for row in arms_out:
                src = by_tech.get(row["technique_id"]) or {}
                ragas = src.get("ragas") if isinstance(src.get("ragas"), dict) else {}
                if not row.get("ragas_status"):
                    row["ragas_status"] = ragas.get("status")
                    row["faithfulness"] = ragas.get("faithfulness")
                    row["answer_relevancy"] = ragas.get("answer_relevancy")
                    row["context_precision"] = ragas.get("context_precision")

    ragas_by_tech = {}
    for arm in ragas_info.get("arms") or []:
        tid = arm.get("technique_id")
        ragas = arm.get("ragas") if isinstance(arm.get("ragas"), dict) else {}
        if tid:
            ragas_by_tech[tid] = ragas
    for row in arms_out:
        extra = ragas_by_tech.get(row["technique_id"]) or {}
        if extra.get("status"):
            row["ragas_status"] = extra.get("status")
            if row.get("faithfulness") is None:
                row["faithfulness"] = extra.get("faithfulness")
            if row.get("answer_relevancy") is None:
                row["answer_relevancy"] = extra.get("answer_relevancy")
            if row.get("context_precision") is None:
                row["context_precision"] = extra.get("context_precision")

    return {
        "id": qid,
        "slot": slot,
        "triple": list(triple),
        "question": unique,
        "gold_prompt": prompt,
        "options_ms": opt_ms,
        "ragas_from_t0_ms": ragas_info.get("ragas_from_t0_ms"),
        "ragas_after_options_ms": ragas_info.get("ragas_after_options_ms"),
        "ready_at_options": bool(ragas_info.get("ready_at_options")),
        "ragas_ready": bool(ragas_info.get("ready")),
        "retrieve_ms": retrieve,
        "llm_ms": llm,
        "gen_t0_ms": gen_t0,
        "n_answers": n_answers,
        "status": code,
        "mode": mode,
        "conversation_id": cid,
        "error": body.get("error") or body.get("detail"),
        "arms": arms_out,
    }


def _mean(values: list) -> float | None:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return None
    return round(statistics.mean(nums), 3)


def _fmt_s(ms) -> str:
    if ms is None:
        return "   —  "
    return f"{ms/1000:6.2f}"


def main() -> int:
    print("esperando API/stack...", flush=True)
    if not wait_health(180):
        print("API no lista")
        return 2
    print(f"preguntas NUEVAS (sin cache Redis) run={RUN_ID}", flush=True)
    rows = []
    print("q    terna  opciones  RAGAS  extra  retrieve  llm   n  técnicas")
    print("-" * 100)
    for qid, prompt in QUESTIONS:
        for slot, triple in ((1, TRIPLE_1), (2, TRIPLE_2)):
            row = run_triple(qid, prompt, triple, slot)
            rows.append(row)
            techs = ",".join(a.get("technique_id") or "?" for a in row["arms"]) or ",".join(triple)
            print(
                f"{qid}  T{slot}   {_fmt_s(row['options_ms'])}  {_fmt_s(row['ragas_from_t0_ms'])}  "
                f"{_fmt_s(row['ragas_after_options_ms'])}  {_fmt_s(row['retrieve_ms'])}  "
                f"{_fmt_s(row['llm_ms'])}  {row['n_answers']}  {techs}"
            )

    opts = [r["options_ms"] for r in rows]
    ragas = [r["ragas_from_t0_ms"] for r in rows if r["ragas_from_t0_ms"] is not None]
    after = [r["ragas_after_options_ms"] for r in rows if r["ragas_after_options_ms"] is not None]
    t1 = [r for r in rows if r["slot"] == 1]
    t2 = [r for r in rows if r["slot"] == 2]

    print()
    print("RESUMEN OPCIONES / RAGAS (20 compares = 10 preguntas × 2 ternas)")
    print(
        f"  opciones: min {min(opts)/1000:.2f}s  p50 {statistics.median(opts)/1000:.2f}s  "
        f"max {max(opts)/1000:.2f}s  media {statistics.mean(opts)/1000:.2f}s"
    )
    if ragas:
        print(
            f"  RAGAS t0: min {min(ragas)/1000:.2f}s  p50 {statistics.median(ragas)/1000:.2f}s  "
            f"max {max(ragas)/1000:.2f}s  media {statistics.mean(ragas)/1000:.2f}s"
        )
    if after:
        print(
            f"  RAGAS extra: min {min(after)/1000:.2f}s  p50 {statistics.median(after)/1000:.2f}s  "
            f"max {max(after)/1000:.2f}s  media {statistics.mean(after)/1000:.2f}s"
        )
    print(
        f"  T1 (identity/truncate/llmlingua2) opciones media {statistics.mean([r['options_ms'] for r in t1])/1000:.2f}s"
    )
    print(
        f"  T2 (pruning/C-RL/C-RS) opciones media {statistics.mean([r['options_ms'] for r in t2])/1000:.2f}s"
    )
    print(f"  RAGAS listo al mostrar A/B/C: {sum(1 for r in rows if r['ready_at_options'])}/{len(rows)}")

    by_tech: dict[str, list[dict]] = {}
    for row in rows:
        for arm in row["arms"]:
            tid = str(arm.get("technique_id") or "")
            if tid:
                by_tech.setdefault(tid, []).append(arm)

    print()
    print("MÉTRICAS POR TÉCNICA (media en 10 preguntas)")
    print("técnica                         n  F     R     P     recv  red   reduce_ms  llm_s")
    tech_summary = {}
    for tid in TRIPLE_1 + TRIPLE_2:
        arms = by_tech.get(tid) or []
        summary = {
            "n": len(arms),
            "faithfulness": _mean([a.get("faithfulness") for a in arms]),
            "answer_relevancy": _mean([a.get("answer_relevancy") for a in arms]),
            "context_precision": _mean([a.get("context_precision") for a in arms]),
            "tokens_received": _mean([a.get("tokens_received") for a in arms]),
            "tokens_reduced_to": _mean([a.get("tokens_reduced_to") for a in arms]),
            "reduce_ms": _mean([a.get("reduce_ms") for a in arms]),
            "llm_ms": _mean([a.get("llm_ms") for a in arms]),
            "ready": sum(1 for a in arms if a.get("ragas_status") == "ready"),
        }
        tech_summary[tid] = summary
        print(
            f"{tid:32s} {summary['n']:2d}  "
            f"{summary['faithfulness'] if summary['faithfulness'] is not None else '—':<5} "
            f"{summary['answer_relevancy'] if summary['answer_relevancy'] is not None else '—':<5} "
            f"{summary['context_precision'] if summary['context_precision'] is not None else '—':<5} "
            f"{summary['tokens_received'] if summary['tokens_received'] is not None else '—':<6} "
            f"{summary['tokens_reduced_to'] if summary['tokens_reduced_to'] is not None else '—':<6} "
            f"{summary['reduce_ms'] if summary['reduce_ms'] is not None else '—':<9} "
            f"{(summary['llm_ms']/1000 if summary['llm_ms'] is not None else None) or '—'}"
        )

    out = {
        "triples": {"T1": TRIPLE_1, "T2": TRIPLE_2},
        "n_questions": len(QUESTIONS),
        "n_compares": len(rows),
        "rows": rows,
        "by_technique": tech_summary,
        "summary": {
            "options_mean_s": round(statistics.mean(opts) / 1000, 3),
            "options_max_s": round(max(opts) / 1000, 3),
            "ragas_mean_s": round(statistics.mean(ragas) / 1000, 3) if ragas else None,
            "ragas_after_mean_s": round(statistics.mean(after) / 1000, 3) if after else None,
            "t1_options_mean_s": round(statistics.mean([r["options_ms"] for r in t1]) / 1000, 3),
            "t2_options_mean_s": round(statistics.mean([r["options_ms"] for r in t2]) / 1000, 3),
        },
    }
    dest = "prototipo/evaluation/probe_options_ragas_freeze_six_nueva.json"
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print(f"\nGuardado {dest}")
    missing = [tid for tid in TRIPLE_1 + TRIPLE_2 if not (by_tech.get(tid))]
    if missing:
        print("FALTAN técnicas:", ", ".join(missing))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
