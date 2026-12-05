"""Cola Redis DistilBART / summarization — wrapper sobre workers.protocol."""

from __future__ import annotations

from typing import Any

from prototipo.workers.protocol import RedisWorkerClient

_CLIENT = RedisWorkerClient(
    "summarization",
    remote_env="TESIS_SUMMARIZATION_REMOTE",
    timeout_env="TESIS_SUMMARIZATION_REMOTE_TIMEOUT_S",
    max_env="TESIS_SUMMARIZATION_QUEUE_MAX",
    default_timeout_s=90.0,
    default_max_depth=16,
    jobs_key="tesis:s5:summarization:jobs",
    result_prefix="tesis:s5:summarization:result:",
    meta_key="tesis:s5:summarization:meta",
)

JOBS_KEY = _CLIENT.names.jobs_key
RESULT_PREFIX = _CLIENT.names.result_prefix
NOTIFY_SUFFIX = _CLIENT.names.notify_suffix


def remote_summarization_enabled() -> bool:
    return _CLIENT.enabled()


def remote_timeout_s() -> float:
    return _CLIENT.timeout_s()


def max_queue_depth() -> int:
    return _CLIENT.max_queue_depth()


def _client():
    return _CLIENT._r()


def queue_depth(client: Any | None = None) -> int:
    return _CLIENT.queue_depth(client)


def enqueue_job(payload: dict[str, Any]) -> str:
    return _CLIENT.submit(payload)


def wait_result(job_id: str, *, timeout_s: float | None = None) -> dict[str, Any]:
    return _CLIENT.wait(job_id, timeout_s=timeout_s)


def summarize_via_queue(
    *,
    origin: str,
    query: str,
    max_tokens: int,
    model_name: str,
    local_files_only: bool,
) -> str | None:
    out = _CLIENT.submit_and_wait(
        {
            "origin": origin,
            "query": query,
            "max_tokens": max_tokens,
            "model_name": model_name,
            "local_files_only": local_files_only,
        }
    )
    text = out.get("text")
    return str(text) if text is not None else None


def pop_job(client: Any, *, timeout_s: int = 5) -> dict[str, Any] | None:
    return _CLIENT.pop_job(client, timeout_s=timeout_s)


def publish_result(client: Any, job_id: str, result: dict[str, Any], *, ttl_s: int = 120) -> None:
    _CLIENT.publish_result(job_id, result, client=client, ttl_s=ttl_s)


def queue_status() -> dict[str, Any]:
    return _CLIENT.queue_status()
