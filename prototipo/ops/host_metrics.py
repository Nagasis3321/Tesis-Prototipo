"""Telemetría host/contenedores para Admin (Docker Engine API + Redis ring)."""

from __future__ import annotations

import json
import logging
import os
import socket
import threading
import time
from datetime import datetime, timezone
from http.client import HTTPConnection
from typing import Any, Optional
from urllib.parse import quote

from prototipo.ops.budgets import TRACKED_CONTAINERS, annotate_budget

_LOG = logging.getLogger(__name__)

DOCKER_SOCK = (os.environ.get("TESIS_DOCKER_SOCK") or "/var/run/docker.sock").strip()
RING_KEY = "tesis:host:metrics:ring"
RING_MAX = 2880  # 4 h @ 5s
SAMPLE_INTERVAL_S = float((os.environ.get("TESIS_HOST_METRICS_INTERVAL_S") or "5").strip() or "5")
ENABLED_ENV = "TESIS_HOST_METRICS"

_sampler_stop = threading.Event()
_sampler_thread: threading.Thread | None = None
_last_snapshot: dict[str, Any] | None = None
_last_lock = threading.Lock()


class _UnixHTTPConnection(HTTPConnection):
    def __init__(self, sock_path: str, timeout: float = 8.0) -> None:
        super().__init__("localhost", timeout=timeout)
        self._sock_path = sock_path

    def connect(self) -> None:  # noqa: D401
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self._sock_path)
        self.sock = sock


def metrics_enabled() -> bool:
    raw = (os.environ.get(ENABLED_ENV) or "").strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    # Auto: socket presente.
    return os.path.exists(DOCKER_SOCK)


def _docker_get(path: str, timeout: float = 8.0) -> Any:
    conn = _UnixHTTPConnection(DOCKER_SOCK, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status >= 400:
            raise RuntimeError(f"docker API {resp.status}: {body[:200]!r}")
        if not body:
            return None
        return json.loads(body.decode("utf-8"))
    finally:
        conn.close()


def _parse_mem_bytes(stats: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    mem = stats.get("memory_stats") or {}
    usage = mem.get("usage")
    limit = mem.get("limit")
    if usage is None:
        return None, None, None
    try:
        used = float(usage)
        lim = float(limit) if limit else None
        # Restar cache si está.
        cache = 0.0
        stats_inner = mem.get("stats") or {}
        if "cache" in stats_inner:
            cache = float(stats_inner.get("cache") or 0)
        used_adj = max(0.0, used - cache)
        pct = (used_adj / lim * 100.0) if lim and lim > 0 else None
        return used_adj / (1024 * 1024), (lim / (1024 * 1024) if lim else None), pct
    except (TypeError, ValueError):
        return None, None, None


def _parse_cpu_pct(stats: dict[str, Any], ncpu: int) -> float | None:
    try:
        cpu = stats.get("cpu_stats") or {}
        pre = stats.get("precpu_stats") or {}
        cpu_total = float((cpu.get("cpu_usage") or {}).get("total_usage") or 0)
        pre_total = float((pre.get("cpu_usage") or {}).get("total_usage") or 0)
        sys = float(cpu.get("system_cpu_usage") or 0)
        pre_sys = float(pre.get("system_cpu_usage") or 0)
        online = cpu.get("online_cpus") or ncpu or 1
        delta = cpu_total - pre_total
        sys_delta = sys - pre_sys
        if sys_delta <= 0 or delta < 0:
            return None
        return (delta / sys_delta) * float(online) * 100.0
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _host_proc_snapshot(ncpu: int) -> dict[str, Any]:
    loadavg = None
    load1 = load5 = load15 = None
    try:
        with open("/proc/loadavg", encoding="utf-8") as fh:
            parts = fh.read().split()
        loadavg = " ".join(parts[:3])
        load1, load5, load15 = float(parts[0]), float(parts[1]), float(parts[2])
    except Exception:
        pass
    mem_total_mb = mem_used_mb = mem_avail_mb = mem_pct = None
    try:
        total = avail = None
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total = int(line.split()[1]) / 1024.0
                elif line.startswith("MemAvailable:"):
                    avail = int(line.split()[1]) / 1024.0
                if total is not None and avail is not None:
                    break
        if total and avail is not None:
            mem_total_mb = round(total, 1)
            mem_avail_mb = round(avail, 1)
            mem_used_mb = round(total - avail, 1)
            mem_pct = round((1.0 - avail / total) * 100.0, 2)
    except Exception:
        pass
    disk_pct = disk_used_gb = disk_total_gb = None
    try:
        st = os.statvfs("/")
        total_b = st.f_blocks * st.f_frsize
        free_b = st.f_bavail * st.f_frsize
        used_b = total_b - free_b
        if total_b > 0:
            disk_total_gb = round(total_b / (1024**3), 2)
            disk_used_gb = round(used_b / (1024**3), 2)
            disk_pct = round(used_b / total_b * 100.0, 2)
    except Exception:
        pass
    cpu_approx = None
    if load1 is not None and ncpu > 0:
        cpu_approx = round(min(100.0 * ncpu, load1 / ncpu * 100.0), 2)
    return {
        "loadavg": loadavg,
        "load1": load1,
        "load5": load5,
        "load15": load15,
        "mem_total_mb": mem_total_mb,
        "mem_used_mb": mem_used_mb,
        "mem_avail_mb": mem_avail_mb,
        "mem_pct": mem_pct,
        "disk_pct": disk_pct,
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "cpu_approx_pct": cpu_approx,
    }


def _container_stats(name: str, ncpu: int) -> dict[str, Any] | None:
    try:
        # Docker Engine: /containers/{id}/stats?stream=false
        encoded = quote(name, safe="")
        raw = _docker_get(f"/containers/{encoded}/stats?stream=false", timeout=6.0)
        if not isinstance(raw, dict):
            return None
        cpu = _parse_cpu_pct(raw, ncpu)
        used_mb, limit_mb, mem_pct = _parse_mem_bytes(raw)
        row = {
            "container": name,
            "compose_service": name.replace("tesis-", "").replace("ELMISIO-TESIS-", "").lower(),
            "cpu_pct": round(cpu, 2) if cpu is not None else None,
            "mem_used_mb": round(used_mb, 1) if used_mb is not None else None,
            "mem_limit_mb": round(limit_mb, 1) if limit_mb is not None else None,
            "mem_pct": round(mem_pct, 2) if mem_pct is not None else None,
        }
        # Mejor compose_service vía budgets map.
        from prototipo.ops.budgets import CONTAINER_TO_SERVICE

        row["compose_service"] = CONTAINER_TO_SERVICE.get(name) or row["compose_service"]
        return annotate_budget(row)
    except Exception as exc:
        _LOG.debug("stats %s: %s", name, exc)
        return None


def collect_snapshot() -> dict[str, Any]:
    """Un sample completo host + contenedores tracked."""
    ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    ncpu = max(1, os.cpu_count() or 1)
    docker_ok = False
    try:
        info = _docker_get("/info", timeout=5.0)
        if isinstance(info, dict):
            docker_ok = True
            ncpu = max(1, int(info.get("NCPU") or ncpu))
    except Exception as exc:
        _LOG.warning("docker /info: %s", exc)

    host = _host_proc_snapshot(ncpu)
    containers: list[dict[str, Any]] = []
    if docker_ok:
        for name in TRACKED_CONTAINERS:
            row = _container_stats(name, ncpu)
            if row:
                containers.append(row)

    near = [c["compose_service"] for c in containers if c.get("near_ceiling")]
    return {
        "ts": ts,
        "epoch": time.time(),
        "ncpu": ncpu,
        "docker_ok": docker_ok,
        "host": host,
        "containers": containers,
        "near_ceiling": near,
        "enabled": metrics_enabled(),
    }


def _redis():
    try:
        from prototipo.workers.protocol import redis_client

        return redis_client()
    except Exception:
        return None


def push_ring(snapshot: dict[str, Any]) -> None:
    client = _redis()
    if client is None:
        return
    try:
        # Ring liviano: host + cpu/mem por servicio (sin blobs).
        lean = {
            "ts": snapshot.get("ts"),
            "epoch": snapshot.get("epoch"),
            "ncpu": snapshot.get("ncpu"),
            "host": snapshot.get("host"),
            "near_ceiling": snapshot.get("near_ceiling"),
            "containers": [
                {
                    "compose_service": c.get("compose_service"),
                    "container": c.get("container"),
                    "cpu_pct": c.get("cpu_pct"),
                    "mem_pct": c.get("mem_pct"),
                    "mem_used_mb": c.get("mem_used_mb"),
                    "near_ceiling": c.get("near_ceiling"),
                    "budget_cpus": c.get("budget_cpus"),
                    "budget_mem_gb": c.get("budget_mem_gb"),
                }
                for c in (snapshot.get("containers") or [])
            ],
        }
        pipe = client.pipeline()
        pipe.lpush(RING_KEY, json.dumps(lean, ensure_ascii=False))
        pipe.ltrim(RING_KEY, 0, RING_MAX - 1)
        pipe.execute()
    except Exception as exc:
        _LOG.debug("ring push: %s", exc)


def history(minutes: float = 60.0) -> list[dict[str, Any]]:
    client = _redis()
    if client is None:
        with _last_lock:
            return [_last_snapshot] if _last_snapshot else []
    try:
        raw_items = client.lrange(RING_KEY, 0, RING_MAX - 1) or []
    except Exception:
        return []
    cutoff = time.time() - max(1.0, float(minutes)) * 60.0
    out: list[dict[str, Any]] = []
    for raw in raw_items:
        try:
            item = json.loads(raw)
        except Exception:
            continue
        if float(item.get("epoch") or 0) >= cutoff:
            out.append(item)
    out.sort(key=lambda x: float(x.get("epoch") or 0))
    return out


def latest() -> dict[str, Any]:
    global _last_snapshot
    with _last_lock:
        if _last_snapshot is not None:
            return dict(_last_snapshot)
    if not metrics_enabled():
        return {
            "ts": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "enabled": False,
            "docker_ok": False,
            "host": {},
            "containers": [],
            "near_ceiling": [],
            "ncpu": os.cpu_count() or 1,
        }
    snap = collect_snapshot()
    with _last_lock:
        _last_snapshot = snap
    return snap


def _sampler_loop() -> None:
    while not _sampler_stop.is_set():
        try:
            if metrics_enabled():
                snap = collect_snapshot()
                with _last_lock:
                    global _last_snapshot
                    _last_snapshot = snap
                push_ring(snap)
        except Exception as exc:
            _LOG.warning("host metrics sample: %s", exc)
        _sampler_stop.wait(max(2.0, SAMPLE_INTERVAL_S))


def start_sampler() -> None:
    global _sampler_thread
    if not metrics_enabled():
        _LOG.info("host metrics sampler skipped (TESIS_HOST_METRICS off / no docker.sock)")
        return
    if _sampler_thread and _sampler_thread.is_alive():
        return
    _sampler_stop.clear()
    _sampler_thread = threading.Thread(target=_sampler_loop, name="host-metrics", daemon=True)
    _sampler_thread.start()
    _LOG.info("host metrics sampler started interval=%ss", SAMPLE_INTERVAL_S)


def stop_sampler() -> None:
    _sampler_stop.set()


def rows_to_csv(history_rows: list[dict[str, Any]], *, window_label: str = "1h") -> str:
    generated = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    headers = [
        "timestamp",
        "load1",
        "host_mem_pct",
        "host_mem_used_mb",
        "disk_pct",
        "compose_service",
        "cpu_pct",
        "mem_pct",
        "mem_used_mb",
        "budget_cpus",
        "budget_mem_gb",
        "near_ceiling",
    ]
    lines = [
        f"# window={window_label}; rows_samples={len(history_rows)}; generated_at={generated}",
        ",".join(headers),
    ]

    def cell(v: Any) -> str:
        text = "" if v is None else str(v)
        if any(ch in text for ch in (",", '"', "\n", "\r")):
            return '"' + text.replace('"', '""') + '"'
        return text

    for sample in history_rows:
        host = sample.get("host") or {}
        base = [
            sample.get("ts"),
            host.get("load1"),
            host.get("mem_pct"),
            host.get("mem_used_mb"),
            host.get("disk_pct"),
        ]
        containers = sample.get("containers") or []
        if not containers:
            lines.append(",".join(cell(x) for x in base + ["", "", "", "", "", "", ""]))
            continue
        for c in containers:
            lines.append(
                ",".join(
                    cell(x)
                    for x in base
                    + [
                        c.get("compose_service"),
                        c.get("cpu_pct"),
                        c.get("mem_pct"),
                        c.get("mem_used_mb"),
                        c.get("budget_cpus"),
                        c.get("budget_mem_gb"),
                        c.get("near_ceiling"),
                    ]
                )
            )
    return "\n".join(lines) + "\n"
