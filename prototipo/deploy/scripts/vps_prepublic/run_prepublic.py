"""Orquestador pre-público: baseline → stress pico → integridad → veredicto.

Uso canónico (VPS):

  py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py \\
    --base https://tesis.ibstudiosoluciones.cloud/api \\
    --concurrency 30 --per-user 3 --profile peak -y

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
from data_integrity import check_integrity, fetch_tables  # noqa: E402
from stress_wave import MAX_CONCURRENCY, run_stress  # noqa: E402

PROFILES: dict[str, dict[str, Any]] = {
    "smoke": {
        "concurrency": 2,
        "per_user": 1,
        "error_rate_max": 0.0,
        "durable_sleep": 0.0,
    },
    "peak": {
        "concurrency": 30,
        "per_user": 3,
        "error_rate_max": 0.05,
        "durable_sleep": 5.0,
    },
    "peak50": {
        "concurrency": 50,
        "per_user": 2,
        "error_rate_max": 0.08,
        "durable_sleep": 5.0,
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
    p.add_argument("--front-rounds", type=int, default=2)
    p.add_argument("--front-error-rate-max", type=float, default=0.05)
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
    durable = (
        args.durable_sleep
        if args.durable_sleep is not None
        else float(prof["durable_sleep"])
    )
    concurrency = max(1, min(concurrency, MAX_CONCURRENCY))

    print(
        f"=== Pre-público profile={args.profile} concurrency={concurrency} "
        f"per_user={per_user} base={args.base.rstrip('/')} "
        f"dual_front={not args.api_only} ==="
    )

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
        )
    except Exception as exc:
        print(f"FAIL: stress: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        report = {
            "verdict": "PASS",
            "profile": args.profile,
            "dry_run": True,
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
    front_ok = True if args.api_only else front_err <= float(args.front_error_rate_max)
    stress_ok = api_ok and front_ok
    integrity_ok = bool(integrity.get("ok"))
    verdict = "PASS" if stress_ok and integrity_ok else "FAIL"

    report = {
        "verdict": verdict,
        "profile": args.profile,
        "base": args.base.rstrip("/"),
        "web": stress.get("web"),
        "thresholds": {
            "error_rate_max": err_max,
            "front_error_rate_max": float(args.front_error_rate_max),
            "durable_sleep_s": durable,
        },
        "wave_id": stress.get("wave_id"),
        "participant_ids": summary.get("participant_ids") or [],
        "baseline": {"counts": before.get("counts"), "ok": before.get("ok")},
        "stress_ok": stress_ok,
        "api_ok": api_ok,
        "front_ok": front_ok,
        "stress": {
            "summary": summary,
            "health": stress.get("health"),
            "techniques": stress.get("techniques"),
            "workers": stress.get("workers"),
            "front": stress.get("front"),
        },
        "integrity_ok": integrity_ok,
        "integrity": integrity,
    }
    Path(args.out).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(
        f"api_ok={api_ok} err_rate={err_rate}<={err_max} "
        f"front_ok={front_ok} front_err={front_err} "
        f"integrity_ok={integrity_ok} losses={len(integrity.get('losses') or [])}"
    )
    if not integrity_ok:
        for f in integrity.get("findings") or []:
            if not f.get("ok"):
                print(f"  integrity FAIL [{f.get('check')}]: {f.get('detail')}")
    print(f"VEREDICTO: {verdict}")
    print(f"reporte: {args.out}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
