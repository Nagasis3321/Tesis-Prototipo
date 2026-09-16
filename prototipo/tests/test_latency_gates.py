"""Candado: las 7 palancas de latencia no rompen S5 ni el S6 único."""

from prototipo.orchestration import is_control_technique
from prototipo.secrets import anthropic_max_tokens, anthropic_model, anthropic_prompt_cache


def test_s6_is_haiku_with_output_cap_and_prompt_cache(monkeypatch):
    from prototipo import secrets as sec

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    monkeypatch.delenv("ANTHROPIC_MAX_TOKENS", raising=False)
    monkeypatch.delenv("ANTHROPIC_PROMPT_CACHE", raising=False)
    assert "haiku" in anthropic_model()
    assert anthropic_max_tokens() == 512
    assert anthropic_prompt_cache() is True


def test_identity_is_the_only_uncut_control():
    assert is_control_technique("identity")
    assert not is_control_technique("truncate_chars")
    assert not is_control_technique("llmlingua2")
    assert not is_control_technique("pruning")


def test_answer_cache_defaults_on_and_skips_empty(monkeypatch):
    from prototipo.data.agent import DataManagerAgent, _answer_cache_enabled
    from prototipo.data.cache.memory import MemoryCache

    monkeypatch.delenv("TESIS_ANSWER_CACHE", raising=False)
    assert _answer_cache_enabled() is True
    agent = DataManagerAgent(MemoryCache())
    agent.remember_answer("¿DNI?", "identity", "kb", {"answer": "", "latency_ms": 9})
    assert agent.recall_answer("¿DNI?", "identity", "kb") is None
    agent.remember_answer(
        "¿DNI?", "identity", "kb", {"answer": "RENAPER 8 a 14", "latency_ms": 4200}
    )
    hit = agent.recall_answer("¿DNI?", "identity", "kb")
    assert hit is not None
    assert hit["latency_ms"] == 4200
    assert hit["answer"] == "RENAPER 8 a 14"
