"""Métricas operativas (host, Redis, cupo, cliente) para `metrics_json`.

Se persisten por traza/brazo sin columnas SQL nuevas. Export admin las aplana.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

_LOG = logging.getLogger(__name__)

# Claves planas que export/admin/CODEBOOK documentan (además del bloque anidado).
OPS_FLAT_KEYS: tuple[str, ...] = (
    "host_cpu_pct",
    "host_ram_pct",
    "process_rss_mb",
    "ttft_ms",
    "llm_tok_s",
    "llm_retry_count",
    "llm_retry_backoff_ms",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
    "cost_claude_cache_usd",
    "redis_evicted_keys",
    "redis_expired_keys",
    "redis_keyspace_hits",
    "redis_keyspace_misses",
    "client_rtt_ms",
    "dwell_ms",
    "compare_inflight",
    "compare_inflight_max",
    "abandoned",
)

OPS_NESTED_KEYS: tuple[str, ...] = (
    "ops",
    "s4_quality",
    "human_ragas",
    "llm_http_errors",
)


def host_resource_snapshot() -> dict[str, Any]:
    """CPU/RAM del host y RSS del proceso al momento del sample (best-effort)."""
    out: dict[str, Any] = {
        "host_cpu_pct": None,
        "host_ram_pct": None,
        "process_rss_mb": None,
    }
    try:
        import psutil  # type: ignore

        out["host_cpu_pct"] = round(float(psutil.cpu_percent(interval=0)), 2)
        mem = psutil.virtual_memory()
        out["host_ram_pct"] = round(float(mem.percent), 2)
        proc = psutil.Process(os.getpid())
        out["process_rss_mb"] = round(float(proc.memory_info().rss) / (1024 * 1024), 2)
        return out
    except Exception:
        pass
    # Linux sin psutil: /proc
    try:
        with open("/proc/loadavg", encoding="utf-8") as fh:
            load1 = float(fh.read().split()[0])
        ncpu = max(1, os.cpu_count() or 1)
        out["host_cpu_pct"] = round(min(100.0, (load1 / ncpu) * 100.0), 2)
    except Exception:
        pass
    try:
        total = available = None
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    available = int(line.split()[1])
                if total is not None and available is not None:
                    break
        if total and available is not None and total > 0:
            used_pct = (1.0 - (available / total)) * 100.0
            out["host_ram_pct"] = round(used_pct, 2)
    except Exception:
        pass
    try:
        rss_pages = None
        with open(f"/proc/{os.getpid()}/statm", encoding="utf-8") as fh:
            rss_pages = int(fh.read().split()[1])
        page = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 4096
        if rss_pages is not None:
            out["process_rss_mb"] = round((rss_pages * page) / (1024 * 1024), 2)
    except Exception:
        pass
    return out


def redis_ops_snapshot(cache: Any = None) -> dict[str, Any]:
    """Evictions / keyspace hits del Redis de lab (best-effort)."""
    out: dict[str, Any] = {
        "redis_evicted_keys": None,
        "redis_expired_keys": None,
        "redis_keyspace_hits": None,
        "redis_keyspace_misses": None,
    }
    try:
        if cache is None:
            from prototipo.data.agent import data_agent

            cache = data_agent().cache
        client = getattr(cache, "_client", None)
        if client is None:
            info_fn = getattr(cache, "info_stats", None)
            if callable(info_fn):
                raw = info_fn() or {}
            else:
                return out
        else:
            raw = client.info("stats") or {}
        out["redis_evicted_keys"] = _opt_int(raw.get("evicted_keys"))
        out["redis_expired_keys"] = _opt_int(raw.get("expired_keys"))
        out["redis_keyspace_hits"] = _opt_int(raw.get("keyspace_hits"))
        out["redis_keyspace_misses"] = _opt_int(raw.get("keyspace_misses"))
    except Exception as exc:
        _LOG.debug("redis_ops_snapshot: %s", exc)
    return out


def compare_inflight_snapshot() -> dict[str, Any]:
    try:
        from prototipo.http.compare_limits import compare_inflight_status

        return dict(compare_inflight_status())
    except Exception:
        return {"compare_inflight": None, "compare_inflight_max": None}


def capture_ops_bundle(
    *,
    llm_extras: Optional[dict[str, Any]] = None,
    client_rtt_ms: Optional[int] = None,
    dwell_ms: Optional[int] = None,
    abandoned: Optional[bool] = None,
    include_host: bool = True,
    include_redis: bool = True,
) -> dict[str, Any]:
    """Snapshot listo para mezclar en un brazo / metrics_json."""
    bundle: dict[str, Any] = {}
    if include_host:
        bundle.update(host_resource_snapshot())
    if include_redis:
        bundle.update(redis_ops_snapshot())
    bundle.update(compare_inflight_snapshot())
    if llm_extras:
        for key in (
            "ttft_ms",
            "llm_tok_s",
            "llm_retry_count",
            "llm_retry_backoff_ms",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
            "cost_claude_cache_usd",
            "llm_http_errors",
        ):
            if key in llm_extras and llm_extras[key] is not None:
                bundle[key] = llm_extras[key]
    if client_rtt_ms is not None:
        bundle["client_rtt_ms"] = int(client_rtt_ms)
    if dwell_ms is not None:
        bundle["dwell_ms"] = int(dwell_ms)
    if abandoned is not None:
        bundle["abandoned"] = bool(abandoned)
    return {k: v for k, v in bundle.items() if v is not None}


def pick_ops_flat(source: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Extrae claves ops planas desde un run o metrics_json anidado."""
    source = source or {}
    nested = source.get("ops") if isinstance(source.get("ops"), dict) else {}
    metrics = source.get("metrics_json") if isinstance(source.get("metrics_json"), dict) else {}
    nested_m = metrics.get("ops") if isinstance(metrics.get("ops"), dict) else {}
    out: dict[str, Any] = {}
    for key in OPS_FLAT_KEYS:
        if key in source and source[key] is not None:
            out[key] = source[key]
        elif key in nested and nested[key] is not None:
            out[key] = nested[key]
        elif key in metrics and metrics[key] is not None:
            out[key] = metrics[key]
        elif key in nested_m and nested_m[key] is not None:
            out[key] = nested_m[key]
    return out


def merge_ops_into_run(run: dict[str, Any], ops: dict[str, Any]) -> dict[str, Any]:
    """Copia ops planas al run y deja un bloque `ops` anidado para auditoría."""
    clean = {k: v for k, v in (ops or {}).items() if v is not None}
    if not clean:
        return run
    run.update({k: v for k, v in clean.items() if k in OPS_FLAT_KEYS or k == "llm_http_errors"})
    prev = run.get("ops") if isinstance(run.get("ops"), dict) else {}
    run["ops"] = {**prev, **clean}
    return run


def _opt_int(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
