"""Cliente Loki (query_range) para Admin ops-logs."""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

_LOG = logging.getLogger(__name__)

# Docker Compose normaliza `name:` a minúsculas en la label del contenedor.
COMPOSE_PROJECT = "elmisio-tesis"

# Topes por ventana (horas) — protege RAM del API en KVM8.
WINDOW_LIMITS: dict[float, int] = {
    1 / 3: 10_000,  # 20m
    1.0: 20_000,
    4.0: 30_000,
    8.0: 40_000,
    24.0: 50_000,
}
DEFAULT_LIMIT = 5_000
MSG_MAX = 500

# Familias de servicio → selector LogQL (sin llaves).
_SERVICE_SELECTORS: dict[str, str] = {
    "all": f'compose_project="{COMPOSE_PROJECT}"',
    "workers": f'compose_project="{COMPOSE_PROJECT}",compose_service=~"worker-.*"',
    "worker": f'compose_project="{COMPOSE_PROJECT}",compose_service=~"worker-.*"',
    "worker-s4": f'compose_project="{COMPOSE_PROJECT}",compose_service=~"worker-s4-.*"',
    "worker-pruning": f'compose_project="{COMPOSE_PROJECT}",compose_service="worker-pruning"',
    "worker-llmlingua": f'compose_project="{COMPOSE_PROJECT}",compose_service="worker-llmlingua"',
    "worker-summarization": (
        f'compose_project="{COMPOSE_PROJECT}",compose_service="worker-summarization"'
    ),
    "s4": f'compose_project="{COMPOSE_PROJECT}",family="s4"',
    "pruning": f'compose_project="{COMPOSE_PROJECT}",family="pruning"',
    "llmlingua": f'compose_project="{COMPOSE_PROJECT}",family="llmlingua"',
    "summarization": f'compose_project="{COMPOSE_PROJECT}",family="summarization"',
    "db": f'compose_project="{COMPOSE_PROJECT}",compose_service="postgres"',
    "postgres": f'compose_project="{COMPOSE_PROJECT}",compose_service="postgres"',
    "npm": 'container="nginx-proxy-manager"',
}


class LokiUnavailable(RuntimeError):
    """Loki no responde o no está configurado."""


def loki_base_url() -> str:
    return (os.environ.get("TESIS_LOKI_URL") or "").strip().rstrip("/")


def loki_configured() -> bool:
    return bool(loki_base_url())


def _limit_for_hours(hours: float) -> int:
    best = DEFAULT_LIMIT
    for window_h, lim in sorted(WINDOW_LIMITS.items()):
        if hours <= window_h + 1e-9:
            return lim
        best = lim
    return best


def _normalize_level(level: str) -> str:
    lvl = (level or "").strip().upper()
    if lvl == "WARN":
        return "WARNING"
    return lvl


def build_logql(
    *,
    service: str = "all",
    corr_id: str = "",
    q: str = "",
    level: str = "",
) -> str:
    svc = (service or "all").strip().lower()
    if svc in {"", "all", "*"}:
        selector_body = _SERVICE_SELECTORS["all"]
    elif svc in _SERVICE_SELECTORS:
        selector_body = _SERVICE_SELECTORS[svc]
    else:
        safe = "".join(c for c in svc if c.isalnum() or c in "-_")[:64]
        selector_body = f'compose_project="{COMPOSE_PROJECT}",compose_service="{safe}"'

    lvl = _normalize_level(level)
    if lvl in {"ERROR", "WARNING", "INFO", "DEBUG", "CRITICAL"}:
        selector_body = f'{selector_body},level="{lvl}"'

    parts = [f"{{{selector_body}}}"]
    cid = (corr_id or "").strip()
    if cid:
        safe_cid = cid.replace("\\", "\\\\").replace('"', '\\"')[:64]
        # Structured metadata (Alloy) o substring en el JSON de la línea.
        parts.append(f'|="{safe_cid}"')
    text = (q or "").strip()
    if text and text != cid:
        safe_q = text.replace("\\", "\\\\").replace('"', '\\"')[:120]
        parts.append(f'|="{safe_q}"')
    return " ".join(parts)


def _coerce_fields(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "level": str(data.get("level") or "")[:16],
        "corr_id": str(data.get("corr_id") or "")[:64],
        "msg": str(data.get("msg") or data.get("message") or "")[:MSG_MAX],
        "logger": str(data.get("logger") or "")[:120],
        "service": str(data.get("service") or "")[:80],
        "job_id": str(data.get("job_id") or "")[:64],
        "method": str(data.get("method") or "")[:80],
        "phase": str(data.get("phase") or "")[:16],
        "family": str(data.get("family") or "")[:32],
        "technique": str(data.get("technique") or "")[:80],
        "participant_id": str(data.get("participant_id") or "")[:64],
        "compare_id": str(data.get("compare_id") or "")[:64],
        "duration_ms": "",
        "queue_wait_ms": "",
        "ttft_ms": "",
    }
    for key in ("duration_ms", "queue_wait_ms", "ttft_ms"):
        raw = data.get(key)
        if raw is None or raw == "":
            continue
        try:
            out[key] = str(int(float(raw)))
        except (TypeError, ValueError):
            out[key] = str(raw)[:16]
    return out


def _parse_line(raw: str) -> dict[str, Any]:
    empty = _coerce_fields({})
    line = raw or ""
    try:
        data = json.loads(line)
        if isinstance(data, dict):
            fields = _coerce_fields(data)
            if not fields["msg"] and "log" in data:
                inner = str(data.get("log") or "").rstrip("\n")
                try:
                    nested = json.loads(inner)
                    if isinstance(nested, dict):
                        fields = _coerce_fields(nested)
                        line = inner
                    else:
                        fields["msg"] = inner[:MSG_MAX]
                        line = inner
                except Exception:
                    fields["msg"] = inner[:MSG_MAX]
                    line = inner
            fields["level"] = _normalize_level(fields["level"]) if fields["level"] else ""
            fields["line"] = line
            if not fields["msg"]:
                fields["msg"] = line[:MSG_MAX]
            return fields
    except Exception:
        pass
    empty["msg"] = line[:MSG_MAX]
    empty["line"] = line
    return empty


def _labels_from_stream(stream: dict[str, Any]) -> dict[str, str]:
    labels = stream if isinstance(stream, dict) else {}
    return {
        "compose_service": str(labels.get("compose_service") or labels.get("service") or "")[:80],
        "container": str(labels.get("container") or labels.get("filename") or "")[:120],
        "role": str(labels.get("role") or "")[:32],
        "family": str(labels.get("family") or "")[:32],
        "level": _normalize_level(str(labels.get("level") or ""))[:16],
    }


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_level: Counter[str] = Counter()
    by_service: Counter[str] = Counter()
    for row in rows:
        lvl = str(row.get("level") or "").strip().upper() or "UNKNOWN"
        if lvl == "WARN":
            lvl = "WARNING"
        svc = str(row.get("compose_service") or "").strip() or "unknown"
        by_level[lvl] += 1
        by_service[svc] += 1
    return {
        "by_level": dict(sorted(by_level.items())),
        "by_service": dict(sorted(by_service.items(), key=lambda kv: (-kv[1], kv[0]))),
        "error_count": int(by_level.get("ERROR", 0) + by_level.get("CRITICAL", 0)),
        "warn_count": int(by_level.get("WARNING", 0)),
        "total": len(rows),
    }


def query_range(
    *,
    hours: float = 1.0,
    minutes: float | None = None,
    service: str = "all",
    corr_id: str = "",
    q: str = "",
    level: str = "",
    limit: int | None = None,
    timeout_s: float = 20.0,
) -> list[dict[str, Any]]:
    base = loki_base_url()
    if not base:
        raise LokiUnavailable("TESIS_LOKI_URL no configurado")

    total_hours = float(hours or 0.0)
    if minutes is not None:
        total_hours += float(minutes) / 60.0
    if total_hours <= 0:
        total_hours = 1.0

    cap = limit if limit is not None else _limit_for_hours(total_hours)
    cap = max(1, min(50_000, int(cap)))

    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=total_hours)
    logql = build_logql(service=service, corr_id=corr_id, q=q, level=level)

    params = urllib.parse.urlencode(
        {
            "query": logql,
            "start": str(int(start.timestamp() * 1e9)),
            "end": str(int(end.timestamp() * 1e9)),
            "limit": str(cap),
            "direction": "forward",
        }
    )
    url = f"{base}/loki/api/v1/query_range?{params}"
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        _LOG.warning("loki HTTP %s: %s", exc.code, detail)
        raise LokiUnavailable(f"Loki HTTP {exc.code}") from exc
    except Exception as exc:
        _LOG.warning("loki unreachable: %s", exc)
        raise LokiUnavailable(f"{type(exc).__name__}: {exc}") from exc

    rows: list[dict[str, Any]] = []
    data = (body or {}).get("data") or {}
    result = data.get("result") or []
    for stream in result:
        labels = _labels_from_stream(stream.get("stream") or {})
        for ts_ns, line in stream.get("values") or []:
            try:
                ts = datetime.fromtimestamp(int(ts_ns) / 1e9, tz=timezone.utc)
                ts_iso = ts.isoformat().replace("+00:00", "Z")
            except Exception:
                ts_iso = str(ts_ns)
            parsed = _parse_line(str(line))
            level_out = parsed.get("level") or labels["level"]
            rows.append(
                {
                    "timestamp": ts_iso,
                    "compose_service": labels["compose_service"],
                    "container": labels["container"],
                    "role": labels["role"],
                    "family": parsed.get("family") or labels.get("family") or "",
                    "level": level_out,
                    "corr_id": parsed.get("corr_id") or "",
                    "logger": parsed.get("logger") or "",
                    "service": parsed.get("service") or "",
                    "job_id": parsed.get("job_id") or "",
                    "method": parsed.get("method") or "",
                    "phase": parsed.get("phase") or "",
                    "technique": parsed.get("technique") or "",
                    "participant_id": parsed.get("participant_id") or "",
                    "compare_id": parsed.get("compare_id") or "",
                    "duration_ms": parsed.get("duration_ms") or "",
                    "queue_wait_ms": parsed.get("queue_wait_ms") or "",
                    "ttft_ms": parsed.get("ttft_ms") or "",
                    "msg": parsed.get("msg") or "",
                    "line": parsed.get("line") or "",
                }
            )

    rows.sort(key=lambda r: (str(r.get("timestamp") or ""), str(r.get("compose_service") or "")))
    if len(rows) > cap:
        rows = rows[:cap]
    return rows


def build_corr_timeline(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Ordena hops de un corr_id y calcula latencias entre eventos."""
    ordered = sorted(rows, key=lambda r: str(r.get("timestamp") or ""))
    hops: list[dict[str, Any]] = []
    prev_ts: datetime | None = None
    for row in ordered:
        ts_raw = str(row.get("timestamp") or "")
        try:
            ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
        except Exception:
            ts = None
        gap_ms = None
        if ts is not None and prev_ts is not None:
            gap_ms = int((ts - prev_ts).total_seconds() * 1000)
        if ts is not None:
            prev_ts = ts
        hops.append(
            {
                "timestamp": ts_raw,
                "compose_service": row.get("compose_service"),
                "family": row.get("family"),
                "phase": row.get("phase"),
                "method": row.get("method"),
                "level": row.get("level"),
                "duration_ms": row.get("duration_ms"),
                "queue_wait_ms": row.get("queue_wait_ms"),
                "ttft_ms": row.get("ttft_ms"),
                "gap_ms": gap_ms,
                "msg": row.get("msg"),
                "job_id": row.get("job_id"),
            }
        )
    total_ms = None
    if hops:
        try:
            t0 = datetime.fromisoformat(str(hops[0]["timestamp"]).replace("Z", "+00:00"))
            t1 = datetime.fromisoformat(str(hops[-1]["timestamp"]).replace("Z", "+00:00"))
            total_ms = int((t1 - t0).total_seconds() * 1000)
        except Exception:
            total_ms = None
    return {"hops": hops, "count": len(hops), "wall_ms": total_ms}


def rows_to_csv(
    rows: list[dict[str, Any]],
    *,
    format: str = "full",
    window_label: str = "",
    service: str = "all",
) -> str:
    compact = (format or "full").strip().lower() == "compact"
    headers = [
        "timestamp",
        "compose_service",
        "role",
        "family",
        "container",
        "level",
        "corr_id",
        "job_id",
        "phase",
        "method",
        "duration_ms",
        "queue_wait_ms",
        "ttft_ms",
        "technique",
        "logger",
        "msg",
    ]
    if not compact:
        headers.append("line")

    generated = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    meta = (
        f"# window={window_label or 'custom'}; service={service or 'all'}; "
        f"rows={len(rows)}; format={'compact' if compact else 'full'}; "
        f"generated_at={generated}"
    )

    def cell(value: Any) -> str:
        text = "" if value is None else str(value)
        if any(ch in text for ch in (',', '"', "\n", "\r")):
            return '"' + text.replace('"', '""') + '"'
        return text

    lines = [meta, ",".join(headers)]
    for row in rows:
        vals = [cell(row.get(h)) for h in headers]
        lines.append(",".join(vals))
    return "\n".join(lines) + "\n"
