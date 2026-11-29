"""Preflight pre-público: health + estado de warmup/modelos auxiliares.

No falla el kit por modelos degradados: marca `degraded=True` para no mezclar
capacidad "sana" vs "offline" en el informe.
"""

from __future__ import annotations

from typing import Any

from _http import http_json


def run_preflight(base: str, *, timeout: float = 30.0) -> dict[str, Any]:
    base = base.rstrip("/")
    code, body, wall = http_json("GET", f"{base}/v1/health", timeout=timeout)
    health = body if isinstance(body, dict) else {"raw": body}
    ok = code == 200 and bool(health.get("ok"))
    db_ok = bool(health.get("db_ok"))
    redis_ok = bool(health.get("redis_ok"))

    warmup = health.get("warmup") if isinstance(health.get("warmup"), dict) else {}
    models_state = str(warmup.get("models") or "unknown")
    questions_state = str(warmup.get("questions") or "unknown")
    models_ok = list(warmup.get("models_ok") or [])
    models_skip = list(warmup.get("models_skip") or [])

    # Señales de degradación conocidas (rerank/summarization/llmlingua offline).
    degraded_markers = []
    for item in models_skip:
        s = str(item).lower()
        if any(
            k in s
            for k in ("offline", "rerank", "summarization", "llmlingua", "pruning", "error")
        ):
            degraded_markers.append(str(item))
    if models_state in {"error", "pending", "running", "idle"}:
        degraded_markers.append(f"models_state={models_state}")
    if questions_state in {"error", "pending", "running", "idle"}:
        degraded_markers.append(f"questions_state={questions_state}")

    degraded = bool(degraded_markers) or models_state not in {
        "ready",
        "skipped",
        "unknown",
    }

    blocking: list[str] = []
    if not ok:
        blocking.append(f"health HTTP {code} ok={health.get('ok')}")
    if not db_ok:
        blocking.append("db_ok=false")
    if not redis_ok:
        blocking.append("redis_ok=false")
    if questions_state not in {"ready", "skipped", "unknown"}:
        # Capacidad: esperar gold S4/S5 caliente (no bloquea health HTTP).
        degraded_markers.append(f"questions_not_ready={questions_state}")

    return {
        "ok": len(blocking) == 0,
        "blocking": blocking,
        "degraded": bool(degraded_markers) and len(blocking) == 0,
        "degraded_markers": degraded_markers,
        "health": {
            "ok": health.get("ok"),
            "db_ok": db_ok,
            "redis_ok": redis_ok,
            "llm": health.get("llm"),
            "release": health.get("release"),
            "warmup": {
                "models": models_state,
                "questions": questions_state,
                "models_ok": models_ok,
                "models_skip": models_skip,
                "stack": warmup.get("stack"),
            },
        },
        "wall_ms": wall,
        "status_code": code,
    }
