"""Construye el informe de capacidad recomendada para prueba pública."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
DEFAULT_JSON = _HERE / "last_capacity_report.json"
DEFAULT_MD = _HERE / "last_capacity_report.md"


def recommended_n(n_max: int | None, *, factor: float = 0.7) -> int | None:
    if n_max is None or n_max < 1:
        return None
    return max(1, int(n_max * factor))


def build_capacity_report(ladder: dict[str, Any]) -> dict[str, Any]:
    """A partir del resultado de la escalera, calcula N_max / N_rec y veredicto."""
    steps = list(ladder.get("steps") or [])
    passed = [s for s in steps if s.get("slo_ok")]
    n_max = max((int(s["concurrency"]) for s in passed), default=None)
    n_rec = recommended_n(n_max)
    stop_step = next((s for s in steps if s.get("stopped")), None)
    first_fail = next((s for s in steps if not s.get("slo_ok")), None)

    what_failed_first: str | None = None
    if first_fail:
        reasons = (first_fail.get("slo") or {}).get("reasons") or first_fail.get(
            "stop_reasons"
        )
        if reasons:
            what_failed_first = "; ".join(str(r) for r in reasons[:5])
        else:
            what_failed_first = f"peldaño concurrency={first_fail.get('concurrency')}"

    # Latencias del mejor peldaño PASS (el N_max).
    lat_at_max: dict[str, Any] = {}
    if n_max is not None:
        for s in reversed(passed):
            if int(s["concurrency"]) == n_max:
                summary = s.get("summary") or {}
                lat_at_max = {
                    "compare_p50_ms": summary.get("compare_p50_ms"),
                    "compare_p95_ms": summary.get("compare_p95_ms"),
                    "compare_p99_ms": summary.get("compare_p99_ms"),
                    "error_rate": summary.get("error_rate"),
                }
                break

    if n_max is None:
        verdict = "CAPACIDAD DESCONOCIDA" if not steps else "INSUFICIENTE"
        confidence = "baja" if not steps else "media"
    else:
        target = int(ladder.get("public_target_n") or 15)
        if n_max >= target:
            verdict = f"SUFICIENTE para N≈{n_rec}"
            confidence = "media" if not ladder.get("host_telemetry_used") else "alta"
        else:
            verdict = "INSUFICIENTE sin upgrade / sin limitar compare"
            confidence = "media" if not ladder.get("host_telemetry_used") else "alta"

    degraded = bool(ladder.get("preflight", {}).get("degraded"))
    report = {
        "schema": "tesis.prepublic.capacity_report.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base": ladder.get("base"),
        "verdict": verdict,
        "confidence": confidence,
        "n_max": n_max,
        "n_recommended_public": n_rec,
        "public_target_n": ladder.get("public_target_n", 15),
        "safety_factor": 0.7,
        "latencies_at_n_max": lat_at_max,
        "what_failed_first": what_failed_first,
        "stop_at": (stop_step or {}).get("concurrency"),
        "steps_summary": [
            {
                "concurrency": s.get("concurrency"),
                "per_user": s.get("per_user"),
                "slo_ok": s.get("slo_ok"),
                "error_rate": (s.get("summary") or {}).get("error_rate"),
                "compare_p95_ms": (s.get("summary") or {}).get("compare_p95_ms"),
                "integrity_ok": s.get("integrity_ok"),
                "host_cpu_p95": ((s.get("host") or {}).get("cpu_norm_p95")
                                 or (s.get("host") or {}).get("cpu_pct_p95")),
                "warnings": ((s.get("slo") or {}).get("warnings") or []),
            }
            for s in steps
        ],
        "preflight_degraded": degraded,
        "preflight": ladder.get("preflight"),
        "notes": [
            "N_recomendado = floor(0.7 × N_max).",
            "Sin telemetría host, la confianza no sube a alta.",
            "Si preflight_degraded=true, no mezclar con corrida 'sana'.",
            "El estrés sync puede subestimar contención vs UI stream; usar --stream en validación.",
        ],
        "ladder": {
            "wave_ids": [s.get("wave_id") for s in steps if s.get("wave_id")],
            "use_stream": ladder.get("use_stream"),
            "api_only": ladder.get("api_only"),
        },
    }
    return report


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Informe de capacidad pre-público ElMisio",
        "",
        f"- Generado: `{report.get('generated_at')}`",
        f"- Base: `{report.get('base')}`",
        f"- Veredicto: **{report.get('verdict')}** (confianza {report.get('confidence')})",
        f"- N_max (último peldaño PASS): `{report.get('n_max')}`",
        f"- N recomendado público (0.7×N_max): `{report.get('n_recommended_public')}`",
        f"- Objetivo público tentativo: `{report.get('public_target_n')}`",
        "",
        "## Latencias en N_max",
        "",
    ]
    lat = report.get("latencies_at_n_max") or {}
    if lat:
        lines.extend(
            [
                f"- compare p50: `{lat.get('compare_p50_ms')} ms`",
                f"- compare p95: `{lat.get('compare_p95_ms')} ms`",
                f"- compare p99: `{lat.get('compare_p99_ms')} ms`",
                f"- error_rate: `{lat.get('error_rate')}`",
            ]
        )
    else:
        lines.append("- (sin peldaño PASS)")
    lines.extend(["", "## Qué falló primero", ""])
    lines.append(f"- {report.get('what_failed_first') or 'ningún fallo (o escalera vacía)'}")
    lines.extend(["", "## Peldaños", "", "| N | per_user | slo_ok | error | p95 ms | integ | CPU p95 |", "|---|----------|--------|-------|--------|-------|---------|"])
    for s in report.get("steps_summary") or []:
        lines.append(
            f"| {s.get('concurrency')} | {s.get('per_user')} | {s.get('slo_ok')} | "
            f"{s.get('error_rate')} | {s.get('compare_p95_ms')} | {s.get('integrity_ok')} | "
            f"{s.get('host_cpu_p95')} |"
        )
    if report.get("preflight_degraded"):
        lines.extend(
            [
                "",
                "## Aviso de degradación",
                "",
                "Preflight marcó modelos auxiliares degradados/offline. "
                "Tratar este informe como capacidad bajo degradación.",
            ]
        )
    lines.extend(["", "## Notas", ""])
    for n in report.get("notes") or []:
        lines.append(f"- {n}")
    lines.append("")
    return "\n".join(lines)


def write_capacity_report(
    ladder: dict[str, Any],
    *,
    json_path: Path | str | None = None,
    md_path: Path | str | None = None,
) -> dict[str, Any]:
    report = build_capacity_report(ladder)
    jp = Path(json_path or DEFAULT_JSON)
    mp = Path(md_path or DEFAULT_MD)
    jp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    mp.write_text(render_markdown(report), encoding="utf-8")
    report["_paths"] = {"json": str(jp), "md": str(mp)}
    return report
