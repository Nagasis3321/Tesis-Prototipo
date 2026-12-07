"""Formatter JSON con corr_id / tiempos / campos de negocio para Alloy → Loki."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Optional


def service_name() -> str:
    return (
        (os.environ.get("TESIS_LOG_SERVICE") or "").strip()
        or (os.environ.get("HOSTNAME") or "").strip()
        or "api"
    )


_EXTRA_KEYS = (
    "corr_id",
    "job_id",
    "method",
    "phase",
    "duration_ms",
    "queue_wait_ms",
    "ttft_ms",
    "participant_id",
    "technique",
    "compare_id",
    "family",
    "service",
)


class JsonCorrFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        from prototipo.core.corr_id import get_corr_id

        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "service": getattr(record, "service", None) or service_name(),
            "corr_id": getattr(record, "corr_id", None) or get_corr_id(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in _EXTRA_KEYS:
            if key in {"corr_id", "service"}:
                continue
            val = getattr(record, key, None)
            if val is None or val == "":
                continue
            payload[key] = val
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_json_logging(*, level: int = logging.INFO, service: str | None = None) -> None:
    """Configura root logger en JSON (workers / API). Idempotente básico."""
    if service:
        os.environ["TESIS_LOG_SERVICE"] = service
    root = logging.getLogger()
    root.setLevel(level)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonCorrFormatter())
    root.handlers.clear()
    root.addHandler(handler)


def inject_corr_filter() -> None:
    """Filter que copia corr_id al LogRecord en cada emisión."""

    class _CorrFilter(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            from prototipo.core.corr_id import get_corr_id

            if not getattr(record, "corr_id", None):
                record.corr_id = get_corr_id()  # type: ignore[attr-defined]
            if not getattr(record, "service", None):
                record.service = service_name()  # type: ignore[attr-defined]
            return True

    root = logging.getLogger()
    filt = _CorrFilter()
    for h in root.handlers:
        h.addFilter(filt)
    root.addFilter(filt)


def log_event(
    logger: logging.Logger,
    msg: str,
    *,
    level: int = logging.INFO,
    job_id: str | None = None,
    method: str | None = None,
    phase: str | None = None,
    duration_ms: float | int | None = None,
    queue_wait_ms: float | int | None = None,
    ttft_ms: float | int | None = None,
    participant_id: str | None = None,
    technique: str | None = None,
    compare_id: str | None = None,
    family: str | None = None,
    **extra: Any,
) -> None:
    """Emite un log JSON estructurado con tiempos y campos de negocio."""
    payload: dict[str, Any] = {}
    if job_id:
        payload["job_id"] = str(job_id)[:64]
    if method:
        payload["method"] = str(method)[:80]
    if phase:
        payload["phase"] = str(phase)[:16]
    if duration_ms is not None:
        payload["duration_ms"] = int(duration_ms)
    if queue_wait_ms is not None:
        payload["queue_wait_ms"] = int(queue_wait_ms)
    if ttft_ms is not None:
        payload["ttft_ms"] = int(ttft_ms)
    if participant_id:
        payload["participant_id"] = str(participant_id)[:64]
    if technique:
        payload["technique"] = str(technique)[:80]
    if compare_id:
        payload["compare_id"] = str(compare_id)[:64]
    if family:
        payload["family"] = str(family)[:32]
    for k, v in extra.items():
        if v is not None and v != "":
            payload[k] = v
    logger.log(level, msg, extra=payload)
