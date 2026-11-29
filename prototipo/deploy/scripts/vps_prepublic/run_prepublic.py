"""Orquestador pre-público: baseline → stress pico → integridad → veredicto.

Uso canónico (VPS):

  py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py \\
    --base https://tesis.ibstudiosoluciones.cloud/api \\
    --concurrency 30 --per-user 3 --profile peak -y

Escalera de capacidad:

  py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py \\
    --profile ladder --api-only -y --max-concurrency 20

Smoke local:

  py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py \\
    --base http://localhost:8000 --concurrency 2 --per-user 1 --profile smoke -y
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from _http import (  # noqa: E402
    DEFAULT_BASE,
    DEFAULT_TIMEOUT,
    load_admin_env_files,
    login_admin,
)
from capacity_ladder import LADDER_REPORT, parse_steps, run_ladder  # noqa: E402
from data_integrity import check_integrity, fetch_tables  # noqa: E402
from preflight import run_preflight  # noqa: E402
from slo import CapacitySLO, evaluate_slo  # noqa: E402
from stress_wave import MAX_CONCURRENCY, run_stress  # noqa: E402
from wave_exclude import exclude_wave_participants  # noqa: E402

PROFILES: dict[str, dict[str, Any]] = {
    "smoke": {
        "concurrency": 2,
        "per_user": 1,
        "error_rate_max": 0.0,
        "front_error_rate_max": 0.05,
        "durable_sleep": 0.0,
        "compare_p95_ms_max": 90_000.0,
    },
    "peak": {
        "concurrency": 30,
        "per_user": 3,
        "error_rate_max": 0.05,
        "front_error_rate_max": 0.05,
        "durable_sleep": 5.0,
        "compare_p95_ms_max": 90_000.0,
    },
    "peak50": {
        "concurrency": 50,
        "per_user": 2,
        "error_rate_max": 0.08,
        "front_error_rate_max": 0.08,
        "durable_sleep": 5.0,
        "compare_p95_ms_max": 120_000.0,
    },
    "ladder": {
        "concurrency": 0,
        "per_user": 1,
        "error_rate_max": 0.05,
        "front_error_rate_max": 0.05,
        "durable_sleep": 3.0,
        "compare_p95_ms_max": 90_000.0,
    },
}

REPORT_PATH = _HERE / "last_report.json"


def main() -> int:
    p = argparse.ArgumentParser(description="Kit pre-público VPS: stress + integridad")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", DEFAULT_BASE))
    p.add_argument("--profile", choices=sorted(PROFILES), default="peak")
    p.add_argument("--concurrency", type=int, default=None)
    p.add_argument("--per-user", type=int, default=None)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yes", "-y", action="store_true")
    p.add_argument("--error-rate-max", type=float, default=None)
    p.add_argument("--durable-sleep", type=float, default=None)
    p.add_argument("--web", default=None, help="Origen Angular/nginx (default: deriva de --base)")
    p.add_argument(
        "--api-only",
        action="store_true",
        help="Solo API (sin estrés paralelo del frontend)",
    )
    p.add_argument(
        "--with-front",
        action="store_true",
        help="En profile=ladder, forzar estrés dual API+front (por defecto ladder es api-only)",
    )
    p.add_argument("--front-rounds", type=int, default=2)
    p.add_argument("--front-error-rate-max", type=float, default=None)
    p.add_argument("--stream", action="store_true", help="Compare vía /v1/compare/stream")
    p.add_argument("--p95-max-ms", type=float, default=None)
    p.add_argument("--p95-warn-ms", type=float, default=60_000.0)
    p.add_argument("--p95-hard-ms", type=float, default=120_000.0)
    p.add_argument("--skip-preflight", action="store_true")
    p.add_argument("--exclude-wave", action="store_true", help="Marcar participantes wave como excluded")
    p.add_argument("--no-exclude-wave", action="store_true")
    p.add_argument(
        "--steps",
        default="5,10,15,20,30",
        help="Solo profile=ladder: concurrencias de la escalera",
    )
    p.add_argument("--max-concurrency", type=int, default=None, help="Tope de peldaños (ladder)")
    p.add_argument("--no-host-telemetry", action="store_true")
    p.add_argument("--public-target-n", type=int, default=15)
    p.add_argument("--out", default=str(REPORT_PATH))
    args = p.parse_args()

    loaded = load_admin_env_files()
    if loaded:
        print(f"env loaded: {', '.join(Path(p).name for p in loaded)}")
    prof = dict(PROFILES[args.profile])
    concurrency = (
        args.concurrency if args.concurrency is not None else int(prof["concurrency"])
    )
    per_user = args.per_user if args.per_user is not None else int(prof["per_user"])
    err_max = (
        args.error_rate_max
        if args.error_rate_max is not None
        else float(prof["error_rate_max"])
    )
    front_err_max = (
        float(args.front_error_rate_max)
        if args.front_error_rate_max is not None
        else float(prof.get("front_error_rate_max", 0.05))
    )
    durable = (
        args.durable_sleep
        if args.durable_sleep is not None
        else float(prof["durable_sleep"])
    )
    p95_max = (
        float(args.p95_max_ms)
        if args.p95_max_ms is not None
        else float(prof.get("compare_p95_ms_max", 90_000.0))
    )
    do_exclude = bool(args.exclude_wave) and not args.no_exclude_wave
    if args.profile == "ladder" and not args.no_exclude_wave:
        do_exclude = True

    # --- Ladder mode ---
    if args.profile == "ladder":
        if args.dry_run:
            print("ladder dry-run: solo preflight")
            pf = run_preflight(args.base)
            report = {
                "verdict": "PASS" if pf.get("ok") else "FAIL",
                "profile": "ladder",
                "dry_run": True,
                "preflight": pf,
            }
            Path(args.out).write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"VEREDICTO: {report['verdict']} (dry-run ladder)")
            return 0 if pf.get("ok") else 1

        slo = CapacitySLO(
            error_rate_max=err_max,
            front_error_rate_max=front_err_max,
            compare_p95_ms_max=p95_max,
            compare_p95_ms_warn=float(args.p95_warn_ms),
            compare_p95_ms_hard_fail=float(args.p95_hard_ms),
        )
        ladder_api_only = not args.with_front
        try:
            ladder = run_ladder(
                base=args.base,
                steps=parse_steps(args.steps),
                per_user=per_user if args.per_user is not None else 1,
                timeout=args.timeout,
                yes=args.yes,
                api_only=ladder_api_only,
                use_stream=args.stream,
                host_telemetry=not args.no_host_telemetry,
                exclude_wave=do_exclude,
                public_target_n=args.public_target_n,
                slo=slo,
                durable_sleep=durable,
                max_concurrency=args.max_concurrency,
            )
        except Exception as exc:
            print(f"FAIL: ladder: {exc}", file=sys.stderr)
            return 2

        Path(args.out).write_text(
            json.dumps(
                {
                    "verdict": "PASS"
                    if (ladder.get("capacity_report") or {}).get("n_max") is not None
                    else "FAIL",
                    "profile": "ladder",
                    "base": args.base.rstrip("/"),
                    "ladder": ladder,
                    "capacity_report": ladder.get("capacity_report"),
                    "capacity_report_paths": ladder.get("capacity_report_paths"),
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )
        # Also persist canonical ladder file
        LADDER_REPORT.write_text(
            json.dumps(ladder, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        cap = ladder.get("capacity_report") or {}
        print(f"VEREDICTO: {cap.get('verdict')} N_max={cap.get('n_max')} N_rec={cap.get('n_recommended_public')}")
        print(f"reporte: {args.out}")
        return 0 if cap.get("n_max") is not None else 1

    concurrency = max(1, min(concurrency, MAX_CONCURRENCY))

    print(
        f"=== Pre-público profile={args.profile} concurrency={concurrency} "
        f"per_user={per_user} base={args.base.rstrip('/')} "
        f"dual_front={not args.api_only} stream={args.stream} ==="
    )

    if not args.skip_preflight:
        try:
            preflight = run_preflight(args.base)
        except Exception as exc:
            print(f"FAIL: preflight: {exc}", file=sys.stderr)
            return 2
        print(
            f"preflight ok={preflight.get('ok')} degraded={preflight.get('degraded')} "
            f"markers={preflight.get('degraded_markers')}"
        )
        if not preflight.get("ok"):
            report = {
                "verdict": "FAIL",
                "profile": args.profile,
                "preflight": preflight,
                "reason": "preflight FAIL",
            }
            Path(args.out).write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print("VEREDICTO: FAIL (preflight)")
            return 1
    else:
        preflight = {"ok": True, "skipped": True}

    try:
        token = login_admin(args.base)
        before = fetch_tables(args.base, token)
        print(f"baseline tables ok={before.get('ok')} counts={before.get('counts')}")
    except Exception as exc:
        print(f"FAIL: baseline/login: {exc}", file=sys.stderr)
        return 2

    try:
        stress = run_stress(
            base=args.base,
            concurrency=concurrency,
            per_user=per_user,
            timeout=args.timeout,
            dry_run=args.dry_run,
            yes=args.yes,
            web=args.web,
            with_front=not args.api_only,
            front_rounds=args.front_rounds,
            use_stream=args.stream,
        )
    except Exception as exc:
        print(f"FAIL: stress: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        report = {
            "verdict": "PASS",
            "profile": args.profile,
            "dry_run": True,
            "preflight": preflight,
            "baseline": {"counts": before.get("counts"), "ok": before.get("ok")},
            "stress": stress,
            "integrity": None,
        }
        Path(args.out).write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("VEREDICTO: PASS (dry-run)")
        print(f"reporte: {args.out}")
        return 0

    try:
        integrity = check_integrity(
            base=args.base,
            token=token,
            before_tables=before,
            stress=stress,
            durable_sleep_s=durable,
        )
    except Exception as exc:
        print(f"FAIL: integrity: {exc}", file=sys.stderr)
        return 2

    summary = stress.get("summary") or {}
    err_rate = (
        float(summary["error_rate"]) if "error_rate" in summary else 1.0
    )
    api_ok = err_rate <= err_max and int(summary.get("turns_ok") or 0) > 0
    front_summary = ((stress.get("front") or {}).get("summary")) or {}
    if args.api_only:
        front_err = 0.0
    elif "error_rate" in front_summary:
        front_err = float(front_summary["error_rate"])
    else:
        front_err = 1.0
    front_ok = True if args.api_only else front_err <= front_err_max
    stress_ok = api_ok and front_ok
    integrity_ok = bool(integrity.get("ok"))

    slo = CapacitySLO(
        error_rate_max=err_max,
        front_error_rate_max=front_err_max,
        compare_p95_ms_max=p95_max,
        compare_p95_ms_warn=float(args.p95_warn_ms),
        compare_p95_ms_hard_fail=float(args.p95_hard_ms),
    )
    # Para evaluate_slo con dual: inyectar front_error_rate en summary si falta
    slo_summary = dict(summary)
    if not args.api_only and "front_error_rate" not in slo_summary:
        slo_summary["front_error_rate"] = front_err
    slo_result = evaluate_slo(
        summary=slo_summary,
        integrity_ok=integrity_ok,
        health=stress.get("health_after") or stress.get("health"),
        host={},  # oleada fija no muestrea host (usar profile=ladder)
        slo=slo,
        api_only=args.api_only,
    )
    slo_ok = bool(slo_result.get("ok"))
    verdict = "PASS" if stress_ok and integrity_ok and slo_ok else "FAIL"

    exclude_info = None
    if do_exclude:
        pids = list(summary.get("participant_ids") or [])
        if pids:
            try:
                exclude_info = exclude_wave_participants(
                    base=args.base,
                    token=token,
                    participant_ids=pids,
                    wave_id=stress.get("wave_id"),
                )
            except Exception as exc:
                exclude_info = {"ok": False, "error": str(exc)[:200]}

    report = {
        "verdict": verdict,
        "profile": args.profile,
        "base": args.base.rstrip("/"),
        "web": stress.get("web"),
        "preflight": preflight,
        "thresholds": {
            "error_rate_max": err_max,
            "front_error_rate_max": front_err_max,
            "durable_sleep_s": durable,
            "compare_p95_ms_max": p95_max,
            "compare_p95_ms_warn": float(args.p95_warn_ms),
            "compare_p95_ms_hard_fail": float(args.p95_hard_ms),
        },
        "slo": slo_result,
        "wave_id": stress.get("wave_id"),
        "participant_ids": summary.get("participant_ids") or [],
        "baseline": {"counts": before.get("counts"), "ok": before.get("ok")},
        "stress_ok": stress_ok,
        "api_ok": api_ok,
        "front_ok": front_ok,
        "slo_ok": slo_ok,
        "stress": {
            "summary": summary,
            "health": stress.get("health"),
            "health_after": stress.get("health_after"),
            "techniques": stress.get("techniques"),
            "use_stream": stress.get("use_stream"),
            "workers": stress.get("workers"),
            "front": stress.get("front"),
        },
        "integrity_ok": integrity_ok,
        "integrity": integrity,
        "wave_exclude": exclude_info,
    }
    Path(args.out).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(
        f"api_ok={api_ok} err_rate={err_rate}<={err_max} "
        f"front_ok={front_ok} front_err={front_err} "
        f"slo_ok={slo_ok} reasons={slo_result.get('reasons')} "
        f"integrity_ok={integrity_ok} losses={len(integrity.get('losses') or [])}"
    )
    if slo_result.get("warnings"):
        print(f"slo warnings: {slo_result.get('warnings')}")
    if not integrity_ok:
        for f in integrity.get("findings") or []:
            if not f.get("ok"):
                print(f"  integrity FAIL [{f.get('check')}]: {f.get('detail')}")
    print(f"VEREDICTO: {verdict}")
    print(f"reporte: {args.out}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
