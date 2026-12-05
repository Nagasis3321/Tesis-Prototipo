"""Contrato Redis compartido API ↔ workers: tesis.worker.job/result.v1.

Keys por familia (default):
  tesis:w:{family}:jobs
  tesis:w:{family}:result:{job_id}
  tesis:w:{family}:result:{job_id}:notify
  tesis:w:{family}:meta

Las colas legacy (llmlingua/summarization) pueden fijar jobs_key/result_prefix
para no romper despliegues en curso.
"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any

_LOG = logging.getLogger(__name__)

SCHEMA_JOB = "tesis.worker.job.v1"
SCHEMA_RESULT = "tesis.worker.result.v1"


def _redis_url() -> str:
    return (os.environ.get("TESIS_REDIS_URL") or "redis://redis:6379/0").strip()


def redis_client():
    import redis  # type: ignore

    return redis.Redis.from_url(
        _redis_url(),
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=30,
    )


def _env_float(name: str, default: float, *, lo: float, hi: float) -> float:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, float(raw)))
    except ValueError:
        return default


def _env_int(name: str, default: int, *, lo: int, hi: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default


def remote_flag(env_name: str) -> bool:
    raw = (os.environ.get(env_name) or "").strip().lower()
    return raw in {"1", "true", "yes", "si", "sí", "on"}


@dataclass(frozen=True)
class QueueNames:
    family: str
    jobs_key: str
    result_prefix: str
    meta_key: str
    notify_suffix: str = ":notify"

    @classmethod
    def for_family(
        cls,
        family: str,
        *,
        jobs_key: str | None = None,
        result_prefix: str | None = None,
        meta_key: str | None = None,
    ) -> "QueueNames":
        fam = str(family or "").strip().lower() or "default"
        base = f"tesis:w:{fam}"
        return cls(
            family=fam,
            jobs_key=jobs_key or f"{base}:jobs",
            result_prefix=result_prefix or f"{base}:result:",
            meta_key=meta_key or f"{base}:meta",
        )

    def result_key(self, job_id: str) -> str:
        return self.result_prefix + job_id

    def notify_key(self, job_id: str) -> str:
        return self.result_key(job_id) + self.notify_suffix


@dataclass(frozen=True)
class JobEnvelope:
    """Envelope de job (schema tesis.worker.job.v1)."""

    job_id: str
    family: str
    payload: dict[str, Any]
    enqueued_at: float
    schema: str = SCHEMA_JOB

    def to_dict(self) -> dict[str, Any]:
        body = {
            "schema": self.schema,
            "job_id": self.job_id,
            "family": self.family,
            "enqueued_at": self.enqueued_at,
            **dict(self.payload or {}),
        }
        return body

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "JobEnvelope":
        job_id = str(data.get("job_id") or "")
        family = str(data.get("family") or "")
        payload = {
            k: v
            for k, v in data.items()
            if k not in {"schema", "job_id", "family", "enqueued_at"}
        }
        return cls(
            job_id=job_id,
            family=family,
            payload=payload,
            enqueued_at=float(data.get("enqueued_at") or 0.0),
            schema=str(data.get("schema") or SCHEMA_JOB),
        )


@dataclass(frozen=True)
class ResultEnvelope:
    ok: bool
    job_id: str
    family: str
    result: dict[str, Any]
    error: str | None = None
    schema: str = SCHEMA_RESULT

    def to_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "schema": self.schema,
            "ok": bool(self.ok),
            "job_id": self.job_id,
            "family": self.family,
        }
        if self.ok:
            body.update(dict(self.result or {}))
        else:
            body["error"] = self.error or "worker_error"
        return body


class QueueFullError(RuntimeError):
    def __init__(self, family: str, depth: int, max_depth: int) -> None:
        self.family = family
        self.depth = depth
        self.max_depth = max_depth
        super().__init__(f"{family}_queue_full depth={depth} max={max_depth}")


class RedisWorkerClient:
    """Cliente API/worker sobre una familia de cola."""

    def __init__(
        self,
        family: str,
        *,
        remote_env: str,
        timeout_env: str,
        max_env: str,
        default_timeout_s: float = 90.0,
        default_max_depth: int = 24,
        jobs_key: str | None = None,
        result_prefix: str | None = None,
        meta_key: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.family = str(family).strip().lower()
        self.remote_env = remote_env
        self.timeout_env = timeout_env
        self.max_env = max_env
        self.default_timeout_s = default_timeout_s
        self.default_max_depth = default_max_depth
        self.names = QueueNames.for_family(
            self.family,
            jobs_key=jobs_key,
            result_prefix=result_prefix,
            meta_key=meta_key,
        )
        self._client = client

    def enabled(self) -> bool:
        return remote_flag(self.remote_env)

    def timeout_s(self) -> float:
        return _env_float(self.timeout_env, self.default_timeout_s, lo=15.0, hi=180.0)

    def max_queue_depth(self) -> int:
        return _env_int(self.max_env, self.default_max_depth, lo=1, hi=128)

    def _r(self) -> Any:
        return self._client if self._client is not None else redis_client()

    def queue_depth(self, client: Any | None = None) -> int:
        r = client or self._r()
        try:
            return int(r.llen(self.names.jobs_key) or 0)
        except Exception:
            return 0

    def submit(self, payload: dict[str, Any]) -> str:
        r = self._r()
        depth = self.queue_depth(r)
        max_depth = self.max_queue_depth()
        if depth >= max_depth:
            raise QueueFullError(self.family, depth, max_depth)
        job_id = uuid.uuid4().hex
        body = dict(payload or {})
        if not str(body.get("corr_id") or "").strip():
            try:
                from prototipo.core.corr_id import get_corr_id

                cid = get_corr_id()
                if cid:
                    body["corr_id"] = cid
            except Exception:
                pass
        env = JobEnvelope(
            job_id=job_id,
            family=self.family,
            payload=body,
            enqueued_at=time.time(),
        )
        r.lpush(self.names.jobs_key, json.dumps(env.to_dict(), ensure_ascii=False))
        try:
            r.hset(
                self.names.meta_key,
                mapping={
                    "last_enqueue_ts": str(time.time()),
                    "depth": str(depth + 1),
                },
            )
        except Exception:
            pass
        return job_id

    def wait(self, job_id: str, *, timeout_s: float | None = None) -> dict[str, Any]:
        r = self._r()
        key = self.names.result_key(job_id)
        notify = self.names.notify_key(job_id)
        deadline = time.monotonic() + (
            timeout_s if timeout_s is not None else self.timeout_s()
        )

        raw = r.get(key)
        if raw:
            self._cleanup(r, key, notify)
            return self._parse_result(raw)

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            wait_s = max(1, min(5, int(remaining + 0.999)))
            try:
                r.brpop(notify, timeout=wait_s)
            except Exception as exc:
                _LOG.debug("%s wait brpop: %s", self.family, exc)
            raw = r.get(key)
            if raw:
                self._cleanup(r, key, notify)
                return self._parse_result(raw)
        raise TimeoutError(f"{self.family} remote timeout job={job_id}")

    def submit_and_wait(
        self,
        payload: dict[str, Any],
        *,
        release_cpu: bool = True,
        timeout_s: float | None = None,
    ) -> dict[str, Any]:
        t0 = time.time()
        job_id = self.submit(payload)
        if release_cpu:
            try:
                from prototipo.http.compare_limits import release_cpu_for_remote_wait

                release_cpu_for_remote_wait()
            except Exception:
                pass
        out = self.wait(job_id, timeout_s=timeout_s)
        out["remote_wait_ms"] = int(max(0.0, (time.time() - t0) * 1000.0))
        try:
            out["remote_queue_depth"] = self.queue_depth()
        except Exception:
            out["remote_queue_depth"] = -1
        return out

    def pop_job(self, client: Any | None = None, *, timeout_s: int = 5) -> dict[str, Any] | None:
        r = client or self._r()
        item = r.brpop(self.names.jobs_key, timeout=max(1, int(timeout_s)))
        if not item:
            return None
        _key, raw = item
        data = json.loads(raw)
        return data if isinstance(data, dict) else None

    def publish_result(
        self,
        job_id: str,
        result: dict[str, Any],
        *,
        client: Any | None = None,
        ttl_s: int = 120,
        ok: bool = True,
        error: str | None = None,
    ) -> None:
        r = client or self._r()
        if "ok" in result:
            body = dict(result)
            body.setdefault("job_id", job_id)
            body.setdefault("family", self.family)
            body.setdefault("schema", SCHEMA_RESULT)
        else:
            env = ResultEnvelope(
                ok=ok,
                job_id=job_id,
                family=self.family,
                result=dict(result or {}),
                error=error,
            )
            body = env.to_dict()
        key = self.names.result_key(job_id)
        notify = self.names.notify_key(job_id)
        ttl = max(30, int(ttl_s))
        r.setex(key, ttl, json.dumps(body, ensure_ascii=False))
        r.lpush(notify, "1")
        try:
            r.expire(notify, ttl)
        except Exception:
            pass

    def queue_status(self) -> dict[str, Any]:
        try:
            r = self._r()
            depth = self.queue_depth(r)
            meta = {}
            try:
                meta = r.hgetall(self.names.meta_key) or {}
            except Exception:
                meta = {}
            return {
                "remote": self.enabled(),
                "family": self.family,
                "depth": depth,
                "max_depth": self.max_queue_depth(),
                "timeout_s": self.timeout_s(),
                "jobs_key": self.names.jobs_key,
                "meta": meta,
                "ok": True,
            }
        except Exception as exc:
            return {
                "remote": self.enabled(),
                "family": self.family,
                "ok": False,
                "error": f"{type(exc).__name__}: {exc}"[:200],
            }

    @staticmethod
    def _cleanup(r: Any, key: str, notify: str) -> None:
        try:
            r.delete(key)
        except Exception:
            pass
        try:
            r.delete(notify)
        except Exception:
            pass

    @staticmethod
    def _parse_result(raw: str) -> dict[str, Any]:
        data = json.loads(raw)
        if data.get("ok"):
            return data
        raise RuntimeError(data.get("error") or "worker_error")
