"""CLI modular de journeys de usuario nuevo.

Ejemplos:
  # uno solo
  py -3 prototipo/deploy/scripts/tests/personas/run.py --personas continuo -y

  # los tres en paralelo (saturar)
  py -3 .../personas/run.py --personas all --mode parallel -y

  # continuo + abandono, escalonados cada 90s
  py -3 .../personas/run.py --personas continuo,abandono --mode stagger --stagger-s 90 -y

  # 2 copias de cada persona en paralelo (6 usuarios)
  py -3 .../personas/run.py --personas all --copies 2 --mode parallel -y

  # dry corto (3 gold, pausa 5s)
  py -3 .../personas/run.py --personas partes --gold-n 3 --pause-s 5 -y
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_LIB = _HERE.parent / "lib"
for _p in (_LIB, _HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from http_client import (  # noqa: E402
    DEFAULT_BASE,
    DEFAULT_TIMEOUT,
    load_admin_env_files,
    login_admin,
    wait_health,
)
from models import (  # noqa: E402
    PersonaRunResult,
    apply_overrides,
    resolve_personas,
    run_persona,
)
from wave_exclude import exclude_wave_participants  # noqa: E402

RESULTS = _HERE / "results"


def _run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _result_dict(r: PersonaRunResult) -> dict[str, Any]:
    return asdict(r)


def main() -> int:
    p = argparse.ArgumentParser(
        description="Journeys modulares: continuo | partes | abandono (1, N o all)"
    )
    p.add_argument(
        "--personas",
        default="all",
        help="continuo | partes | abandono | csv | all",
    )
    p.add_argument(
        "--mode",
        choices=("serial", "parallel", "stagger"),
        default="serial",
        help="serial=uno tras otro; parallel=a la vez; stagger=arranques espaciados",
    )
    p.add_argument(
        "--stagger-s",
        type=float,
        default=60.0,
        help="Segundos entre arranques en mode=stagger",
    )
    p.add_argument(
        "--copies",
        type=int,
        default=1,
        help="Réplicas de cada persona seleccionada (p.ej. 3×all = 9 usuarios)",
    )
    p.add_argument("--base", default=DEFAULT_BASE)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    p.add_argument("--gold-n", type=int, default=0, help="Override total gold (0=default)")
    p.add_argument("--pause-s", type=float, default=-1.0, help="Override pausa partes (-1=default)")
    p.add_argument("--stop-after", type=int, default=0, help="Override gold para abandono")
    p.add_argument("--chunks", default="", help="Override chunks CSV, ej. 2,2,1")
    p.add_argument("--exclude", action="store_true", help="Excluir pids al terminar")
    p.add_argument("-y", "--yes", action="store_true")
    p.add_argument("--out", default="", help="JSON de salida (default results/journeys-<id>.json)")
    args = p.parse_args()

    if not args.yes:
        print("Pasá -y para confirmar (consume cuota LLM).", file=sys.stderr)
        return 2

    try:
        specs = resolve_personas(args.personas)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    pause_override = None if args.pause_s < 0 else float(args.pause_s)
    gold_override = int(args.gold_n) if args.gold_n > 0 else None
    stop_override = int(args.stop_after) if args.stop_after > 0 else None
    chunks_override = args.chunks.strip() or None

    jobs: list[tuple[Any, int, int]] = []
    slot = 0
    for spec in specs:
        tuned = apply_overrides(
            spec,
            gold_n=gold_override,
            pause_s=pause_override,
            stop_after=stop_override if spec.abandon else None,
            chunks=chunks_override,
        )
        for copy_i in range(max(1, int(args.copies))):
            jobs.append((tuned, copy_i, slot))
            slot += 1

    load_admin_env_files()
    base = str(args.base).rstrip("/")
    wait_health(base, tries=10, sleep_s=3.0)
    token = login_admin(base)
    rid = _run_id()
    RESULTS.mkdir(parents=True, exist_ok=True)

    print(
        f"=== personas run_id={rid} mode={args.mode} jobs={len(jobs)} "
        f"personas={[s.name for s, _, _ in jobs]} ==="
    )

    results: list[PersonaRunResult] = []

    def _launch(spec: Any, copy_i: int, slot_i: int) -> PersonaRunResult:
        print(f"  start persona={spec.name} copy={copy_i} slot={slot_i} chunks={spec.chunks}")
        return run_persona(
            spec=spec,
            base=base,
            token=token,
            run_id=rid,
            slot=slot_i,
            timeout=float(args.timeout),
            copy_i=copy_i,
        )

    t0 = time.perf_counter()
    if args.mode == "serial":
        for spec, copy_i, slot_i in jobs:
            results.append(_launch(spec, copy_i, slot_i))
    elif args.mode == "parallel":
        with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as pool:
            futs = {
                pool.submit(_launch, spec, copy_i, slot_i): (spec.name, copy_i)
                for spec, copy_i, slot_i in jobs
            }
            for fut in as_completed(futs):
                results.append(fut.result())
    else:  # stagger
        with ThreadPoolExecutor(max_workers=max(1, len(jobs))) as pool:
            futs = []
            for i, (spec, copy_i, slot_i) in enumerate(jobs):
                if i > 0:
                    delay = float(args.stagger_s)
                    print(f"  stagger wait {delay}s before next…")
                    time.sleep(delay)
                futs.append(pool.submit(_launch, spec, copy_i, slot_i))
            for fut in as_completed(futs):
                results.append(fut.result())

    elapsed = round(time.perf_counter() - t0, 2)
    results.sort(key=lambda r: (r.persona, r.copy_i))

    if args.exclude:
        pids = [r.participant_id for r in results if r.participant_id]
        try:
            exclude_wave_participants(
                base=base,
                token=token,
                participant_ids=pids,
                wave_id=f"persona-{rid}",
                reason=f"persona journeys {rid}",
            )
        except Exception as exc:
            print(f"exclude_warn: {exc}", file=sys.stderr)

    report = {
        "schema": "tesis.tests.persona_journeys.v1",
        "run_id": rid,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base": base,
        "mode": args.mode,
        "stagger_s": args.stagger_s if args.mode == "stagger" else None,
        "copies": args.copies,
        "elapsed_s": elapsed,
        "counts": {
            "jobs": len(results),
            "ok": sum(1 for r in results if r.ok),
            "err": sum(1 for r in results if not r.ok),
        },
        "results": [_result_dict(r) for r in results],
    }
    out = Path(args.out) if args.out else RESULTS / f"journeys-{rid}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for r in results:
        flag = "OK" if r.ok else "FAIL"
        print(
            f"  [{flag}] {r.persona}#{r.copy_i} pid={r.participant_id} "
            f"gold={r.gold_done}/{r.expected_gold} status={r.observed_status} "
            f"wall={r.wall_s}s err={len(r.errors)}"
        )
    print(
        f"RESULT ok={report['counts']['ok']}/{report['counts']['jobs']} "
        f"elapsed_s={elapsed} out={out}"
    )
    return 0 if report["counts"]["err"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
