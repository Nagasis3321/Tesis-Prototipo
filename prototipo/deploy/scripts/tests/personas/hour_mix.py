"""Simulación 1 h: 3× continuo + 3× partes + 3× abandono con solapes y solos.

Agenda (minutos desde t0) — 9 usuarios:

  0'   continuo#0 + partes#0 + abandono#0     ← simultáneos (3)
 10'   continuo#1                              ← solo
 18'   partes#1 + abandono#1                   ← dúo
 28'   continuo#2                              ← solo
 38'   abandono#2                              ← solo
 45'   partes#2                                ← solo (cierra la hora)

Durante la corrida muestrea CPU/RAM (docker stats local o SSH; TESIS_HOST_SAMPLE_MODE).

Uso:
  $env:TESIS_HOST_SAMPLE_MODE='auto'
  $env:TESIS_VPS_SSH='isaac@189.24.33.28'
  $env:TESIS_VPS_SSH_KEY="$env:USERPROFILE\\.ssh\\id_ed25519_kvm8"
  py -3 prototipo/deploy/scripts/tests/personas/hour_mix.py `
    --base https://tesis.ibstudio.tech/api -y
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_LIB = _HERE.parent / "lib"
for _p in (_LIB, _HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from host_telemetry import HostSampler  # noqa: E402
from http_client import (  # noqa: E402
    DEFAULT_BASE,
    DEFAULT_TIMEOUT,
    load_admin_env_files,
    login_admin,
    wait_health,
)
from models import (  # noqa: E402
    PERSONA_REGISTRY,
    PersonaRunResult,
    apply_overrides,
    run_persona,
)
from wave_exclude import exclude_wave_participants  # noqa: E402

RESULTS = _HERE / "results"

# (start_offset_s, persona, copy_i)
DEFAULT_SCHEDULE: list[tuple[int, str, int]] = [
    (0, "continuo", 0),
    (0, "partes", 0),
    (0, "abandono", 0),
    (10 * 60, "continuo", 1),
    (18 * 60, "partes", 1),
    (18 * 60, "abandono", 1),
    (28 * 60, "continuo", 2),
    (38 * 60, "abandono", 2),
    (45 * 60, "partes", 2),
]

PERSONA_ORDER = ("continuo", "partes", "abandono")


def build_stress_schedule(
    *,
    copies: int,
    wave_every_min: float,
    per_wave: int,
    horizon_min: float,
) -> list[tuple[int, str, int]]:
    """Olas sostenidas: cada wave_every_min arranca per_wave de cada tipo a la vez.

    Ej. copies=5, wave_every=5, per_wave=2 → 5 olas × 6 usuarios = 30 journeys,
    con solape alto (partes sigue vivo cuando entra la siguiente ola).
    """
    copies = max(1, int(copies))
    per_wave = max(1, int(per_wave))
    step_s = max(60.0, float(wave_every_min) * 60.0)
    horizon_s = max(60.0, float(horizon_min) * 60.0)
    sched: list[tuple[int, str, int]] = []
    copy_i = 0
    wave = 0
    while copy_i < copies:
        t = int(wave * step_s)
        if t > horizon_s:
            break
        for _ in range(per_wave):
            if copy_i >= copies:
                break
            for name in PERSONA_ORDER:
                sched.append((t, name, copy_i))
            copy_i += 1
        wave += 1
    return sched


def _run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _active_windows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cuántos journeys activos por instante de start/end (cobertura simultánea)."""
    marks: list[tuple[float, int]] = []
    for ev in events:
        marks.append((float(ev["t_start_s"]), 1))
        marks.append((float(ev["t_end_s"]), -1))
    marks.sort(key=lambda x: (x[0], -x[1]))
    cur = 0
    out: list[dict[str, Any]] = []
    for t, d in marks:
        cur += d
        out.append({"t_s": round(t, 1), "active": cur})
    return out


def main() -> int:
    p = argparse.ArgumentParser(
        description="Mix 1h de personas (baseline o stress sostenido)"
    )
    p.add_argument("--base", default=DEFAULT_BASE)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    p.add_argument(
        "--profile",
        choices=("baseline", "stress"),
        default="baseline",
        help="baseline=agenda 9 usuarios; stress=olas repetidas de los 3 tipos",
    )
    p.add_argument(
        "--copies",
        type=int,
        default=5,
        help="[stress] cuántas réplicas de cada persona (olas hasta cubrir)",
    )
    p.add_argument(
        "--wave-every-min",
        type=float,
        default=5.0,
        help="[stress] minutos entre olas",
    )
    p.add_argument(
        "--per-wave",
        type=int,
        default=2,
        help="[stress] cuántos de cada tipo arrancan juntos por ola",
    )
    p.add_argument(
        "--pause-s",
        type=float,
        default=-1.0,
        help="Pausa partes (−1=180 baseline / 90 stress)",
    )
    p.add_argument(
        "--gold-n",
        type=int,
        default=0,
        help="Override gold total (0=protocolo real 10/5). Usar 3 solo en dry.",
    )
    p.add_argument(
        "--likert",
        action="store_true",
        help="Likert tras cada gold (realista pero satura API/session_bundle; off por defecto)",
    )
    p.add_argument("--horizon-min", type=float, default=60.0, help="Horizonte de agenda")
    p.add_argument("--sample-every", type=float, default=20.0, help="Telemetría VPS cada N s")
    p.add_argument("--exclude", action="store_true", default=True)
    p.add_argument("--no-exclude", action="store_true")
    p.add_argument("-y", "--yes", action="store_true")
    p.add_argument("--out", default="")
    args = p.parse_args()
    if not args.yes:
        print("Pasá -y para confirmar (≈1 h, cuota LLM real).", file=sys.stderr)
        return 2

    load_admin_env_files()
    base = str(args.base).rstrip("/")
    wait_health(base, tries=20, sleep_s=2.0)
    token = login_admin(base)
    rid = _run_id()
    RESULTS.mkdir(parents=True, exist_ok=True)

    horizon_s = max(60.0, float(args.horizon_min) * 60.0)
    if args.pause_s < 0:
        pause_s = 90.0 if args.profile == "stress" else 180.0
    else:
        pause_s = float(args.pause_s)

    if args.profile == "stress":
        schedule = build_stress_schedule(
            copies=int(args.copies),
            wave_every_min=float(args.wave_every_min),
            per_wave=int(args.per_wave),
            horizon_min=float(args.horizon_min),
        )
    else:
        schedule = [(t, name, copy) for t, name, copy in DEFAULT_SCHEDULE if t <= horizon_s]
    gold_override = int(args.gold_n) if args.gold_n > 0 else None

    specs_by_job: list[dict[str, Any]] = []
    slot = 0
    for offset_s, name, copy_i in schedule:
        base_spec = PERSONA_REGISTRY[name]
        spec = apply_overrides(
            base_spec,
            gold_n=gold_override,
            pause_s=pause_s if name == "partes" else 0.0,
            stop_after=None,
        )
        if name == "abandono" and gold_override:
            spec = apply_overrides(
                base_spec,
                gold_n=None,
                stop_after=max(1, gold_override // 2 or 1),
            )
        # Likert off por defecto: 3 concurrentes + likert saturan API (session_bundle).
        spec = replace(spec, do_likert=bool(args.likert))
        specs_by_job.append(
            {
                "offset_s": offset_s,
                "persona": name,
                "copy_i": copy_i,
                "slot": slot,
                "spec": spec,
            }
        )
        slot += 1

    print(
        f"=== hour_mix run_id={rid} profile={args.profile} jobs={len(specs_by_job)} "
        f"horizon_min={args.horizon_min} pause_partes={pause_s}s "
        f"copies={args.copies} wave_every={args.wave_every_min}m "
        f"per_wave={args.per_wave} ==="
    )
    for j in specs_by_job:
        print(
            f"  @{j['offset_s']//60:02.0f}m{j['offset_s']%60:02.0f}s  "
            f"{j['persona']}#{j['copy_i']} chunks={j['spec'].chunks}"
        )

    sampler = HostSampler(interval_s=float(args.sample_every))
    sampler.start()
    t0 = time.perf_counter()
    results: list[PersonaRunResult] = []
    timeline: list[dict[str, Any]] = []
    lock = threading.Lock()

    def _worker(job: dict[str, Any]) -> PersonaRunResult:
        delay = float(job["offset_s"])
        if delay > 0:
            time.sleep(delay)
        started = time.perf_counter() - t0
        print(
            f"  >> START {job['persona']}#{job['copy_i']} "
            f"at +{started/60:.1f}m slot={job['slot']}",
            flush=True,
        )
        res = run_persona(
            spec=job["spec"],
            base=base,
            token=token,
            run_id=rid,
            slot=int(job["slot"]),
            timeout=float(args.timeout),
            copy_i=int(job["copy_i"]),
        )
        ended = time.perf_counter() - t0
        with lock:
            timeline.append(
                {
                    "persona": job["persona"],
                    "copy_i": job["copy_i"],
                    "slot": job["slot"],
                    "planned_offset_s": job["offset_s"],
                    "t_start_s": round(started, 1),
                    "t_end_s": round(ended, 1),
                    "ok": res.ok,
                    "participant_id": res.participant_id,
                    "gold_done": res.gold_done,
                    "expected_gold": res.expected_gold,
                    "observed_status": res.observed_status,
                    "errors": list(res.errors),
                }
            )
        flag = "OK" if res.ok else "FAIL"
        print(
            f"  << {flag} {job['persona']}#{job['copy_i']} "
            f"pid={res.participant_id} gold={res.gold_done}/{res.expected_gold} "
            f"status={res.observed_status} wall={res.wall_s}s "
            f"(ended +{ended/60:.1f}m)",
            flush=True,
        )
        return res

    futs: list[Future[PersonaRunResult]] = []
    with ThreadPoolExecutor(max_workers=max(1, len(specs_by_job))) as pool:
        for job in specs_by_job:
            futs.append(pool.submit(_worker, job))
        for fut in futs:
            results.append(fut.result())

    elapsed = round(time.perf_counter() - t0, 2)
    host = sampler.stop()

    do_exclude = bool(args.exclude) and not bool(args.no_exclude)
    if do_exclude:
        pids = [r.participant_id for r in results if r.participant_id]
        try:
            exclude_wave_participants(
                base=base,
                token=token,
                participant_ids=pids,
                wave_id=f"hour-mix-{rid}",
                reason=f"hour_mix {rid}",
            )
        except Exception as exc:
            print(f"exclude_warn: {exc}", file=sys.stderr)

    by_persona: dict[str, dict[str, Any]] = {}
    for r in results:
        bucket = by_persona.setdefault(
            r.persona, {"n": 0, "ok": 0, "gold_done": [], "wall_s": [], "statuses": []}
        )
        bucket["n"] += 1
        bucket["ok"] += 1 if r.ok else 0
        bucket["gold_done"].append(r.gold_done)
        bucket["wall_s"].append(r.wall_s)
        bucket["statuses"].append(r.observed_status)

    max_active = 0
    for w in _active_windows(timeline):
        max_active = max(max_active, int(w["active"]))

    report = {
        "schema": "tesis.tests.persona_hour_mix.v1",
        "run_id": rid,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base": base,
        "horizon_min": args.horizon_min,
        "profile": args.profile,
        "copies": args.copies if args.profile == "stress" else None,
        "wave_every_min": args.wave_every_min if args.profile == "stress" else None,
        "per_wave": args.per_wave if args.profile == "stress" else None,
        "pause_partes_s": pause_s,
        "gold_n_override": gold_override,
        "elapsed_s": elapsed,
        "schedule": [
            {
                "offset_s": j["offset_s"],
                "persona": j["persona"],
                "copy_i": j["copy_i"],
                "chunks": list(j["spec"].chunks),
            }
            for j in specs_by_job
        ],
        "counts": {
            "jobs": len(results),
            "ok": sum(1 for r in results if r.ok),
            "err": sum(1 for r in results if not r.ok),
            "max_concurrent": max_active,
        },
        "by_persona": by_persona,
        "timeline": sorted(timeline, key=lambda x: x["t_start_s"]),
        "concurrency": _active_windows(timeline),
        "host": host,
        "results": [asdict(r) for r in results],
    }

    out = Path(args.out) if args.out else RESULTS / f"hour_mix-{rid}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md = out.with_suffix(".md")
    md.write_text(_to_md(report), encoding="utf-8")

    print(
        f"RESULT ok={report['counts']['ok']}/{report['counts']['jobs']} "
        f"max_concurrent={max_active} elapsed_min={elapsed/60:.1f} "
        f"cpu_norm_p95={host.get('cpu_norm_p95')} mem_pct_p95={host.get('mem_pct_p95')}"
    )
    print(f"report_json={out}")
    print(f"report_md={md}")
    return 0 if report["counts"]["err"] == 0 else 1


def _to_md(report: dict[str, Any]) -> str:
    c = report["counts"]
    host = report.get("host") or {}
    lines = [
        f"# Hour mix `{report['run_id']}`",
        "",
        f"- Base: `{report['base']}`",
        f"- Elapsed: **{report['elapsed_s']/60:.1f} min**",
        f"- OK: **{c['ok']}/{c['jobs']}** · max concurrent: **{c['max_concurrent']}**",
        f"- Partes pause: {report.get('pause_partes_s')}s",
        "",
        "## Agenda ejecutada",
        "",
        "| +min | persona | gold | status | ok | wall_s |",
        "|------|---------|------|--------|----|--------|",
    ]
    for row in report.get("timeline") or []:
        lines.append(
            f"| {row['t_start_s']/60:.1f}–{row['t_end_s']/60:.1f} | "
            f"{row['persona']}#{row['copy_i']} | "
            f"{row['gold_done']}/{row['expected_gold']} | "
            f"{row.get('observed_status')} | "
            f"{'yes' if row.get('ok') else 'NO'} | "
            f"{row['t_end_s']-row['t_start_s']:.0f} |"
        )
    lines += [
        "",
        "## VPS",
        "",
        f"- samples: {host.get('n_samples')}",
        f"- cpu_norm p50/p95/max: {host.get('cpu_norm_p50')} / "
        f"{host.get('cpu_norm_p95')} / {host.get('cpu_norm_max_seen')}",
        f"- mem_pct p95/max: {host.get('mem_pct_p95')} / {host.get('mem_pct_max_seen')}",
        f"- api restarts: {host.get('restart_count_end')}",
        "",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
