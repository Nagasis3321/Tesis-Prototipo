"""Muestreo de CPU/RAM del VPS vía SSH (docker stats + load) durante oleadas.

Si no hay clave SSH o falla la conexión, el sampler queda en modo skipped
y no bloquea el kit (las métricas HTTP siguen siendo válidas).
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

DEFAULT_HOST = os.environ.get("TESIS_VPS_SSH", "isaac@189.24.33.28")
DEFAULT_KEY = Path(
    os.environ.get(
        "TESIS_VPS_SSH_KEY",
        str(Path.home() / ".ssh" / "id_ed25519_kvm8"),
    )
)
# Nombre real en Hostinger/NPM (compose project "tesis"); override con TESIS_API_CONTAINER.
DEFAULT_API_CONTAINER = os.environ.get("TESIS_API_CONTAINER", "tesis-api")

# Remoto en Python (evita quoting frágil de bash/printf y CRLF de Windows).
_REMOTE_SAMPLE = r"""
import json, subprocess, pathlib
api = __import__("os").environ.get("TESIS_API_CONTAINER", "ELMISIO-TESIS-API")

def sh(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""

stats_raw = sh(f"docker stats --no-stream --format '{{{{json .}}}}' {api}")
try:
    stats = json.loads(stats_raw) if stats_raw else {}
except Exception:
    stats = {}
load = sh("cut -d' ' -f1-3 /proc/loadavg")
mem = sh("free -m | awk '/Mem:/{print $2\",\"$3\",\"$7}'")
restarts = sh(f"docker inspect -f '{{{{.RestartCount}}}}' {api}")
status = sh(f"docker inspect -f '{{{{.State.Status}}}}' {api}")
ncpu_raw = sh("nproc") or sh("grep -c ^processor /proc/cpuinfo") or "1"
try:
    ncpu = max(1, int(ncpu_raw.strip().split()[0]))
except Exception:
    ncpu = 1
print(json.dumps({
    "docker_stats": stats,
    "loadavg": load,
    "mem_mb": mem,
    "restart_count": restarts,
    "status": status,
    "ncpu": ncpu,
}, ensure_ascii=False))
"""


def _parse_cpu_pct(raw: str | None) -> float | None:
    if not raw:
        return None
    s = str(raw).strip().rstrip("%")
    try:
        return float(s)
    except ValueError:
        return None


def _parse_mem_usage(raw: str | None) -> dict[str, Any]:
    """Parsea '123.4MiB / 1.9GiB' de docker stats."""
    out: dict[str, Any] = {"raw": raw}
    if not raw or "/" not in str(raw):
        return out
    left, _, right = str(raw).partition("/")
    out["used"] = left.strip()
    out["limit"] = right.strip()
    return out


def sample_once(
    *,
    host: str = DEFAULT_HOST,
    identity: Path | str = DEFAULT_KEY,
    api_container: str = DEFAULT_API_CONTAINER,
    timeout_s: float = 25.0,
) -> dict[str, Any]:
    """Una muestra remota. Lanza RuntimeError si SSH no está disponible."""
    key = Path(identity)
    if not key.is_file():
        raise RuntimeError(f"sin clave SSH {key}")
    remote_script = _REMOTE_SAMPLE.replace("\r\n", "\n").replace("\r", "\n")
    cmd = [
        "ssh",
        "-i",
        str(key),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=15",
        host,
        f"TESIS_API_CONTAINER={api_container} python3 -",
    ]
    proc = subprocess.run(
        cmd,
        input=remote_script,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()[:300]
        raise RuntimeError(f"ssh sample rc={proc.returncode}: {err}")
    line = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"sample JSON inválido: {line[:200]}") from exc

    stats = payload.get("docker_stats") or {}
    if isinstance(stats, str):
        try:
            stats = json.loads(stats)
        except json.JSONDecodeError:
            stats = {}
    cpu = _parse_cpu_pct(stats.get("CPUPerc") or stats.get("CPU %"))
    mem = _parse_mem_usage(stats.get("MemUsage") or stats.get("MEM USAGE"))
    mem_pct = _parse_cpu_pct(stats.get("MemPerc") or stats.get("MEM %"))
    try:
        restart_count = int(str(payload.get("restart_count") or "").strip() or "0")
    except ValueError:
        restart_count = None
    try:
        ncpu = max(1, int(payload.get("ncpu") or 1))
    except (TypeError, ValueError):
        ncpu = 1
    # docker stats CPUPerc es suma por núcleo (200% ≈ 2 cores al 100%).
    cpu_norm = (float(cpu) / ncpu) if cpu is not None else None
    return {
        "ts": time.time(),
        "cpu_pct": cpu,
        "cpu_norm_pct": cpu_norm,
        "ncpu": ncpu,
        "mem_pct": mem_pct,
        "mem": mem,
        "loadavg": payload.get("loadavg"),
        "mem_mb_host": payload.get("mem_mb"),
        "restart_count": restart_count,
        "status": payload.get("status"),
        "container": api_container,
    }


def summarize_samples(
    samples: list[dict[str, Any]],
    *,
    cpu_pct_max: float = 90.0,
    cpu_sustain_s: float = 60.0,
    baseline_restart: int | None = None,
) -> dict[str, Any]:
    """Agrega muestras y flags de STOP (CPU sostenida, restart, OOM)."""
    if not samples:
        return {
            "enabled": False,
            "n_samples": 0,
            "cpu_sustained_over_max": False,
            "restart_detected": False,
            "oom_suspected": False,
        }

    # Usar CPU normalizada (% de la máquina). Fallback: raw/ncpu si falta.
    def _norm(sample: dict[str, Any]) -> float | None:
        if sample.get("cpu_norm_pct") is not None:
            return float(sample["cpu_norm_pct"])
        raw = sample.get("cpu_pct")
        if raw is None:
            return None
        ncpu = float(sample.get("ncpu") or 1) or 1.0
        return float(raw) / ncpu

    cpus = [float(s["cpu_pct"]) for s in samples if s.get("cpu_pct") is not None]
    cpus_norm = [v for v in (_norm(s) for s in samples) if v is not None]
    mems = [float(s["mem_pct"]) for s in samples if s.get("mem_pct") is not None]
    restarts = [
        int(s["restart_count"])
        for s in samples
        if s.get("restart_count") is not None
    ]
    ncpu_seen = next((int(s["ncpu"]) for s in samples if s.get("ncpu")), 1)

    sustained = False
    if cpus_norm and len(samples) >= 2:
        # Ventana temporal continua sobre el umbral (fracción de host, no raw docker).
        over_start: float | None = None
        for s in samples:
            cpu = _norm(s)
            ts = float(s.get("ts") or 0)
            if cpu is not None and float(cpu) >= cpu_pct_max:
                if over_start is None:
                    over_start = ts
                elif ts - over_start >= cpu_sustain_s:
                    sustained = True
                    break
            else:
                over_start = None

    restart_detected = False
    if baseline_restart is not None and restarts:
        restart_detected = max(restarts) > baseline_restart
    elif len(set(restarts)) > 1:
        restart_detected = True

    oom = any(
        str(s.get("status") or "").lower() in {"exited", "dead", "oomkilled"}
        for s in samples
    )

    def _pct(vals: list[float], p: float) -> float | None:
        if not vals:
            return None
        ordered = sorted(vals)
        if len(ordered) == 1:
            return ordered[0]
        k = (len(ordered) - 1) * (p / 100.0)
        f = int(k)
        c = min(f + 1, len(ordered) - 1)
        if f == c:
            return ordered[f]
        return ordered[f] + (ordered[c] - ordered[f]) * (k - f)

    return {
        "enabled": True,
        "n_samples": len(samples),
        "ncpu": ncpu_seen,
        "cpu_pct_p50": _pct(cpus, 50),
        "cpu_pct_p95": _pct(cpus, 95),
        "cpu_pct_max_seen": max(cpus) if cpus else None,
        "cpu_norm_p50": _pct(cpus_norm, 50),
        "cpu_norm_p95": _pct(cpus_norm, 95),
        "cpu_norm_max_seen": max(cpus_norm) if cpus_norm else None,
        "mem_pct_p95": _pct(mems, 95),
        "mem_pct_max_seen": max(mems) if mems else None,
        "loadavg_last": samples[-1].get("loadavg"),
        "restart_baseline": baseline_restart,
        "restart_max": max(restarts) if restarts else None,
        "cpu_sustained_over_max": sustained,
        "restart_detected": restart_detected,
        "oom_suspected": oom,
        "samples": samples,
    }


class HostSampler:
    """Hilo daemon que muestrea el host cada `interval_s` segundos."""

    def __init__(
        self,
        *,
        host: str = DEFAULT_HOST,
        identity: Path | str = DEFAULT_KEY,
        api_container: str = DEFAULT_API_CONTAINER,
        interval_s: float = 8.0,
        cpu_pct_max: float = 90.0,
        cpu_sustain_s: float = 60.0,
    ) -> None:
        self.host = host
        self.identity = Path(identity)
        self.api_container = api_container
        self.interval_s = max(3.0, float(interval_s))
        self.cpu_pct_max = cpu_pct_max
        self.cpu_sustain_s = cpu_sustain_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._samples: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self.skipped_reason: str | None = None
        self.baseline_restart: int | None = None

    def available(self) -> bool:
        return self.identity.is_file()

    def start(self) -> dict[str, Any]:
        if not self.available():
            self.skipped_reason = f"sin clave SSH {self.identity}"
            return {"enabled": False, "skipped": self.skipped_reason}
        try:
            first = sample_once(
                host=self.host,
                identity=self.identity,
                api_container=self.api_container,
            )
        except Exception as exc:
            self.skipped_reason = str(exc)[:240]
            return {"enabled": False, "skipped": self.skipped_reason}
        self.baseline_restart = first.get("restart_count")
        with self._lock:
            self._samples = [first]
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="prepublic-host-sampler", daemon=True
        )
        self._thread.start()
        return {"enabled": True, "baseline": first}

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            try:
                sample = sample_once(
                    host=self.host,
                    identity=self.identity,
                    api_container=self.api_container,
                )
                with self._lock:
                    self._samples.append(sample)
            except Exception as exc:
                with self._lock:
                    self._samples.append(
                        {
                            "ts": time.time(),
                            "error": str(exc)[:200],
                        }
                    )

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=self.interval_s + 5.0)
        with self._lock:
            samples = list(self._samples)
        if self.skipped_reason and not samples:
            return {
                "enabled": False,
                "skipped": self.skipped_reason,
                "n_samples": 0,
                "cpu_sustained_over_max": False,
                "restart_detected": False,
                "oom_suspected": False,
            }
        summary = summarize_samples(
            samples,
            cpu_pct_max=self.cpu_pct_max,
            cpu_sustain_s=self.cpu_sustain_s,
            baseline_restart=self.baseline_restart,
        )
        if self.skipped_reason:
            summary["skipped"] = self.skipped_reason
        return summary
