"""Cola Redis pruning/rerank — tesis:w:pruning:*."""

from __future__ import annotations

from typing import Any

from prototipo.workers.protocol import RedisWorkerClient

_CLIENT = RedisWorkerClient(
    "pruning",
    remote_env="TESIS_PRUNING_REMOTE",
    timeout_env="TESIS_PRUNING_REMOTE_TIMEOUT_S",
    max_env="TESIS_PRUNING_QUEUE_MAX",
    default_timeout_s=60.0,
    default_max_depth=12,
)

JOBS_KEY = _CLIENT.names.jobs_key
RESULT_PREFIX = _CLIENT.names.result_prefix


def remote_pruning_enabled() -> bool:
    return _CLIENT.enabled()


def remote_timeout_s() -> float:
    return _CLIENT.timeout_s()


def max_queue_depth() -> int:
    return _CLIENT.max_queue_depth()


def queue_depth(client: Any | None = None) -> int:
    return _CLIENT.queue_depth(client)


def enqueue_job(payload: dict[str, Any]) -> str:
    return _CLIENT.submit(payload)


def wait_result(job_id: str, *, timeout_s: float | None = None) -> dict[str, Any]:
    return _CLIENT.wait(job_id, timeout_s=timeout_s)


def compress_via_queue(payload: dict[str, Any]) -> dict[str, Any]:
    return _CLIENT.submit_and_wait(payload)


def pop_job(client: Any, *, timeout_s: int = 5) -> dict[str, Any] | None:
    return _CLIENT.pop_job(client, timeout_s=timeout_s)


def publish_result(client: Any, job_id: str, result: dict[str, Any], *, ttl_s: int = 120) -> None:
    _CLIENT.publish_result(job_id, result, client=client, ttl_s=ttl_s)


def queue_status() -> dict[str, Any]:
    return _CLIENT.queue_status()
