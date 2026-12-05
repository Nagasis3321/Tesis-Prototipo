"""Formatter JSON con corr_id / service para Alloy → Loki."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any


def service_name() -> str:
    return (
        (os.environ.get("TESIS_LOG_SERVICE") or "").strip()
        or (os.environ.get("HOSTNAME") or "").strip()
        or "api"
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
    # Reemplaza handlers básicos; evita doble formato en workers.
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
