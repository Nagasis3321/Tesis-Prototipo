"""Estrés sostenido ~15 min: 3–8 consultas/min, cache cross-user, tiempos y HW.

- Preguntas repetidas (mismo texto, usuarios distintos) → S5 cache
- Preguntas distintas → miss
- Captura t_comp (reduce_ms), retrieve/llm/answer_from_t0 por técnica
- Telemetría host (CPU/RAM): `docker stats` local si el script corre en el VPS;
  si no, SSH a KVM8 (`TESIS_HOST_SAMPLE_MODE=auto|local|ssh`)
- Informe JSON + Markdown (ignora SLO p95; reporta tiempos finales)
- Archiva en results/ (retención 5) + actualiza COMPARE.md / index.json

Uso (desde el VPS, telemetría local sin SSH):
  export TESIS_HOST_SAMPLE_MODE=local
  export TESIS_API_CONTAINER=tesis-api   # o el nombre real del contenedor
  python3 prototipo/deploy/scripts/tests/sustained/run.py \
    --base http://127.0.0.1:8000 --duration-min 15 --rate-min 3 --rate-max 8 -y

Uso (desde Windows vía API pública + SSH sampler):
  $env:TESIS_HOST_SAMPLE_MODE='ssh'
  $env:TESIS_VPS_SSH='isaac@189.24.33.28'
  $env:TESIS_VPS_SSH_KEY="$env:USERPROFILE\\.ssh\\id_ed25519_kvm8"
  py -3 prototipo/deploy/scripts/tests/sustained/run.py `
    --base https://tesis.ibstudio.tech/api --duration-min 15 --rate-min 3 --rate-max 8 -y
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_LIB = _HERE.parent / "lib"
for _p in (_HERE, _LIB):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from archive import KEEP_N, archive_report  # noqa: E402
from host_telemetry import HostSampler  # noqa: E402
from http_client import (  # noqa: E402
    DEFAULT_TIMEOUT,
    extract_participant_id,
    http_json,
    load_admin_env_files,
    login_admin,
    percentile,
    wait_health,
)
from questions import CHOICES, DEFAULT_TECHNIQUES, QUESTIONS  # noqa: E402
from wave_exclude import exclude_wave_participants  # noqa: E402

OUT_JSON = _HERE / "last_sustained_15m.json"
OUT_MD = _HERE / "last_sustained_15m.md"


def _wave_id() -> str:
    return "sust15m-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _pct(vals: list[float], p: float) -> float | None:
    if not vals:
        return None
    return float(percentile(sorted(vals), p))


def _mean(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 2) if vals else None


def _schedule(
    *,
    duration_s: float,
    rate_min: int,
    rate_max: int,
    rng: random.Random,
) -> list[float]:
    """Offsets (s) desde t0: cada minuto lanza k∈[rate_min,rate_max] queries espaciadas."""
    starts: list[float] = []
    minute = 0
    while True:
        base = minute * 60.0
        if base >= duration_s:
            break
        k = rng.randint(rate_min, rate_max)
        # Espacio uniforme dentro del minuto (o del resto si es el último).
        window = min(60.0, duration_s - base)
        if window <= 0:
            break
        slots = sorted(rng.uniform(0.0, window) for _ in range(k))
        for s in slots:
            t = base + s
            if t < duration_s:
                starts.append(t)
        minute += 1
    starts.sort()
    return starts


def _pick_question(
    *,
    i: int,
    hot: list[str],
    pool: list[str],
    repeat_ratio: float,
    rng: random.Random,
    seen_hot: dict[str, int],
) -> tuple[str, str]:
    """Devuelve (question, kind) kind∈{repeat_hot, first_hot, unique}."""
    if hot and rng.random() < repeat_ratio:
        q = hot[i % len(hot)]
        n = seen_hot.get(q, 0)
        seen_hot[q] = n + 1
        kind = "repeat_hot" if n > 0 else "first_hot"
        return q, kind
    # Única: rota el pool y, si se agota, añade sufijo estable (rompe cache a propósito).
    if pool:
        q = pool[i % len(pool)]
        if i >= len(pool):
            q = f"{q} (variante {i})"
        return q, "unique"
    return f"Consulta de prueba sostenida número {i}", "unique"


def _assigned_methods_from_bundle(bundle: dict[str, Any] | None) -> list[str]:
    """method_ids del bloque assign (pool freeze_six del participante)."""
    if not isinstance(bundle, dict):
        return []
    state = bundle.get("state") if isinstance(bundle.get("state"), dict) else {}
    people = state.get("participants") if isinstance(state, dict) else None
    if not isinstance(people, list) or not people:
        return []
    person = people[0] if isinstance(people[0], dict) else {}
    assigned = person.get("assigned") if isinstance(person, dict) else None
    if not isinstance(assigned, dict):
        return []
    return [str(m).strip() for m in (assigned.get("method_ids") or []) if str(m).strip()]


def _identify_user(
    *,
    base: str,
    token: str,
    wave_id: str,
    worker_i: int,
    timeout: float,
) -> tuple[str | None, list[str], list[str]]:
    """Flujo real de uso: identify → consent → profile → assign.

    Devuelve (participant_id, errors, method_ids del pool asignado).
    La terna del compare la elige la API vía campaign_techniques_for_compare.
    """
    errors: list[str] = []
    uniq = uuid.uuid4().hex[:10]
    dni = f"8{worker_i % 10}{int(uniq[:6], 16) % 1_000_000:06d}"
    email = f"sust.{wave_id}.{worker_i}.{uniq}@stress.prepublic.local"
    code, identified, _ = http_json(
        "POST",
        f"{base}/v1/lab/identify",
        {
            "email": email,
            "dni": dni,
            "first_name": f"Sust{worker_i}",
            "last_name": wave_id[-8:],
            "create": True,
        },
        timeout=timeout,
    )
    pid = (
        extract_participant_id(identified, email=email, dni=dni)
        if isinstance(identified, dict)
        else None
    )
    if isinstance(identified, dict) and identified.get("participant_id"):
        pid = str(identified["participant_id"])
    if code != 200 or not pid:
        code2, invited, _ = http_json(
            "POST",
            f"{base}/v1/lab/participants",
            {},
            token=token,
            timeout=timeout,
        )
        if code2 == 200 and isinstance(invited, dict):
            pid = extract_participant_id(invited, email=email, dni=dni)
            if invited.get("participant_id"):
                pid = str(invited["participant_id"])
        if not pid:
            errors.append(f"identify/invite fail HTTP {code}/{code2}")
            return None, errors, []

    assign_body: dict[str, Any] | None = None
    for name, path, body in (
        ("consent", "/v1/lab/consent", {"participant_id": pid}),
        (
            "profile",
            "/v1/lab/profile",
            {
                "participant_id": pid,
                "first_name": f"Sust{worker_i}",
                "last_name": wave_id[-8:],
                "dni": dni,
                "role": "Estudiante",
                "age_range": "18-24",
                "device": "desktop",
                "scope": wave_id,
            },
        ),
        ("assign", "/v1/lab/assign", {"participant_id": pid}),
    ):
        c, resp, _ = http_json("POST", f"{base}{path}", body, timeout=timeout)
        if c >= 400:
            c, resp, _ = http_json(
                "POST", f"{base}{path}", body, token=token, timeout=timeout
            )
        if c >= 400:
            errors.append(f"{name} HTTP {c}")
            return None, errors, []
        if name == "assign" and isinstance(resp, dict):
            assign_body = resp
    methods = _assigned_methods_from_bundle(assign_body)
    return pid, errors, methods


def _one_query(
    *,
    base: str,
    token: str,
    wave_id: str,
    worker_i: int,
    question: str,
    kind: str,
    techniques: list[str],
    timeout: float,
    campaign: bool = True,
    user: dict[str, Any] | None = None,
    do_likert: bool = False,
) -> dict[str, Any]:
    """Compare de uso: usuario del pool (o alta si no hay pool); API elige terna."""
    out: dict[str, Any] = {
        "i": worker_i,
        "question": question,
        "kind": kind,
        "ok": False,
        "errors": [],
        "compare_wall_ms": None,
        "compare_status": None,
        "conversation_id": None,
        "participant_id": None,
        "arms": [],
        "campaign": bool(campaign),
        "assigned_pool": [],
        "techniques_requested": list(techniques),
        "user_reused": bool(user and user.get("participant_id")),
    }
    if user and user.get("participant_id"):
        pid = str(user["participant_id"])
        assigned_pool = list(user.get("assigned_pool") or [])
    else:
        pid, id_errs, assigned_pool = _identify_user(
            base=base,
            token=token,
            wave_id=wave_id,
            worker_i=worker_i,
            timeout=timeout,
        )
        out["errors"].extend(id_errs)
        if not pid:
            return out
    out["participant_id"] = pid
    out["assigned_pool"] = list(assigned_pool)

    # Placeholder del body (el contrato exige 1–3). En campaña la API reemplaza
    # por campaign_techniques_for_compare(participant_id) — freeze_six BIBD.
    if campaign:
        stub = list(assigned_pool)[:3] or list(DEFAULT_TECHNIQUES)[:3]
        techs_body = stub
    else:
        techs_body = list(techniques)[:3] or list(DEFAULT_TECHNIQUES)[:3]
    out["techniques_requested"] = list(techs_body)

    # Texto idéntico entre usuarios para hits de S5; sin sufijo de wave.
    message = question
    c, body, wall = http_json(
        "POST",
        f"{base}/v1/compare",
        {
            "message": message,
            "history": [],
            "techniques": techs_body,
            "participant_id": pid,
        },
        timeout=timeout,
    )
    out["compare_status"] = c
    out["compare_wall_ms"] = wall
    if c != 200 or not isinstance(body, dict) or body.get("mode") == "simple":
        mode = body.get("mode") if isinstance(body, dict) else None
        out["errors"].append(f"compare HTTP {c} mode={mode}")
        return out
    cid = body.get("conversation_id")
    out["conversation_id"] = cid
    answers = body.get("answers") or []
    if not cid or not isinstance(answers, list) or len(answers) < 1:
        out["errors"].append("compare sin arms")
        return out

    choice = CHOICES[(worker_i - 1) % len(CHOICES)]
    c2, cbody, w2 = http_json(
        "POST",
        f"{base}/v1/compare/choice",
        {
            "conversation_id": cid,
            "choice": choice,
            "participant_id": pid,
        },
        timeout=min(timeout, 120.0),
    )
    out["choice_status"] = c2
    out["choice_wall_ms"] = w2
    arms_raw = (cbody or {}).get("arms") if isinstance(cbody, dict) else []
    arms: list[dict[str, Any]] = []
    if isinstance(arms_raw, list):
        for arm in arms_raw:
            if not isinstance(arm, dict):
                continue
            arms.append(
                {
                    "label": arm.get("label"),
                    "technique_id": arm.get("technique_id"),
                    "retrieve_ms": arm.get("retrieve_ms"),
                    "reduce_ms": arm.get("reduce_ms"),  # t_comp
                    "t_comp_ms": arm.get("reduce_ms"),
                    "llm_ms": arm.get("llm_ms"),
                    "answer_from_t0_ms": arm.get("answer_from_t0_ms"),
                    "latency_ms": arm.get("latency_ms"),
                    "reduce_done_from_t0_ms": arm.get("reduce_done_from_t0_ms"),
                    "llm_send_from_t0_ms": arm.get("llm_send_from_t0_ms"),
                    "s5_from_cache": arm.get("s5_from_cache"),
                    "heavy_wait_ms": arm.get("heavy_wait_ms"),
                    "queue_wait_ms": arm.get("queue_wait_ms"),
                    "tokens_received": arm.get("tokens_received"),
                    "tokens_reduced_to": arm.get("tokens_reduced_to"),
                    "compression_ratio": arm.get("compression_ratio"),
                }
            )
    out["arms"] = arms
    out["technique_chosen"] = (cbody or {}).get("technique_id") if isinstance(cbody, dict) else None

    # Likert opcional: en stress satura API (session_bundle JSON). Default off.
    if do_likert:
        http_json(
            "POST",
            f"{base}/v1/lab/likert",
            {
                "participant_id": pid,
                "utilidad": 4,
                "claridad": 4,
                "completitud": 3,
                "confianza": 4,
                "overall": 4,
                "query": message,
                "conversation_id": cid,
            },
            timeout=min(timeout, 60.0),
        )
    out["ok"] = c2 == 200 and len(arms) >= 1
    if not out["ok"]:
        out["errors"].append(f"choice HTTP {c2} arms={len(arms)}")
    return out


def _build_report(
    *,
    results: list[dict[str, Any]],
    host: dict[str, Any],
    meta: dict[str, Any],
) -> dict[str, Any]:
    ok_rows = [r for r in results if r.get("ok")]
    walls = [float(r["compare_wall_ms"]) for r in ok_rows if r.get("compare_wall_ms") is not None]
    by_tech: dict[str, dict[str, list[float]]] = {}
    cache_flags: list[bool] = []
    hot_first_reduce: list[float] = []
    hot_repeat_reduce: list[float] = []

    for r in ok_rows:
        kind = r.get("kind")
        for arm in r.get("arms") or []:
            tid = str(arm.get("technique_id") or "?")
            bucket = by_tech.setdefault(
                tid,
                {
                    "retrieve_ms": [],
                    "reduce_ms": [],
                    "llm_ms": [],
                    "answer_from_t0_ms": [],
                    "heavy_wait_ms": [],
                },
            )
            for k in bucket:
                v = arm.get(k)
                if v is not None:
                    bucket[k].append(float(v))
            sc = arm.get("s5_from_cache")
            if sc is not None:
                cache_flags.append(bool(sc))
            # Solo pruning/heavies para contraste cache (identity reduce~0).
            if "pruning" in tid or "llmlingua" in tid or "summar" in tid:
                red = arm.get("reduce_ms")
                if red is not None:
                    if kind == "first_hot":
                        hot_first_reduce.append(float(red))
                    elif kind == "repeat_hot":
                        hot_repeat_reduce.append(float(red))

    tech_summary = {}
    for tid, bucket in by_tech.items():
        tech_summary[tid] = {
            key: {
                "n": len(vals),
                "mean": _mean(vals),
                "p50": _pct(vals, 50),
                "p95": _pct(vals, 95),
            }
            for key, vals in bucket.items()
        }

    n_ok = len(ok_rows)
    n_all = len(results)
    elapsed = float(meta.get("elapsed_s") or 0)
    duration_min = float(meta.get("duration_min") or 0) or (elapsed / 60.0)
    qpm_scheduled = (n_all / duration_min) if duration_min > 0 else 0.0
    qpm_drain = (n_all / (elapsed / 60.0)) if elapsed > 0 else 0.0
    qpm = qpm_scheduled
    cache_true = sum(1 for x in cache_flags if x)
    cache_n = len(cache_flags)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "meta": meta,
        "counts": {
            "scheduled": int(meta.get("scheduled") or n_all),
            "completed": n_all,
            "ok": n_ok,
            "error": n_all - n_ok,
            "err_rate": round((n_all - n_ok) / n_all, 4) if n_all else None,
            "queries_per_min_scheduled_window": round(qpm_scheduled, 2),
            "queries_per_min_including_drain": round(qpm_drain, 2),
            "queries_per_min_effective": round(qpm_scheduled, 2),
            "by_kind": {
                k: sum(1 for r in results if r.get("kind") == k)
                for k in ("first_hot", "repeat_hot", "unique")
            },
        },
        "final_times": {
            "compare_wall_ms": {
                "n": len(walls),
                "mean": _mean(walls),
                "p50": _pct(walls, 50),
                "p95": _pct(walls, 95),
                "max": max(walls) if walls else None,
            },
            "elapsed_s": elapsed,
        },
        "techniques": tech_summary,
        "cache": {
            "s5_from_cache_true": cache_true,
            "s5_from_cache_n": cache_n,
            "s5_from_cache_rate": round(cache_true / cache_n, 4) if cache_n else None,
            "hot_heavy_reduce_ms_first": {
                "n": len(hot_first_reduce),
                "mean": _mean(hot_first_reduce),
                "p50": _pct(hot_first_reduce, 50),
            },
            "hot_heavy_reduce_ms_repeat": {
                "n": len(hot_repeat_reduce),
                "mean": _mean(hot_repeat_reduce),
                "p50": _pct(hot_repeat_reduce, 50),
            },
            "note": "repeat_hot usa el mismo texto de pregunta con participant_id distinto",
        },
        "host": host,
        "errors_sample": [
            e
            for r in results
            for e in (r.get("errors") or [])
        ][:20],
        "results": results,
    }


def _write_md(report: dict[str, Any], path: Path) -> None:
    c = report["counts"]
    ft = report["final_times"]["compare_wall_ms"]
    cache = report["cache"]
    host = report.get("host") or {}
    lines = [
        "# Estrés sostenido 15 min — ElMisio",
        "",
        f"- Generado: `{report.get('generated_at')}`",
        f"- Base: `{report['meta'].get('base')}`",
        f"- Duración pedida: {report['meta'].get('duration_min')} min | "
        f"rate {report['meta'].get('rate_min')}–{report['meta'].get('rate_max')} q/min",
        f"- Completadas: **{c['ok']}/{c['completed']}** (err={c['err_rate']}) | "
        f"efectivo **{c['queries_per_min_effective']} q/min**",
        f"- Kinds: `{c['by_kind']}`",
        "",
        "## Tiempos finales (compare wall)",
        "",
        f"- mean={ft.get('mean')} ms | p50={ft.get('p50')} | p95={ft.get('p95')} | max={ft.get('max')}",
        f"- elapsed total: {report['final_times'].get('elapsed_s')} s",
        "",
        "## Cache S5 (misma pregunta, usuarios distintos)",
        "",
        f"- s5_from_cache rate: **{cache.get('s5_from_cache_rate')}** "
        f"({cache.get('s5_from_cache_true')}/{cache.get('s5_from_cache_n')})",
        f"- heavy reduce first hot: {cache.get('hot_heavy_reduce_ms_first')}",
        f"- heavy reduce repeat hot: {cache.get('hot_heavy_reduce_ms_repeat')}",
        "",
        "## Tiempos por técnica (t_comp = reduce_ms)",
        "",
    ]
    for tid, stats in (report.get("techniques") or {}).items():
        red = stats.get("reduce_ms") or {}
        llm = stats.get("llm_ms") or {}
        ret = stats.get("retrieve_ms") or {}
        ans = stats.get("answer_from_t0_ms") or {}
        lines.append(
            f"- **{tid}**: t_comp p50={red.get('p50')} / p95={red.get('p95')} | "
            f"retrieve p50={ret.get('p50')} | llm p50={llm.get('p50')} | "
            f"answer_from_t0 p50={ans.get('p50')} (n={red.get('n')})"
        )
    lines += [
        "",
        "## Hardware (host sampler)",
        "",
        f"- enabled={host.get('enabled')} ncpu={host.get('ncpu')}",
        f"- cpu_norm p50={host.get('cpu_norm_p50')} p95={host.get('cpu_norm_p95')} "
        f"max={host.get('cpu_norm_max_seen')}",
        f"- cpu_pct (docker) p95={host.get('cpu_pct_p95')} max={host.get('cpu_pct_max_seen')}",
        f"- mem_pct p95={host.get('mem_pct_p95')} max={host.get('mem_pct_max_seen')}",
        f"- samples={host.get('n_samples')}",
        "",
    ]
    if report.get("errors_sample"):
        lines += ["## Errores (sample)", ""]
        for e in report["errors_sample"][:15]:
            lines.append(f"- {e}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description="Estrés sostenido 15 min 3–8 q/min")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", "https://tesis.ibstudio.tech/api"))
    p.add_argument("--duration-min", type=float, default=15.0)
    p.add_argument("--rate-min", type=int, default=3)
    p.add_argument("--rate-max", type=int, default=8)
    p.add_argument("--repeat-ratio", type=float, default=0.45, help="Fracción de queries hot (cache)")
    p.add_argument("--hot-questions", type=int, default=3)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--max-inflight", type=int, default=12)
    p.add_argument(
        "--user-pool",
        type=int,
        default=8,
        help="Usuarios lab a pre-registrar (reuso en compares; 0=alta por query)",
    )
    p.add_argument(
        "--reuse-pids",
        default="",
        help="CSV de participant_id ya asignados (salta pre-registro)",
    )
    p.add_argument(
        "--likert",
        action="store_true",
        help="Enviar Likert tras cada compare (carga extra en API; off por defecto)",
    )
    p.add_argument(
        "--techniques",
        default="campaign",
        help=(
            "campaign = flujo real (assign + terna que elige la API). "
            "CSV fija técnicas (lab manual, sin rotación de campaña)."
        ),
    )
    p.add_argument("-y", "--yes", action="store_true")
    p.add_argument("--out-json", default=str(OUT_JSON))
    p.add_argument("--out-md", default=str(OUT_MD))
    args = p.parse_args()
    if not args.yes:
        print("Pasá -y para confirmar (consume cuota LLM ~15 min).", file=sys.stderr)
        return 2

    load_admin_env_files()
    base = args.base.rstrip("/")
    rng = random.Random(args.seed)
    duration_s = max(60.0, float(args.duration_min) * 60.0)
    rate_min = max(1, int(args.rate_min))
    rate_max = max(rate_min, int(args.rate_max))
    tech_raw = str(args.techniques or "campaign").strip().lower()
    campaign = tech_raw in {"", "campaign", "assign", "freeze_six", "uso"}
    if campaign:
        techs = ["campaign"]
    else:
        techs = [t.strip() for t in str(args.techniques).split(",") if t.strip()][:3]
        if not techs:
            techs = list(DEFAULT_TECHNIQUES)[:3]
    wid = _wave_id()

    health = wait_health(base, tries=20, sleep_s=2.0)
    print(
        f"=== Sustained {wid} duration={args.duration_min}min "
        f"rate={rate_min}-{rate_max}/min health_ok={health.get('ok')} "
        f"techniques={'campaign(assign+API)' if campaign else techs} "
        f"warmup={((health.get('warmup') or {}).get('models'))} ==="
    )
    token = login_admin(base)

    # Pool de usuarios: alta UNA vez, compares reusan pid (como uso real multi-query).
    users: list[dict[str, Any]] = []
    reuse = [x.strip() for x in str(args.reuse_pids or "").split(",") if x.strip()]
    if reuse:
        print(f"user_pool reuse_pids={reuse}")
        for pid in reuse:
            users.append(
                {
                    "participant_id": pid,
                    "assigned_pool": list(DEFAULT_TECHNIQUES)[:6],
                }
            )
    elif int(args.user_pool) > 0:
        n_pool = max(1, int(args.user_pool))
        print(f"=== Pre-registro lab user_pool={n_pool} (paralelo≤3, sin compare) ===")

        def _reg(i: int) -> dict[str, Any]:
            pid, errs, methods = _identify_user(
                base=base,
                token=token,
                wave_id=wid,
                worker_i=i,
                timeout=min(float(args.timeout), 180.0),
            )
            return {
                "i": i,
                "participant_id": str(pid) if pid else None,
                "assigned_pool": list(methods or []),
                "errors": list(errs or []),
                "ok": bool(pid and methods),
            }

        with ThreadPoolExecutor(max_workers=min(3, n_pool)) as reg_ex:
            for row in reg_ex.map(_reg, range(1, n_pool + 1)):
                print(
                    f"  user#{row['i']} ok={row['ok']} pid={row['participant_id']} "
                    f"pool={row['assigned_pool']} err={row['errors']}"
                )
                if row["ok"] and row["participant_id"]:
                    users.append(
                        {
                            "participant_id": row["participant_id"],
                            "assigned_pool": row["assigned_pool"],
                        }
                    )
        if not users:
            print("FAIL: no se pudo pre-registrar ningún usuario", file=sys.stderr)
            return 1
    else:
        print("user_pool=0 → alta por cada query (modo legacy, carga lab JSON)")

    pool = list(QUESTIONS)
    rng.shuffle(pool)
    n_hot = max(1, min(int(args.hot_questions), len(pool)))
    hot = pool[:n_hot]
    rest = pool[n_hot:] or list(pool)

    starts = _schedule(
        duration_s=duration_s, rate_min=rate_min, rate_max=rate_max, rng=rng
    )
    print(
        f"scheduled_queries={len(starts)} expected_qpm≈{len(starts) / (duration_s / 60):.1f} "
        f"users_ready={len(users)}"
    )

    sampler = HostSampler(
        host=os.environ.get("TESIS_VPS_SSH", "isaac@189.24.33.28"),
        identity=os.environ.get(
            "TESIS_VPS_SSH_KEY",
            str(Path.home() / ".ssh" / "id_ed25519_kvm8"),
        ),
        interval_s=10.0,
    )
    host_start = sampler.start()
    print("host_telemetry:", "ON" if host_start.get("enabled") else host_start)

    results: list[dict[str, Any]] = []
    results_lock = threading.Lock()
    seen_hot: dict[str, int] = {}
    user_rr = {"i": 0}
    user_rr_lock = threading.Lock()
    t0 = time.perf_counter()

    def _next_user() -> dict[str, Any] | None:
        if not users:
            return None
        with user_rr_lock:
            u = users[user_rr["i"] % len(users)]
            user_rr["i"] += 1
            return u

    with ThreadPoolExecutor(max_workers=max(2, int(args.max_inflight))) as pool_ex:
        futs = []
        for i, offset in enumerate(starts, start=1):
            # Esperar hasta el offset de arranque (desde t0).
            while True:
                elapsed = time.perf_counter() - t0
                delay = offset - elapsed
                if delay <= 0:
                    break
                time.sleep(min(delay, 0.5))
            q, kind = _pick_question(
                i=i,
                hot=hot,
                pool=rest,
                repeat_ratio=float(args.repeat_ratio),
                rng=rng,
                seen_hot=seen_hot,
            )
            u = _next_user()
            print(
                f"[{time.perf_counter() - t0:6.1f}s] start #{i}/{len(starts)} kind={kind} "
                f"pid={(u or {}).get('participant_id')} q={q[:48]!r}…"
            )
            futs.append(
                pool_ex.submit(
                    _one_query,
                    base=base,
                    token=token,
                    wave_id=wid,
                    worker_i=i,
                    question=q,
                    kind=kind,
                    techniques=techs,
                    timeout=float(args.timeout),
                    campaign=campaign,
                    user=u,
                    do_likert=bool(args.likert),
                )
            )
            # Drenar completados sin bloquear el schedule.
            done = [f for f in futs if f.done()]
            for f in done:
                futs.remove(f)
                try:
                    row = f.result()
                except Exception as exc:
                    row = {
                        "i": -1,
                        "ok": False,
                        "errors": [f"exc {type(exc).__name__}: {exc}"[:200]],
                        "arms": [],
                    }
                with results_lock:
                    results.append(row)
                    ok_n = sum(1 for r in results if r.get("ok"))
                arms = row.get("arms") or []
                tech_ids = [
                    str(a.get("technique_id") or "")
                    for a in arms
                    if isinstance(a, dict) and a.get("technique_id")
                ]
                print(
                    f"  done i={row.get('i')} ok={row.get('ok')} "
                    f"wall={row.get('compare_wall_ms')} "
                    f"techs={tech_ids or row.get('assigned_pool') or []} "
                    f"progress_ok={ok_n}/{len(results)}"
                )

        for f in as_completed(futs):
            try:
                row = f.result()
            except Exception as exc:
                row = {
                    "i": -1,
                    "ok": False,
                    "errors": [f"exc {type(exc).__name__}: {exc}"[:200]],
                    "arms": [],
                }
            with results_lock:
                results.append(row)
            print(
                f"  done i={row.get('i')} ok={row.get('ok')} wall={row.get('compare_wall_ms')}"
            )

    elapsed_s = time.perf_counter() - t0
    host = sampler.stop()
    pids = [str(r["participant_id"]) for r in results if r.get("participant_id")]
    try:
        exclude_wave_participants(
            base=base,
            token=token,
            participant_ids=pids,
            wave_id=wid,
            reason=f"sustained stress {wid}",
        )
    except Exception as exc:
        print(f"exclude_wave warn: {exc}", file=sys.stderr)

    meta = {
        "wave_id": wid,
        "base": base,
        "duration_min": args.duration_min,
        "rate_min": rate_min,
        "rate_max": rate_max,
        "repeat_ratio": args.repeat_ratio,
        "hot_questions": hot,
        "techniques": techs,
        "scheduled": len(starts),
        "elapsed_s": round(elapsed_s, 2),
        "seed": args.seed,
        "answer_cache_expected": 0,
        "s5_cache_expected": 1,
        "user_pool_size": len(users),
        "user_pool_pids": [u.get("participant_id") for u in users],
        "topology": "modular_orchestrator_workers",
        "compare_ref_admin_v2": {
            "run": "20261202-024228",
            "wall_p50_ms": 45434.0,
            "wall_p95_ms": 81633.1,
            "ok": "43/44",
        },
    }
    report = _build_report(results=results, host=host, meta=meta)
    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_md(report, out_md)
    try:
        archived = archive_report(
            report,
            report_md=out_md.read_text(encoding="utf-8"),
            label="latest",
            source=out_json.name,
            keep_full=True,
            keep_n=KEEP_N,
        )
        print(
            f"archived_run={archived.get('run_id')} "
            f"dir={archived.get('dir')} pruned={archived.get('removed')}"
        )
    except Exception as exc:
        print(f"archive_warn: {exc}", file=sys.stderr)
    wall_p50 = report["final_times"]["compare_wall_ms"].get("p50")
    ref_p50 = 45434.0  # Admin v2 20261202-024228
    delta = None
    if isinstance(wall_p50, (int, float)):
        delta = round(100.0 * (float(wall_p50) - ref_p50) / ref_p50, 1)
    print(
        f"RESULT ok={report['counts']['ok']}/{report['counts']['completed']} "
        f"err={report['counts']['err_rate']} qpm={report['counts']['queries_per_min_effective']} "
        f"cache_rate={report['cache'].get('s5_from_cache_rate')} "
        f"wall_p50={wall_p50} "
        f"vs_admin_v2_p50={ref_p50} delta_pct={delta} "
        f"cpu_norm_p95={host.get('cpu_norm_p95')}"
    )
    print(f"report_json={out_json}")
    print(f"report_md={out_md}")
    # PASS operativo: err≤10% (estrés largo; no p95).
    raw_err = report["counts"]["err_rate"]
    err = 1.0 if raw_err is None else float(raw_err)
    return 0 if err <= 0.10 else 1


if __name__ == "__main__":
    raise SystemExit(main())
