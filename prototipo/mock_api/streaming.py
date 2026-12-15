"""Generador SSE (Server-Sent Events) para POST /v1/compare/stream."""

from __future__ import annotations

import json
import time
from typing import Any, Iterator


def format_sse(event: str, data: dict[str, Any]) -> bytes:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n".encode("utf-8")


def _chunk_text(text: str, size: int = 28) -> list[str]:
    if not text:
        return [""]
    return [text[i : i + size] for i in range(0, len(text), size)]


def iter_compare_sse(
    *,
    conversation_id: int,
    question: str,
    answers: list[dict[str, Any]],
    arms: list[dict[str, Any]],
    delay_ms: int = 0,
) -> Iterator[bytes]:
    """Emite fases S4->S5->S6, deltas intercalados A/B/C, meta y done."""
    total_s = max(0.0, delay_ms / 1000.0)
    phase_s = total_s / 3.0 if total_s > 0 else 0.0
    delta_s = min(0.08, max(0.02, total_s / 15.0)) if total_s > 0 else 0.0

    phases = [
        {"id": "S4", "title": "Recuperando fragmentos relevantes (mock)"},
        {"id": "S5", "title": "Comprimiendo contexto con técnicas seleccionadas (mock)"},
        {"id": "S6", "title": "Generando respuestas A / B / C (mock)"},
    ]
    for ph in phases:
        yield format_sse("phase", ph)
        if phase_s > 0:
            time.sleep(phase_s)

    chunks_by_label: list[tuple[str, list[str]]] = [
        (a["label"], _chunk_text(a["answer"], 30)) for a in answers
    ]
    max_steps = max((len(c) for _, c in chunks_by_label), default=0)
    for step_idx in range(max_steps):
        for label, chunks in chunks_by_label:
            if step_idx < len(chunks):
                yield format_sse("answer_delta", {"label": label, "delta": chunks[step_idx]})
        if delta_s > 0:
            time.sleep(delta_s)

    for a in answers:
        yield format_sse("answer_done", {"label": a["label"], "answer": a["answer"]})

    yield format_sse(
        "meta",
        {
            "mode": "context",
            "conversation_id": conversation_id,
            "question": question,
            "intent": "tramite",
            "technique_count": len(arms),
            "reply": "",
            "arms": arms,
        },
    )
    yield format_sse("done", {"ok": True})
