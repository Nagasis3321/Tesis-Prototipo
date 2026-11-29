"""SLO tentativos para capacidad pre-público (latencia, error, health, CPU).

Usados por run_prepublic y capacity_ladder. Ajustables por CLI.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class CapacitySLO:
    """Umbrales de aceptación por peldaño / oleada."""

    error_rate_max: float = 0.05
    front_error_rate_max: float = 0.05
    compare_p95_ms_max: float = 90_000.0
    compare_p95_ms_warn: float = 60_000.0
    compare_p95_ms_hard_fail: float = 120_000.0
    require_integrity: bool = True
    require_health_db_redis: bool = True
    cpu_pct_max: float = 90.0
    cpu_sustain_s: float = 60.0
    forbid_container_restart: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def error_rate_max_for_concurrency(concurrency: int, override: float | None = None) -> float:
    """≤5 concurrentes: 0% error; más allá: 5% salvo override explícito."""
    if override is not None:
        return float(override)
    return 0.0 if concurrency <= 5 else 0.05


def evaluate_slo(
    *,
    summary: dict[str, Any] | None,
    integrity_ok: bool | None,
    health: dict[str, Any] | None,
    host: dict[str, Any] | None,
    slo: CapacitySLO,
    api_only: bool = False,
) -> dict[str, Any]:
    """Evalúa PASS/STOP de un peldaño. No inventa métricas faltantes."""
    reasons: list[str] = []
    warnings: list[str] = []
    summary = summary or {}
    health = health or {}
    host = host or {}

    turns_ok = int(summary.get("turns_ok") or 0)
    if turns_ok <= 0:
        reasons.append("turns_ok=0")

    err = float(summary["error_rate"]) if "error_rate" in summary else 1.0
    if err > slo.error_rate_max:
        reasons.append(f"error_rate={err}>{slo.error_rate_max}")

    if not api_only:
        front_err = summary.get("front_error_rate")
        if front_err is None:
            reasons.append("front_error_rate ausente")
        elif float(front_err) > slo.front_error_rate_max:
            reasons.append(
                f"front_error_rate={front_err}>{slo.front_error_rate_max}"
            )

    p95 = summary.get("compare_p95_ms")
    if p95 is None and turns_ok > 0:
        reasons.append("compare_p95_ms ausente")
    elif p95 is not None:
        p95_f = float(p95)
        if p95_f > slo.compare_p95_ms_hard_fail:
            reasons.append(
                f"compare_p95_ms={p95_f}>{slo.compare_p95_ms_hard_fail} (hard fail)"
            )
        elif p95_f > slo.compare_p95_ms_max:
            reasons.append(f"compare_p95_ms={p95_f}>{slo.compare_p95_ms_max}")
        elif p95_f > slo.compare_p95_ms_warn:
            warnings.append(
                f"compare_p95_ms={p95_f}>{slo.compare_p95_ms_warn} (alerta UX)"
            )

    if slo.require_integrity and integrity_ok is False:
        reasons.append("integridad FAIL")

    if slo.require_health_db_redis:
        if health.get("db_ok") is False:
            reasons.append("health.db_ok=false")
        if health.get("redis_ok") is False:
            reasons.append("health.redis_ok=false")

    # CPU: docker% normalizado a % de máquina (ncpu). En VPS 2 vCPU un compare
    # ya pega ~90%+; hard-stop solo si la saturación viene con errores funcionales.
    cpu_sustained = bool(host.get("cpu_sustained_over_max"))
    cpu_norm_max = host.get("cpu_norm_max_seen")
    if cpu_sustained:
        msg = (
            f"CPU api (norm) >={slo.cpu_pct_max}% sostenido >{slo.cpu_sustain_s}s"
            f" (norm_max={cpu_norm_max}, raw_p95={host.get('cpu_pct_p95')}, ncpu={host.get('ncpu')})"
        )
        if err > 0:
            reasons.append(msg)
        else:
            warnings.append(msg + " (aviso; turns OK)")

    if slo.forbid_container_restart and host.get("restart_detected"):
        reasons.append("reinicio de contenedor detectado durante la oleada")

    if host.get("oom_suspected"):
        reasons.append("posible OOM / contenedor caído")

    ok = len(reasons) == 0 and turns_ok > 0
    return {
        "ok": ok,
        "stop": not ok,
        "reasons": reasons,
        "warnings": warnings,
        "slo": slo.to_dict(),
    }
