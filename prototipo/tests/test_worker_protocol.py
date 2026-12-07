"""Protocolo Redis worker v1 (fake client)."""

from __future__ import annotations

import json

from prototipo.workers.protocol import QueueFullError, RedisWorkerClient


class _FakeRedis:
    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}
        self.kv: dict[str, str] = {}
        self.hash: dict[str, dict[str, str]] = {}

    def llen(self, key: str) -> int:
        return len(self.lists.get(key) or [])

    def lpush(self, key: str, value: str) -> int:
        self.lists.setdefault(key, []).insert(0, value)
        return len(self.lists[key])

    def brpop(self, key: str, timeout: int = 0):
        rows = self.lists.get(key) or []
        if not rows:
            return None
        return key, rows.pop()

    def setex(self, key: str, _ttl: int, value: str) -> None:
        self.kv[key] = value

    def expire(self, key: str, _ttl: int) -> bool:
        return True

    def get(self, key: str):
        return self.kv.get(key)

    def delete(self, key: str) -> None:
        self.kv.pop(key, None)
        self.lists.pop(key, None)

    def hset(self, key: str, mapping: dict | None = None, **kwargs):
        self.hash.setdefault(key, {}).update(mapping or kwargs)

    def hgetall(self, key: str) -> dict:
        return dict(self.hash.get(key) or {})


def test_protocol_enqueue_wait_roundtrip(monkeypatch):
    fake = _FakeRedis()
    client = RedisWorkerClient(
        "s4",
        remote_env="TESIS_S4_REMOTE",
        timeout_env="TESIS_S4_REMOTE_TIMEOUT_S",
        max_env="TESIS_S4_QUEUE_MAX",
        default_max_depth=8,
        client=fake,
    )
    monkeypatch.setenv("TESIS_S4_QUEUE_MAX", "8")
    job_id = client.submit({"text": "hola"})
    job = client.pop_job(fake, timeout_s=1)
    assert job is not None
    assert job["job_id"] == job_id
    assert job["family"] == "s4"
    assert job["schema"] == "tesis.worker.job.v1"
    client.publish_result(job_id, {"ok": True, "candidates": []}, client=fake)
    out = client.wait(job_id, timeout_s=2)
    assert out["ok"] is True


def test_protocol_queue_full(monkeypatch):
    fake = _FakeRedis()
    client = RedisWorkerClient(
        "pruning",
        remote_env="TESIS_PRUNING_REMOTE",
        timeout_env="TESIS_PRUNING_REMOTE_TIMEOUT_S",
        max_env="TESIS_PRUNING_QUEUE_MAX",
        default_max_depth=1,
        client=fake,
    )
    monkeypatch.setenv("TESIS_PRUNING_QUEUE_MAX", "1")
    client.submit({"x": 1})
    try:
        client.submit({"x": 2})
        assert False, "expected QueueFullError"
    except QueueFullError as exc:
        assert exc.family == "pruning"
        assert "queue_full" in str(exc)


def test_llmlingua_wrapper_uses_legacy_keys(monkeypatch):
    from prototipo.workers import llmlingua_queue as q

    fake = _FakeRedis()
    q._CLIENT._client = fake
    monkeypatch.setenv("TESIS_LLMLINGUA_QUEUE_MAX", "10")
    job_id = q.enqueue_compress({"context": ["a"], "target_token": 10})
    assert q.JOBS_KEY == "tesis:s5:llmlingua:jobs"
    assert q.queue_depth(fake) == 1
    job = q.pop_job(fake, timeout_s=1)
    assert job["job_id"] == job_id
    q.publish_result(fake, job_id, {"ok": True, "compressed_prompt": "a"})
    out = q.wait_result(job_id, timeout_s=2)
    assert out["compressed_prompt"] == "a"
    q._CLIENT._client = None
