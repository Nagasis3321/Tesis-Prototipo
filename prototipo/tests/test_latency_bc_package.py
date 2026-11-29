"""Paquete B/C: threads, heavy S5, MiniLM compartido (sin pesos reales)."""

from prototipo.orchestration import is_control_technique
from prototipo.orchestration.orchestrator import is_heavy_s5_technique
from prototipo.runtime_threads import (
    apply_inference_thread_limits,
    heavy_s5_thread_boost,
    _heavy_thread_budget,
    _thread_budget,
)


def test_heavy_s5_markers():
    assert is_control_technique("identity")
    assert not is_heavy_s5_technique("identity")
    assert not is_heavy_s5_technique("truncate_chars")
    assert is_heavy_s5_technique("llmlingua2")
    assert is_heavy_s5_technique("pruning")
    assert is_heavy_s5_technique("rerank_then_llmlingua2")
    assert is_heavy_s5_technique("rerank_then_pruning")
    assert is_heavy_s5_technique("rerank_then_summarization")
    assert not is_heavy_s5_technique("rerank_then_truncate")


def test_thread_budget_default_and_env(monkeypatch):
    monkeypatch.delenv("TESIS_TORCH_NUM_THREADS", raising=False)
    monkeypatch.delenv("TESIS_TORCH_HEAVY_THREADS", raising=False)
    assert _thread_budget() == 2
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "1")
    assert _thread_budget() == 1
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "99")
    assert _thread_budget() == 8
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "2")
    monkeypatch.setenv("TESIS_TORCH_HEAVY_THREADS", "6")
    assert _heavy_thread_budget() == 6
    with heavy_s5_thread_boost() as n:
        assert n == 6


def test_apply_inference_thread_limits_idempotent(monkeypatch):
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "4")
    n1 = apply_inference_thread_limits()
    n2 = apply_inference_thread_limits()
    assert n1 == n2 == 4


def test_cached_sentence_transformer_none_without_stack():
    from prototipo.adapters.elmisio.retrieval_stack import (
        cached_sentence_transformer,
        reset_retrieval_stack,
    )

    reset_retrieval_stack()
    assert cached_sentence_transformer() is None
