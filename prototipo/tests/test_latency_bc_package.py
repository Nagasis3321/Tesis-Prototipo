"""Paquete B/C + ordenación recursos: familias S5, CPU/LLM slots, threads."""

import threading
import time

from prototipo.orchestration import is_control_technique
from prototipo.orchestration.orchestrator import (
    S5_FAMILY_LIGHT,
    S5_FAMILY_LLMLINGUA,
    S5_FAMILY_PRUNING,
    S5_FAMILY_SUMMARIZATION,
    acquire_s5_slot,
    heavy_s5_lock,
    heavy_s5_max,
    is_heavy_s5_technique,
    reset_s5_slot_semaphores,
    s5_family,
    s5_family_slots,
    s5_global_max,
)
from prototipo.runtime_threads import (
    apply_inference_thread_limits,
    effective_torch_threads,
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


def test_s5_family_classification():
    assert s5_family("identity") == S5_FAMILY_LIGHT
    assert s5_family("truncate_chars") == S5_FAMILY_LIGHT
    assert s5_family("rerank_then_truncate") == S5_FAMILY_LIGHT
    assert s5_family("llmlingua2") == S5_FAMILY_LLMLINGUA
    assert s5_family("rerank_then_llmlingua2") == S5_FAMILY_LLMLINGUA
    assert s5_family("pruning") == S5_FAMILY_PRUNING
    assert s5_family("rerank_then_summarization") == S5_FAMILY_SUMMARIZATION


def test_heavy_s5_max_env_and_semaphore(monkeypatch):
    reset_s5_slot_semaphores()
    monkeypatch.delenv("TESIS_HEAVY_S5_MAX", raising=False)
    monkeypatch.delenv("TESIS_S5_GLOBAL_MAX", raising=False)
    assert heavy_s5_max() == 1
    assert s5_global_max() == 1
    monkeypatch.setenv("TESIS_HEAVY_S5_MAX", "2")
    assert heavy_s5_max() == 2
    monkeypatch.setenv("TESIS_S5_GLOBAL_MAX", "4")
    assert s5_global_max() == 4
    monkeypatch.setenv("TESIS_HEAVY_S5_MAX", "99")
    assert heavy_s5_max() == 32
    reset_s5_slot_semaphores()
    monkeypatch.setenv("TESIS_S5_GLOBAL_MAX", "2")
    sem = heavy_s5_lock()
    assert sem.acquire(blocking=False)
    assert sem.acquire(blocking=False)
    assert not sem.acquire(blocking=False)
    sem.release()
    sem.release()


def test_family_slots_different_families_parallel(monkeypatch):
    """Dos familias distintas pueden adquirir a la vez bajo GLOBAL_MAX=2."""
    reset_s5_slot_semaphores()
    monkeypatch.setenv("TESIS_S5_GLOBAL_MAX", "2")
    monkeypatch.setenv("TESIS_S5_SLOTS_LLMLINGUA", "1")
    monkeypatch.setenv("TESIS_S5_SLOTS_PRUNING", "1")
    monkeypatch.setenv("TESIS_S5_SLOTS_SUMMARIZATION", "1")
    assert s5_family_slots(S5_FAMILY_LLMLINGUA) == 1

    held = threading.Event()
    both = threading.Event()
    errors: list[BaseException] = []

    def _hold(tid: str) -> None:
        try:
            with acquire_s5_slot(tid):
                held.set()
                both.wait(timeout=2.0)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=_hold, args=("llmlingua2",))
    t2 = threading.Thread(target=_hold, args=("pruning",))
    t1.start()
    assert held.wait(timeout=1.0)
    held.clear()
    t2.start()
    assert held.wait(timeout=1.0)
    both.set()
    t1.join(timeout=2.0)
    t2.join(timeout=2.0)
    assert not errors


def test_pruning_infer_semaphore_allows_parallel(monkeypatch):
    """Slots pruning>1 deben permitir encodes concurrentes (no Lock exclusivo)."""
    from prototipo.compression.modules.pruning import semantic as sem

    sem.reset_pruning_infer_semaphore()
    monkeypatch.setenv("TESIS_S5_SLOTS_PRUNING", "2")
    held = threading.Event()
    both = threading.Event()
    errors: list[BaseException] = []

    def _worker() -> None:
        try:
            s = sem._infer_semaphore()
            s.acquire()
            try:
                if held.is_set():
                    both.set()
                else:
                    held.set()
                    both.wait(timeout=1.0)
            finally:
                s.release()
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=_worker)
    t2 = threading.Thread(target=_worker)
    t1.start()
    t2.start()
    assert held.wait(timeout=1.0)
    both.set()
    t1.join(timeout=2.0)
    t2.join(timeout=2.0)
    assert not errors
    assert both.is_set()


def test_family_slots_same_family_serialized(monkeypatch):

    """Misma familia con slots=1: el segundo espera."""
    reset_s5_slot_semaphores()
    monkeypatch.setenv("TESIS_S5_GLOBAL_MAX", "4")
    monkeypatch.setenv("TESIS_S5_SLOTS_LLMLINGUA", "1")
    got_second = threading.Event()
    release_first = threading.Event()

    def _first() -> None:
        with acquire_s5_slot("llmlingua2"):
            release_first.wait(timeout=2.0)

    def _second() -> None:
        with acquire_s5_slot("rerank_then_llmlingua2"):
            got_second.set()

    t1 = threading.Thread(target=_first)
    t2 = threading.Thread(target=_second)
    t1.start()
    time.sleep(0.05)
    t2.start()
    time.sleep(0.1)
    assert not got_second.is_set()
    release_first.set()
    t2.join(timeout=2.0)
    t1.join(timeout=2.0)
    assert got_second.is_set()


def test_thread_budget_default_and_env(monkeypatch):
    monkeypatch.delenv("TESIS_TORCH_NUM_THREADS", raising=False)
    monkeypatch.delenv("TESIS_TORCH_HEAVY_THREADS", raising=False)
    assert _thread_budget() == 2
    # Default heavy = base (sin boost agresivo).
    assert _heavy_thread_budget() == 2
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "1")
    assert _thread_budget() == 1
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "99")
    assert _thread_budget() == 8
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "2")
    monkeypatch.setenv("TESIS_TORCH_HEAVY_THREADS", "6")
    assert _heavy_thread_budget() == 6
    with heavy_s5_thread_boost() as n:
        assert n == 6
    monkeypatch.setenv("TESIS_TORCH_HEAVY_THREADS", "2")
    with heavy_s5_thread_boost() as n:
        assert n == 2
        assert effective_torch_threads() == 2


def test_apply_inference_thread_limits_idempotent(monkeypatch):
    monkeypatch.setenv("TESIS_TORCH_NUM_THREADS", "4")
    n1 = apply_inference_thread_limits()
    n2 = apply_inference_thread_limits()
    assert n1 == n2 == 4


def test_compare_cpu_llm_slots_and_early_release(monkeypatch):
    from prototipo.http import compare_limits as cl

    monkeypatch.setenv("TESIS_COMPARE_CPU_INFLIGHT", "1")
    monkeypatch.setenv("TESIS_COMPARE_S4_INFLIGHT", "1")
    monkeypatch.setenv("TESIS_COMPARE_LLM_INFLIGHT", "1")
    cl.reset_compare_limit_semaphores()

    cpu_meta, release_cpu = cl.begin_compare_cpu_slot(where="t")
    assert cpu_meta["compare_inflight"] == 1.0
    # Segundo CPU debe esperar (no bloqueamos: non-blocking via status).
    assert not cl._cpu_semaphore().acquire(blocking=False)

    release_cpu()
    assert cl.compare_inflight_status()["compare_cpu_inflight"] == 0

    llm_meta, release_llm = cl.begin_compare_llm_slot(where="t/llm")
    assert llm_meta["compare_llm_inflight"] == 1.0
    release_llm()
    assert cl.compare_inflight_status()["compare_llm_inflight"] == 0


def test_on_s5_complete_releases_before_llm(monkeypatch):
    """El callback on_s5_complete corre antes de la fase LLM del orquestador."""
    from prototipo.core.context import ReducedContext, RepresentationKind, UserMessage
    from prototipo.core.identity import EchoLlmClient
    from prototipo.core.trials import LabeledContext, LabeledContextBundle
    from prototipo.orchestration.orchestrator import run_labeled_api_calls

    order = []

    def generate_fn(user_message, techniques, candidates=None, **kwargs):
        from prototipo.core.context import CandidateSet

        order.append("s5")
        tid = techniques[0] if isinstance(techniques[0], str) else "identity"
        if not isinstance(tid, str):
            tid = getattr(tid, "technique_id", "identity")
        reduced = ReducedContext(
            kind=RepresentationKind.TEXT,
            text="ctx",
            method_id=str(tid),
            tokens_in=10,
            tokens_out=5,
        )
        return LabeledContextBundle(
            user_message=user_message,
            candidates=candidates or CandidateSet(chunks=[]),
            contexts=[
                LabeledContext(
                    technique_id=str(tid),
                    order=0,
                    reduced=reduced,
                    user_message=user_message,
                )
            ],
        )

    class SlowEcho(EchoLlmClient):
        def complete(self, prompt):  # type: ignore[override]
            order.append("llm")
            time.sleep(0.05)
            return super().complete(prompt)

    def on_s5():
        order.append("release_cpu")

    monkeypatch.delenv("TESIS_S5_GLOBAL_MAX", raising=False)
    monkeypatch.delenv("TESIS_HEAVY_S5_MAX", raising=False)
    reset_s5_slot_semaphores()
    bundle = run_labeled_api_calls(
        "hola trámite dni",
        ["identity", "truncate_chars"],
        llm=SlowEcho(),
        generate_fn=generate_fn,
        on_s5_complete=on_s5,
    )
    assert len(bundle.results) == 2
    assert "release_cpu" in order
    # Se libera CPU cuando terminaron todos los S5 (pueden haber LLM light antes).
    assert order.count("s5") >= 2
    assert order.index("release_cpu") >= max(
        i for i, x in enumerate(order) if x == "s5"
    )


def test_cached_sentence_transformer_none_without_stack():
    from prototipo.adapters.elmisio.retrieval_stack import (
        cached_sentence_transformer,
        reset_retrieval_stack,
    )

    reset_retrieval_stack()
    assert cached_sentence_transformer() is None
