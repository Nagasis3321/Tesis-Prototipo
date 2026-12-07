"""Cola Redis LLMLingua: protocolo sin worker real (fake client)."""

from __future__ import annotations

from prototipo.workers import llmlingua_queue as q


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
        return key in self.kv or key in self.lists

    def get(self, key: str):
        return self.kv.get(key)

    def delete(self, key: str) -> None:
        self.kv.pop(key, None)
        self.lists.pop(key, None)

    def hset(self, key: str, mapping: dict | None = None, **kwargs):
        self.hash.setdefault(key, {}).update(mapping or kwargs)

    def hgetall(self, key: str) -> dict:
        return dict(self.hash.get(key) or {})


def test_enqueue_and_worker_roundtrip(monkeypatch):
    fake = _FakeRedis()
    q._CLIENT._client = fake
    monkeypatch.setenv("TESIS_LLMLINGUA_QUEUE_MAX", "10")

    job_id = q.enqueue_compress({"context": ["hola trámite"], "target_token": 40})
    assert job_id
    assert q.queue_depth(fake) == 1

    job = q.pop_job(fake, timeout_s=1)
    assert job is not None
    assert job["job_id"] == job_id
    assert job["context"] == ["hola trámite"]

    q.publish_result(
        fake,
        job_id,
        {"ok": True, "compressed_prompt": "hola", "compressed_tokens": 1},
    )
    out = q.wait_result(job_id, timeout_s=2)
    assert out["compressed_prompt"] == "hola"
    q._CLIENT._client = None


def test_queue_full_raises(monkeypatch):
    fake = _FakeRedis()
    q._CLIENT._client = fake
    monkeypatch.setenv("TESIS_LLMLINGUA_QUEUE_MAX", "1")
    q.enqueue_compress({"context": ["a"]})
    try:
        q.enqueue_compress({"context": ["b"]})
        assert False, "expected queue full"
    except RuntimeError as exc:
        assert "queue_full" in str(exc)
    finally:
        q._CLIENT._client = None


def test_ingress_order_documents_cache_first():
    from prototipo.runtime_ingress import ingress_order

    order = ingress_order()
    assert order[0] == "answer_cache"
    assert "process_llm" in order
    assert order.index("answer_cache") < order.index("process_retrieve")
