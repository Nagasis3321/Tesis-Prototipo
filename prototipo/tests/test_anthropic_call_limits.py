"""Cupo por llamada Anthropic + backoff 429."""

from __future__ import annotations

import threading
import time

from prototipo.adapters.anthropic import limits as al


def test_anthropic_max_inflight_clamp(monkeypatch):
    monkeypatch.delenv("TESIS_ANTHROPIC_MAX_INFLIGHT", raising=False)
    assert al.anthropic_max_inflight() == 10
    monkeypatch.setenv("TESIS_ANTHROPIC_MAX_INFLIGHT", "8")
    assert al.anthropic_max_inflight() == 8
    monkeypatch.setenv("TESIS_ANTHROPIC_MAX_INFLIGHT", "99")
    assert al.anthropic_max_inflight() == 32


def test_anthropic_call_slot_serializes_when_one(monkeypatch):
    al.reset_anthropic_call_semaphores()
    monkeypatch.setenv("TESIS_ANTHROPIC_MAX_INFLIGHT", "1")
    held = threading.Event()
    second_entered = threading.Event()
    release_first = threading.Event()

    def _first() -> None:
        with al.anthropic_call_slot(where="t1"):
            held.set()
            release_first.wait(timeout=2.0)

    def _second() -> None:
        with al.anthropic_call_slot(where="t2"):
            second_entered.set()

    t1 = threading.Thread(target=_first)
    t2 = threading.Thread(target=_second)
    t1.start()
    assert held.wait(timeout=1.0)
    t2.start()
    time.sleep(0.1)
    assert not second_entered.is_set()
    release_first.set()
    t2.join(timeout=2.0)
    t1.join(timeout=2.0)
    assert second_entered.is_set()


def test_retry_after_and_backoff(monkeypatch):
    class _Resp:
        headers = {"retry-after": "1.5"}

    class _Exc(Exception):
        response = _Resp()
        status_code = 429

    wait = al.retry_backoff_seconds(0, _Exc("rate_limit"))
    assert 1.5 <= wait <= 2.0
    assert al.is_rate_or_server_error(_Exc("x"))
    assert al.anthropic_max_retries() >= 1
    monkeypatch.setenv("TESIS_ANTHROPIC_MAX_RETRIES", "5")
    assert al.anthropic_max_retries() == 5
