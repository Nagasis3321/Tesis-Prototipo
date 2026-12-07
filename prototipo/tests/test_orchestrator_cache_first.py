"""Orquestador Redis-first: 2º hit congela tiempos servidor; rating no reaparece."""

from __future__ import annotations

from prototipo.data.arm_compute import (
    build_record_from_s4_s5,
    bump_hit_count,
    compute_arm_key,
    hydrate_server_timings,
)
from prototipo.orchestration import gateway as gw
from prototipo.orchestration.gateway import technique_family


class _MemAgent:
    def __init__(self) -> None:
        self.store: dict[str, dict] = {}

    def remember_arm_compute(self, arm_key: str, record: dict) -> None:
        self.store[arm_key] = dict(record)

    def recall_arm_compute(self, arm_key: str):
        return self.store.get(arm_key)


def test_technique_family_map():
    assert technique_family("identity") == "local"
    assert technique_family("truncate") == "local"
    assert technique_family("pruning") == "pruning"
    assert technique_family("rerank") == "pruning"
    assert technique_family("llmlingua2") == "llmlingua"
    assert technique_family("summarization") == "summarization"


def test_second_call_same_retrieve_reduce_ms(monkeypatch):
    agent = _MemAgent()

    def _fake_data_agent():
        return agent

    monkeypatch.setattr("prototipo.data.agent.data_agent", _fake_data_agent)

    # persist/recall import data_agent lazily from prototipo.data.agent
    miss = gw.persist_arm_server(
        question="renovar licencia",
        technique_id="pruning",
        kb_fingerprint="kb",
        retrieve_ms=4200,
        reduce_ms=900,
        tokens_in=80,
        tokens_out=30,
        compressed_context="ctx",
    )
    assert miss["report"]["retrieve_ms"] == 4200
    arm_key = miss["identity"]["arm_key"]
    assert arm_key in agent.store

    hit = gw.recall_arm_server(
        question="renovar licencia",
        technique_id="pruning",
        kb_fingerprint="kb",
    )
    assert hit is not None
    assert hit["retrieve_ms"] == 4200
    assert hit["reduce_ms"] == 900
    assert hit["compressed_context"] == "ctx"
    assert "likert" not in hit
    assert "rating" not in hit

    stored = agent.recall_arm_compute(arm_key)
    assert stored is not None
    assert "likert" not in stored
    assert int(stored["serving"]["hit_count"]) >= 1


def test_hydrate_independent_of_user_rating():
    record = build_record_from_s4_s5(
        question="q",
        technique_id="identity",
        retrieve_ms=100,
        reduce_ms=5,
    )
    record["likert"] = 7
    record["report"]["choice"] = "A"
    hit = hydrate_server_timings(record)
    assert hit["retrieve_ms"] == 100
    assert "likert" not in hit
    assert "choice" not in hit

    key_a = compute_arm_key(question="q", technique_id="identity")
    key_b = compute_arm_key(question="q", technique_id="identity")
    assert key_a == key_b
    bumped = bump_hit_count(record)
    assert bumped["serving"]["hit_count"] == 1
