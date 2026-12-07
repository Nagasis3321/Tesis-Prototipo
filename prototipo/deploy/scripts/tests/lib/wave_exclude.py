"""Marca participantes de oleadas de estrés como excluded en el lab.

Evita contaminar análisis humano / BI: scope=wave_* y emails wave.*@stress…
No borra filas de Postgres.
"""

from __future__ import annotations

from typing import Any

from http_client import http_json


def exclude_wave_participants(
    *,
    base: str,
    token: str,
    participant_ids: list[str],
    wave_id: str | None = None,
    reason: str | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    base = base.rstrip("/")
    why = reason or (
        f"prepublic stress wave {wave_id}" if wave_id else "prepublic stress wave"
    )
    results: list[dict[str, Any]] = []
    ok_n = 0
    for pid in participant_ids:
        if not pid:
            continue
        code, body, wall = http_json(
            "POST",
            f"{base}/v1/lab/participants/{pid}/exclude",
            {"reason": why},
            token=token,
            timeout=timeout,
        )
        row = {
            "participant_id": pid,
            "status": code,
            "wall_ms": wall,
            "ok": code < 400,
        }
        if isinstance(body, dict) and body.get("detail"):
            row["detail"] = str(body.get("detail"))[:160]
        results.append(row)
        if code < 400:
            ok_n += 1
    return {
        "wave_id": wave_id,
        "reason": why,
        "requested": len(participant_ids),
        "excluded_ok": ok_n,
        "results": results,
    }
