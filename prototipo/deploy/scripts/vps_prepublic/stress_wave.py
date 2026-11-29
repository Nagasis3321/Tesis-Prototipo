"""Oleada de estrés: 25–50 testers concurrentes (compare + choice + likert).

Uso:
  py -3 prototipo/deploy/scripts/vps_prepublic/stress_wave.py \\
    --base https://tesis.ibstudiosoluciones.cloud/api --concurrency 30 --per-user 3
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from _http import (  # noqa: E402
    DEFAULT_BASE,
    DEFAULT_TIMEOUT,
    extract_participant_id,
    http_compare_stream,
    http_json,
    load_admin_env_files,
    login_admin,
    percentile,
    wait_health,
    web_origin_from_api_base,
)
from front_stress import run_front_stress  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prototipo.lab.seed import GOLD  # noqa: E402

QUESTIONS = [str(item["prompt"]) for item in GOLD]
DEFAULT_TECHNIQUES = ["identity", "truncate_chars", "pruning"]
CHOICES = ("A", "B", "C")
MAX_CONCURRENCY = 50
CONFIRM_AT = 40


def _new_wave_id() -> str:
    return "prepublic-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _worker(
    *,
    base: str,
    token: str,
    wave_id: str,
    worker_i: int,
    per_user: int,
    techniques: list[str],
    timeout: float,
    use_stream: bool = False,
) -> dict[str, Any]:
    base = base.rstrip("/")
    out: dict[str, Any] = {
        "worker": worker_i,
        "participant_id": None,
        "ok": False,
        "stages": {},
        "turns": [],
        "errors": [],
    }

    # Flujo público como el front: identify(create) → profile → assign.
    # DNI/email únicos por worker (uuid) para evitar 409 por colisión/carrera.
    uniq = uuid.uuid4().hex[:10]
    # 8 dígitos válidos: prefijo 9 + worker + fragmento hex→decimal acotado.
    dni = f"9{worker_i % 10}{int(uniq[:6], 16) % 1_000_000:06d}"
    email = f"wave.{wave_id}.{worker_i}.{uniq}@stress.prepublic.local"
    code, identified, wall = http_json(
        "POST",
        f"{base}/v1/lab/identify",
        {
            "email": email,
            "dni": dni,
            "first_name": f"Wave{worker_i}",
            "last_name": wave_id[-8:],
            "create": True,
        },
        timeout=timeout,
    )
    out["stages"]["identify"] = {"status": code, "wall_ms": wall}
    pid = (
        extract_participant_id(identified, email=email, dni=dni)
        if isinstance(identified, dict)
        else None
    )
    # Si el server devolvió participant_id explícito (post-fix carrera), usarlo.
    if isinstance(identified, dict) and identified.get("participant_id"):
        pid = str(identified["participant_id"])
    if code != 200 or not pid:
        # Fallback admin invite (misma oleada).
        code2, invited, wall2 = http_json(
            "POST",
            f"{base}/v1/lab/participants",
            {},
            token=token,
            timeout=timeout,
        )
        out["stages"]["invite"] = {"status": code2, "wall_ms": wall2}
        if code2 != 200 or not isinstance(invited, dict):
            out["errors"].append(f"identify HTTP {code}; invite HTTP {code2}")
            return out
        pid = extract_participant_id(invited, email=email, dni=dni)
        if isinstance(invited, dict) and invited.get("participant_id"):
            pid = str(invited["participant_id"])
        if not pid:
            # invite scoped: única persona en state.participants
            people = ((invited.get("state") or {}).get("participants") or [])
            if len(people) == 1 and isinstance(people[0], dict):
                pid = str(people[0].get("id") or "") or None
        if not pid:
            out["errors"].append("sin participant_id tras identify/invite")
            return out
    out["participant_id"] = pid
    out["email"] = email
    out["dni"] = dni

    steps = [
        ("consent", "/v1/lab/consent", {"participant_id": pid}),
        (
            "profile",
            "/v1/lab/profile",
            {
                "participant_id": pid,
                "first_name": f"Wave{worker_i}",
                "last_name": wave_id[-8:],
                "dni": dni,
                "role": "Estudiante",
                "age_range": "18-24",
                "device": "desktop",
                "scope": wave_id,
            },
        ),
        ("assign", "/v1/lab/assign", {"participant_id": pid}),
    ]
    for name, path, body in steps:
        c, resp, w = http_json("POST", f"{base}{path}", body, timeout=timeout)
        if c >= 400:
            c, resp, w = http_json(
                "POST", f"{base}{path}", body, token=token, timeout=timeout
            )
        out["stages"][name] = {"status": c, "wall_ms": w}
        if c >= 400:
            out["errors"].append(f"{name} HTTP {c}")
            return out

    for q_i in range(per_user):
        question = QUESTIONS[(worker_i * per_user + q_i) % len(QUESTIONS)]
        # Evita cache exacta entre workers: marca de oleada en el mensaje.
        message = f"{question} [{wave_id} T{worker_i}Q{q_i}]"
        turn: dict[str, Any] = {
            "i": q_i + 1,
            "question": question,
            "message": message,
            "compare_status": None,
            "compare_wall_ms": None,
            "mode": None,
            "conversation_id": None,
            "answers_n": 0,
            "choice": None,
            "choice_status": None,
            "choice_wall_ms": None,
            "technique_id": None,
            "arms_n": 0,
            "likert_status": None,
            "likert_wall_ms": None,
            "ok": False,
        }
        compare_body = {
            "message": message,
            "history": [],
            "techniques": techniques,
            "participant_id": pid,
        }
        if use_stream:
            c, body, w = http_compare_stream(
                f"{base}/v1/compare/stream",
                compare_body,
                timeout=timeout,
            )
            turn["compare_transport"] = "stream"
        else:
            c, body, w = http_json(
                "POST",
                f"{base}/v1/compare",
                compare_body,
                timeout=timeout,
            )
            turn["compare_transport"] = "sync"
        turn["compare_status"] = c
        turn["compare_wall_ms"] = w
        if not isinstance(body, dict):
            out["errors"].append(f"compare T{worker_i}Q{q_i} body no JSON")
            out["turns"].append(turn)
            continue
        turn["mode"] = body.get("mode")
        turn["conversation_id"] = body.get("conversation_id")
        answers = body.get("answers") or []
        turn["answers_n"] = len(answers) if isinstance(answers, list) else 0
        stream_failed = use_stream and body.get("stream_done_ok") is False
        compare_ok = (
            c == 200
            and turn["mode"] != "simple"
            and turn["conversation_id"] is not None
            and turn["answers_n"] >= 1
            and not stream_failed
        )
        if not compare_ok:
            out["errors"].append(
                f"compare T{worker_i}Q{q_i} status={c} mode={turn['mode']}"
            )
            out["turns"].append(turn)
            continue

        choice = CHOICES[q_i % len(CHOICES)]
        turn["choice"] = choice
        c2, cbody, w2 = http_json(
            "POST",
            f"{base}/v1/compare/choice",
            {
                "conversation_id": turn["conversation_id"],
                "choice": choice,
                "participant_id": pid,
            },
            timeout=min(timeout, 120.0),
        )
        turn["choice_status"] = c2
        turn["choice_wall_ms"] = w2
        if isinstance(cbody, dict):
            turn["technique_id"] = cbody.get("technique_id")
            arms = cbody.get("arms") or []
            turn["arms_n"] = len(arms) if isinstance(arms, list) else 0
        choice_ok = c2 == 200 and turn["arms_n"] >= 1

        c3, _lbody, w3 = http_json(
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
                "conversation_id": turn["conversation_id"],
            },
            timeout=min(timeout, 60.0),
        )
        turn["likert_status"] = c3
        turn["likert_wall_ms"] = w3
        likert_ok = c3 < 400
        turn["ok"] = bool(compare_ok and choice_ok and likert_ok)
        if not choice_ok:
            out["errors"].append(f"choice T{worker_i}Q{q_i} HTTP {c2}")
        if not likert_ok:
            out["errors"].append(f"likert T{worker_i}Q{q_i} HTTP {c3}")
        out["turns"].append(turn)

    out["ok"] = bool(out["participant_id"]) and all(t.get("ok") for t in out["turns"]) and bool(
        out["turns"]
    )
    out["dni"] = dni
    out["wave_tag"] = wave_id
    return out


def summarize(workers: list[dict[str, Any]], *, elapsed_s: float, concurrency: int, per_user: int) -> dict[str, Any]:
    turns = [t for w in workers for t in (w.get("turns") or [])]
    compare_walls = sorted(
        float(t["compare_wall_ms"])
        for t in turns
        if isinstance(t.get("compare_wall_ms"), int)
    )
    compare_ok = sum(1 for t in turns if t.get("compare_status") == 200 and t.get("mode") != "simple")
    choice_ok = sum(1 for t in turns if t.get("choice_status") == 200)
    likert_ok = sum(1 for t in turns if (t.get("likert_status") or 999) < 400)
    turns_ok = sum(1 for t in turns if t.get("ok"))
    expected = concurrency * per_user
    err_rate = 0.0 if expected == 0 else 1.0 - (turns_ok / expected)
    invite_ok = sum(
        1
        for w in workers
        if (w.get("stages") or {}).get("identify", {}).get("status") == 200
        or (w.get("stages") or {}).get("invite", {}).get("status") == 200
    )
    pids = [w["participant_id"] for w in workers if w.get("participant_id")]
    return {
        "concurrency": concurrency,
        "per_user": per_user,
        "expected_turns": expected,
        "workers_ok": sum(1 for w in workers if w.get("ok")),
        "invite_ok": invite_ok,
        "compare_ok": compare_ok,
        "choice_ok": choice_ok,
        "likert_ok": likert_ok,
        "turns_ok": turns_ok,
        "error_rate": round(err_rate, 4),
        "elapsed_s": round(elapsed_s, 2),
        "rps_effective": round(turns_ok / elapsed_s, 3) if elapsed_s > 0 else None,
        "compare_p50_ms": percentile(compare_walls, 50),
        "compare_p95_ms": percentile(compare_walls, 95),
        "compare_p99_ms": percentile(compare_walls, 99),
        "participant_ids": pids,
        "errors_sample": [e for w in workers for e in (w.get("errors") or [])][:40],
    }


def _run_api_wave(
    *,
    base: str,
    token: str,
    wave_id: str,
    concurrency: int,
    per_user: int,
    techniques: list[str],
    timeout: float,
    use_stream: bool = False,
) -> dict[str, Any]:
    transport = "stream" if use_stream else "sync"
    print(
        f"=== API stress {wave_id} concurrency={concurrency} "
        f"per_user={per_user} transport={transport} base={base} ==="
    )
    t0 = time.perf_counter()
    workers: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = [
            pool.submit(
                _worker,
                base=base,
                token=token,
                wave_id=wave_id,
                worker_i=i + 1,
                per_user=per_user,
                techniques=techniques,
                timeout=timeout,
                use_stream=use_stream,
            )
            for i in range(concurrency)
        ]
        for fut in as_completed(futs):
            try:
                workers.append(fut.result())
            except Exception as exc:
                workers.append(
                    {
                        "worker": -1,
                        "ok": False,
                        "stages": {},
                        "turns": [],
                        "errors": [f"worker_exc {type(exc).__name__}: {exc}"[:200]],
                    }
                )
    elapsed = time.perf_counter() - t0
    workers.sort(key=lambda w: int(w.get("worker") or 0))
    summary = summarize(
        workers, elapsed_s=elapsed, concurrency=concurrency, per_user=per_user
    )
    print(
        f"api: turns_ok={summary['turns_ok']}/{summary['expected_turns']} "
        f"err_rate={summary['error_rate']} "
        f"p50={summary['compare_p50_ms']} p95={summary['compare_p95_ms']} "
        f"elapsed={summary['elapsed_s']}s"
    )
    return {"summary": summary, "workers": workers}


def run_stress(
    *,
    base: str,
    concurrency: int,
    per_user: int,
    techniques: list[str] | None = None,
    wave_id: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    dry_run: bool = False,
    yes: bool = False,
    web: str | None = None,
    with_front: bool = True,
    front_rounds: int = 2,
    front_timeout: float = 60.0,
    use_stream: bool = False,
) -> dict[str, Any]:
    load_admin_env_files()
    base = base.rstrip("/")
    concurrency = max(1, min(int(concurrency), MAX_CONCURRENCY))
    per_user = max(1, int(per_user))
    techs = list(techniques or DEFAULT_TECHNIQUES)[:3]
    wid = wave_id or _new_wave_id()
    web_base = web_origin_from_api_base(base, override=web)

    health = wait_health(base, tries=15, sleep_s=2.0)
    token = login_admin(base)
    if dry_run:
        # Smoke del front también en dry-run (1 hit index + health proxy)
        front_probe: dict[str, Any] | None = None
        if with_front:
            front_probe = run_front_stress(
                web=web_base,
                concurrency=1,
                rounds=1,
                timeout=min(front_timeout, 30.0),
                include_proxy_health=True,
            )
        return {
            "wave_id": wid,
            "dry_run": True,
            "health": {
                "ok": health.get("ok"),
                "db_ok": health.get("db_ok"),
                "redis_ok": health.get("redis_ok"),
                "release": health.get("release"),
            },
            "login": "OK",
            "web": web_base,
            "front": front_probe,
            "summary": None,
            "workers": [],
        }

    if concurrency >= CONFIRM_AT and not yes:
        print(
            f"AVISO: concurrency={concurrency} puede degradar el VPS y consumir cuota LLM.",
            file=sys.stderr,
        )
        ans = input("Escribí YES para continuar: ").strip()
        if ans != "YES":
            raise RuntimeError("Abortado por el usuario (confirmación ≠ YES)")

    print(
        f"=== Dual stress {wid} api+front concurrency={concurrency} "
        f"api={base} web={web_base} with_front={with_front} ==="
    )
    t0 = time.perf_counter()
    api_part: dict[str, Any] = {"summary": None, "workers": []}
    front_part: dict[str, Any] | None = None

    if with_front:
        # Front y API en paralelo (misma oleada temporal).
        with ThreadPoolExecutor(max_workers=2) as top:
            api_fut = top.submit(
                _run_api_wave,
                base=base,
                token=token,
                wave_id=wid,
                concurrency=concurrency,
                per_user=per_user,
                techniques=techs,
                timeout=timeout,
                use_stream=use_stream,
            )
            front_fut = top.submit(
                run_front_stress,
                web=web_base,
                concurrency=concurrency,
                rounds=front_rounds,
                timeout=front_timeout,
                include_proxy_health=True,
            )
            api_part = api_fut.result()
            front_part = front_fut.result()
    else:
        api_part = _run_api_wave(
            base=base,
            token=token,
            wave_id=wid,
            concurrency=concurrency,
            per_user=per_user,
            techniques=techs,
            timeout=timeout,
            use_stream=use_stream,
        )

    # Health post-oleada (mid/post para SLO).
    try:
        health_after = wait_health(base, tries=3, sleep_s=1.0)
    except Exception:
        health_after = health

    elapsed = time.perf_counter() - t0
    summary = api_part.get("summary") or {}
    summary["dual_elapsed_s"] = round(elapsed, 2)
    summary["with_front"] = with_front
    summary["use_stream"] = use_stream
    if front_part and front_part.get("summary"):
        summary["front_error_rate"] = front_part["summary"].get("error_rate")
        summary["front_hits_ok"] = front_part["summary"].get("hits_ok")
        summary["front_hits_total"] = front_part["summary"].get("hits_total")
        summary["front_p95_ms"] = front_part["summary"].get("p95_ms")

    return {
        "wave_id": wid,
        "dry_run": False,
        "base": base,
        "web": web_base,
        "techniques": techs,
        "use_stream": use_stream,
        "health": {
            "ok": health.get("ok"),
            "db_ok": health.get("db_ok"),
            "redis_ok": health.get("redis_ok"),
            "release": health.get("release"),
        },
        "health_after": {
            "ok": health_after.get("ok"),
            "db_ok": health_after.get("db_ok"),
            "redis_ok": health_after.get("redis_ok"),
            "release": health_after.get("release"),
        },
        "summary": summary,
        "workers": api_part.get("workers") or [],
        "front": front_part,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Oleada de estrés pre-público (pico 25–50)")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", DEFAULT_BASE))
    p.add_argument("--concurrency", type=int, default=30)
    p.add_argument("--per-user", type=int, default=3)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    p.add_argument("--wave-id", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", "-y", action="store_true", help="Sin confirmación interactiva")
    p.add_argument("--web", default=None, help="Origen del front (default: deriva de --base)")
    p.add_argument(
        "--api-only",
        action="store_true",
        help="No estresar el frontend en paralelo",
    )
    p.add_argument("--front-rounds", type=int, default=2)
    p.add_argument(
        "--stream",
        action="store_true",
        help="Usar POST /v1/compare/stream (alineado a la UI) en lugar del sync",
    )
    p.add_argument(
        "--error-rate-max",
        type=float,
        default=0.05,
        help="Umbral PASS standalone (default 0.05; perfiles lo sobreescriben vía run_prepublic)",
    )
    p.add_argument(
        "--out",
        default=str(_HERE / "last_stress_report.json"),
        help="Ruta del reporte JSON",
    )
    args = p.parse_args()
    try:
        report = run_stress(
            base=args.base,
            concurrency=args.concurrency,
            per_user=args.per_user,
            wave_id=args.wave_id,
            timeout=args.timeout,
            dry_run=args.dry_run,
            yes=args.yes,
            web=args.web,
            with_front=not args.api_only,
            front_rounds=args.front_rounds,
            use_stream=args.stream,
        )
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    path = Path(args.out)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"reporte: {path}")
    if report.get("dry_run"):
        return 0
    summary = report.get("summary") or {}
    err = float(summary["error_rate"]) if "error_rate" in summary else 1.0
    return 0 if err <= float(args.error_rate_max) and summary.get("turns_ok", 0) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
