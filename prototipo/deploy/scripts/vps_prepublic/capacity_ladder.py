"""Escalera de capacidad: 5→10→15→20→30 con STOP por SLO / health / CPU.

Uso:

  py -3 prototipo/deploy/scripts/vps_prepublic/capacity_ladder.py \\
    --base https://tesis.ibstudiosoluciones.cloud/api --api-only -y

Confirmá peldaños ≥30 (costo LLM) con --max-concurrency / -y consciente.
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
from capacity_report import write_capacity_report  # noqa: E402
from data_integrity import check_integrity, fetch_tables  # noqa: E402
from host_telemetry import HostSampler  # noqa: E402
from preflight import run_preflight  # noqa: E402
from slo import CapacitySLO, error_rate_max_for_concurrency, evaluate_slo  # noqa: E402
from stress_wave import CONFIRM_AT, MAX_CONCURRENCY, run_stress  # noqa: E402
from wave_exclude import exclude_wave_participants  # noqa: E402

DEFAULT_STEPS = (5, 10, 15, 20, 30)
LADDER_REPORT = _HERE / "last_ladder_report.json"
COSTLY_AT = 30


def parse_steps(raw: str | None) -> list[int]:
    if not raw or not raw.strip():
        return list(DEFAULT_STEPS)
    out: list[int] = []
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        n = int(part)
        if n < 1:
            raise ValueError(f"step inválido: {n}")
        out.append(min(n, MAX_CONCURRENCY))
    if not out:
        raise ValueError("escalera vacía")
    return out


def run_ladder(
    *,
    base: str,
    steps: list[int] | None = None,
    per_user: int = 1,
    timeout: float = DEFAULT_TIMEOUT,
    yes: bool = False,
    api_only: bool = True,
    use_stream: bool = False,
    host_telemetry: bool = True,
    ssh_host: str | None = None,
    ssh_key: str | None = None,
    exclude_wave: bool = True,
    public_target_n: int = 15,
    slo: CapacitySLO | None = None,
    durable_sleep: float = 3.0,
    max_concurrency: int | None = None,
    confirm_costly: bool = True,
) -> dict[str, Any]:
    load_admin_env_files()
    base = base.rstrip("/")
    slo = slo or CapacitySLO()
    step_ns = list(steps or DEFAULT_STEPS)
    if max_concurrency is not None:
        step_ns = [n for n in step_ns if n <= int(max_concurrency)]
    if not step_ns:
        raise RuntimeError("no quedan peldaños tras --max-concurrency")

    costly = [n for n in step_ns if n >= COSTLY_AT]
    if costly and confirm_costly and not yes:
        print(
            f"AVISO: peldaños ≥{COSTLY_AT} ({costly}) consumen cuota LLM alta.",
            file=sys.stderr,
        )
        ans = input("Escribí YES para incluirlos (o abortá): ").strip()
        if ans != "YES":
            step_ns = [n for n in step_ns if n < COSTLY_AT]
            if not step_ns:
                raise RuntimeError("Abortado: sin peldaños <30 tras rechazar confirmación")
            print(f"Continuando solo con peldaños: {step_ns}")

    print(f"=== Capacity ladder steps={step_ns} per_user={per_user} base={base} ===")
    preflight = run_preflight(base)
    print(
        f"preflight ok={preflight.get('ok')} degraded={preflight.get('degraded')} "
        f"blocking={preflight.get('blocking')}"
    )
    if not preflight.get("ok"):
        ladder = {
            "base": base,
            "preflight": preflight,
            "steps": [],
            "stopped_early": True,
            "stop_reason": "preflight FAIL",
            "api_only": api_only,
            "use_stream": use_stream,
            "public_target_n": public_target_n,
            "host_telemetry_used": False,
        }
        report = write_capacity_report(ladder)
        ladder["capacity_report"] = report
        return ladder

    token = login_admin(base)
    results: list[dict[str, Any]] = []
    host_used = False
    stopped_early = False
    stop_reason: str | None = None

    for n in step_ns:
        if n >= CONFIRM_AT and not yes:
            print(
                f"AVISO: concurrency={n} ≥{CONFIRM_AT}. Usá -y para no interactuar.",
                file=sys.stderr,
            )
            ans = input("Escribí YES para este peldaño: ").strip()
            if ans != "YES":
                stopped_early = True
                stop_reason = f"usuario abortó concurrency={n}"
                break

        step_slo = CapacitySLO(
            error_rate_max=error_rate_max_for_concurrency(
                n, override=None if n <= 5 else slo.error_rate_max
            ),
            front_error_rate_max=slo.front_error_rate_max,
            compare_p95_ms_max=slo.compare_p95_ms_max,
            compare_p95_ms_warn=slo.compare_p95_ms_warn,
            compare_p95_ms_hard_fail=slo.compare_p95_ms_hard_fail,
            require_integrity=slo.require_integrity,
            require_health_db_redis=slo.require_health_db_redis,
            cpu_pct_max=slo.cpu_pct_max,
            cpu_sustain_s=slo.cpu_sustain_s,
            forbid_container_restart=slo.forbid_container_restart,
        )

        print(f"\n--- Peldaño N={n} per_user={per_user} err_max={step_slo.error_rate_max} ---")
        before = fetch_tables(base, token)

        sampler: HostSampler | None = None
        host_summary: dict[str, Any] = {
            "enabled": False,
            "skipped": "host telemetry desactivada",
            "cpu_sustained_over_max": False,
            "restart_detected": False,
            "oom_suspected": False,
        }
        if host_telemetry:
            sampler = HostSampler(
                host=ssh_host or os.environ.get("TESIS_VPS_SSH", "isaac@72.61.47.236"),
                identity=ssh_key
                or os.environ.get(
                    "TESIS_VPS_SSH_KEY",
                    str(Path.home() / ".ssh" / "id_ed25519_isaac"),
                ),
                cpu_pct_max=step_slo.cpu_pct_max,
                cpu_sustain_s=step_slo.cpu_sustain_s,
            )
            start_info = sampler.start()
            if start_info.get("enabled"):
                host_used = True
                print("host telemetry: ON")
            else:
                print(f"host telemetry: skipped ({start_info.get('skipped')})")

        try:
            stress = run_stress(
                base=base,
                concurrency=n,
                per_user=per_user,
                timeout=timeout,
                yes=True,
                with_front=not api_only,
                use_stream=use_stream,
            )
        except Exception as exc:
            if sampler:
                host_summary = sampler.stop()
            step = {
                "concurrency": n,
                "per_user": per_user,
                "slo_ok": False,
                "stopped": True,
                "stop_reasons": [f"stress exception: {exc}"[:240]],
                "summary": None,
                "integrity_ok": False,
                "host": host_summary,
            }
            results.append(step)
            stopped_early = True
            stop_reason = step["stop_reasons"][0]
            break

        if sampler:
            host_summary = sampler.stop()
            if host_summary.get("enabled"):
                host_used = True

        integrity = check_integrity(
            base=base,
            token=token,
            before_tables=before,
            stress=stress,
            durable_sleep_s=durable_sleep,
        )
        summary = stress.get("summary") or {}
        health_for_slo = stress.get("health_after") or stress.get("health") or {}
        slo_result = evaluate_slo(
            summary=summary,
            integrity_ok=bool(integrity.get("ok")),
            health=health_for_slo,
            host=host_summary,
            slo=step_slo,
            api_only=api_only,
        )

        exclude_info = None
        pids = list(summary.get("participant_ids") or [])
        if exclude_wave and pids:
            try:
                exclude_info = exclude_wave_participants(
                    base=base,
                    token=token,
                    participant_ids=pids,
                    wave_id=stress.get("wave_id"),
                )
                print(
                    f"wave exclude: {exclude_info.get('excluded_ok')}/"
                    f"{exclude_info.get('requested')}"
                )
            except Exception as exc:
                exclude_info = {"ok": False, "error": str(exc)[:200]}

        step = {
            "concurrency": n,
            "per_user": per_user,
            "wave_id": stress.get("wave_id"),
            "slo_ok": bool(slo_result.get("ok")),
            "stopped": bool(slo_result.get("stop")),
            "stop_reasons": list(slo_result.get("reasons") or []),
            "slo": slo_result,
            "summary": summary,
            "integrity_ok": bool(integrity.get("ok")),
            "integrity_losses": len(integrity.get("losses") or []),
            "health": stress.get("health"),
            "health_after": stress.get("health_after"),
            "host": {
                k: v
                for k, v in host_summary.items()
                if k != "samples"  # samples pueden ser largos; van en ladder raw opcional
            },
            "host_samples_n": host_summary.get("n_samples"),
            "exclude": exclude_info,
            "use_stream": use_stream,
        }
        # Conservar samples en archivo ladder completo
        step["host_full"] = host_summary
        results.append(step)

        print(
            f"peldaño N={n}: slo_ok={step['slo_ok']} "
            f"err={summary.get('error_rate')} p95={summary.get('compare_p95_ms')} "
            f"integ={step['integrity_ok']} reasons={step['stop_reasons']}"
        )
        if not step["slo_ok"]:
            stopped_early = True
            stop_reason = "; ".join(step["stop_reasons"]) or f"STOP at N={n}"
            print(f"STOP: {stop_reason}")
            break

    ladder = {
        "base": base,
        "preflight": preflight,
        "steps": results,
        "stopped_early": stopped_early,
        "stop_reason": stop_reason,
        "api_only": api_only,
        "use_stream": use_stream,
        "public_target_n": public_target_n,
        "host_telemetry_used": host_used,
        "slo": slo.to_dict(),
        "steps_planned": step_ns,
    }
    report = write_capacity_report(ladder)
    ladder["capacity_report"] = {
        k: v for k, v in report.items() if k != "ladder"
    }
    ladder["capacity_report_paths"] = report.get("_paths")
    print(
        f"\nVEREDICTO CAPACIDAD: {report.get('verdict')} "
        f"N_max={report.get('n_max')} N_rec={report.get('n_recommended_public')}"
    )
    print(f"capacity_report: {report.get('_paths')}")
    return ladder


def main() -> int:
    p = argparse.ArgumentParser(description="Escalera de capacidad pre-público VPS")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", DEFAULT_BASE))
    p.add_argument(
        "--steps",
        default=",".join(str(x) for x in DEFAULT_STEPS),
        help="Lista de concurrencias, ej. 5,10,15,20,30",
    )
    p.add_argument("--per-user", type=int, default=1)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    p.add_argument("--yes", "-y", action="store_true")
    p.add_argument(
        "--api-only",
        action="store_true",
        default=True,
        help="Solo API (default en ladder). Usar --with-front para dual.",
    )
    p.add_argument(
        "--with-front",
        action="store_true",
        help="Estrés dual API+front en cada peldaño",
    )
    p.add_argument("--stream", action="store_true", help="Compare vía SSE (UI real)")
    p.add_argument("--no-host-telemetry", action="store_true")
    p.add_argument("--ssh-host", default=None)
    p.add_argument("--ssh-key", default=None)
    p.add_argument("--no-exclude-wave", action="store_true")
    p.add_argument("--public-target-n", type=int, default=15)
    p.add_argument("--max-concurrency", type=int, default=None)
    p.add_argument("--p95-max-ms", type=float, default=90_000.0)
    p.add_argument("--p95-warn-ms", type=float, default=60_000.0)
    p.add_argument("--p95-hard-ms", type=float, default=120_000.0)
    p.add_argument("--error-rate-max", type=float, default=0.05)
    p.add_argument("--cpu-pct-max", type=float, default=90.0)
    p.add_argument("--durable-sleep", type=float, default=3.0)
    p.add_argument("--out", default=str(LADDER_REPORT))
    args = p.parse_args()

    api_only = not args.with_front
    slo = CapacitySLO(
        error_rate_max=float(args.error_rate_max),
        compare_p95_ms_max=float(args.p95_max_ms),
        compare_p95_ms_warn=float(args.p95_warn_ms),
        compare_p95_ms_hard_fail=float(args.p95_hard_ms),
        cpu_pct_max=float(args.cpu_pct_max),
    )
    try:
        ladder = run_ladder(
            base=args.base,
            steps=parse_steps(args.steps),
            per_user=args.per_user,
            timeout=args.timeout,
            yes=args.yes,
            api_only=api_only,
            use_stream=args.stream,
            host_telemetry=not args.no_host_telemetry,
            ssh_host=args.ssh_host,
            ssh_key=args.ssh_key,
            exclude_wave=not args.no_exclude_wave,
            public_target_n=args.public_target_n,
            slo=slo,
            durable_sleep=args.durable_sleep,
            max_concurrency=args.max_concurrency,
        )
    except Exception as exc:
        print(f"FAIL: ladder: {exc}", file=sys.stderr)
        return 2

    Path(args.out).write_text(
        json.dumps(ladder, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"ladder report: {args.out}")
    report = ladder.get("capacity_report") or {}
    n_max = report.get("n_max")
    # Exit 0 si al menos un peldaño PASS y no preflight fail total
    if n_max is not None:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
