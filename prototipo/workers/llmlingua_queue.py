"""Cola Redis LLMLingua — wrapper sobre workers.protocol (keys legacy)."""

from __future__ import annotations

from typing import Any

from prototipo.workers.protocol import RedisWorkerClient

_CLIENT = RedisWorkerClient(
    "llmlingua",
    remote_env="TESIS_LLMLINGUA_REMOTE",
    timeout_env="TESIS_LLMLINGUA_REMOTE_TIMEOUT_S",
    max_env="TESIS_LLMLINGUA_QUEUE_MAX",
    default_timeout_s=90.0,
    default_max_depth=24,
    # Compat con despliegues existentes.
    jobs_key="tesis:s5:llmlingua:jobs",
    result_prefix="tesis:s5:llmlingua:result:",
    meta_key="tesis:s5:llmlingua:meta",
)

JOBS_KEY = _CLIENT.names.jobs_key
RESULT_PREFIX = _CLIENT.names.result_prefix
NOTIFY_SUFFIX = _CLIENT.names.notify_suffix
META_KEY = _CLIENT.names.meta_key


def remote_llmlingua_enabled() -> bool:
    return _CLIENT.enabled()


def remote_timeout_s() -> float:
    return _CLIENT.timeout_s()


def max_queue_depth() -> int:
    return _CLIENT.max_queue_depth()


def _client():
    return _CLIENT._r()


def queue_depth(client: Any | None = None) -> int:
    return _CLIENT.queue_depth(client)


def enqueue_compress(payload: dict[str, Any]) -> str:
    return _CLIENT.submit(payload)


def wait_result(job_id: str, *, timeout_s: float | None = None) -> dict[str, Any]:
    return _CLIENT.wait(job_id, timeout_s=timeout_s)


def compress_via_queue(
    *,
    context: list[str],
    target_token: int | None = None,
    rate: float | None = None,
    force_context_ids: list[int] | None = None,
    use_context_level_filter: bool = False,
    force_tokens: list[str] | None = None,
    force_reserve_digit: bool = True,
    model_name: str | None = None,
) -> dict[str, Any]:
    payload = {
        "context": list(context),
        "target_token": target_token,
        "rate": rate,
        "force_context_ids": list(force_context_ids or []),
        "use_context_level_filter": bool(use_context_level_filter),
        "force_tokens": list(force_tokens or ["\n", ".", "?", "!"]),
        "force_reserve_digit": bool(force_reserve_digit),
        "model_name": model_name,
    }
    return _CLIENT.submit_and_wait(payload)


def pop_job(client: Any, *, timeout_s: int = 5) -> dict[str, Any] | None:
    return _CLIENT.pop_job(client, timeout_s=timeout_s)


def publish_result(client: Any, job_id: str, result: dict[str, Any], *, ttl_s: int = 120) -> None:
    _CLIENT.publish_result(job_id, result, client=client, ttl_s=ttl_s)


def queue_status() -> dict[str, Any]:
    return _CLIENT.queue_status()
