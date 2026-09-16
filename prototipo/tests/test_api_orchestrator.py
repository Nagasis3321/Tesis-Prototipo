"""Orquestador: S1 → una tubería por técnica (comprimir + API) en paralelo."""

import time

import pytest

from prototipo.core.context import (
    CandidateSet,
    Chunk,
    ReducedContext,
    RepresentationKind,
    UserMessage,
)
from prototipo.core.exceptions import TooManyTechniquesError
from prototipo.core.identity import EchoLlmClient, IdentityPromptBuilder
from prototipo.core.trials import LabeledApiBundle, LabeledContext, LabeledContextBundle
from prototipo.http.prompting import load_compare_template
from prototipo.orchestration import is_control_technique, run_labeled_api_calls


QUESTION = "¿Cuál es el horario del registro?"


def _reduced(technique_id: str) -> ReducedContext:
    return ReducedContext(
        kind=RepresentationKind.TEXT,
        text=f"contexto-{technique_id}",
        method_id=technique_id,
    )


def fake_generate(user_message, techniques, candidates=None, **kwargs):
    contexts = [
        LabeledContext(
            technique_id=str(item),
            order=i,
            reduced=_reduced(str(item)),
            user_message=user_message,
        )
        for i, item in enumerate(techniques)
    ]
    return LabeledContextBundle(
        user_message=user_message,
        candidates=candidates or CandidateSet(),
        contexts=contexts,
    )


class SpyPromptBuilder:
    def __init__(self):
        self.calls: list[dict] = []
        self._inner = IdentityPromptBuilder()

    def build(self, query, reduced, template, method_id, token_counter):
        self.calls.append(
            {
                "query": query,
                "query_text": query.text,
                "reduced": reduced,
                "template": template,
                "method_id": method_id,
            }
        )
        return self._inner.build(query, reduced, template, method_id, token_counter)


def test_two_techniques_yield_two_labeled_results_same_user_message():
    bundle = run_labeled_api_calls(
        QUESTION,
        ["truncate", "llmlingua"],
        generate_fn=fake_generate,
    )

    assert isinstance(bundle, LabeledApiBundle)
    assert len(bundle.results) == 2
    ids = {item.technique_id for item in bundle.results}
    assert ids == {"truncate", "llmlingua"}
    assert all(item.user_message.text == QUESTION for item in bundle.results)
    assert bundle.user_message.text == QUESTION
    assert [item.order for item in bundle.results] == [0, 1]


def test_prompt_includes_current_user_message_via_spy_builder():
    spy = SpyPromptBuilder()
    bundle = run_labeled_api_calls(
        QUESTION,
        ["truncate", "identity"],
        prompt_builder=spy,
        generate_fn=fake_generate,
    )

    assert len(spy.calls) == 2
    assert {call["method_id"] for call in spy.calls} == {"truncate", "identity"}
    for call in spy.calls:
        assert call["query_text"] == QUESTION
        assert isinstance(call["query"], UserMessage)

    for result in bundle.results:
        user_turns = [m.content for m in result.prompt.messages if m.role == "user"]
        assert QUESTION in user_turns


def test_echo_llm_answer_contains_question_or_method_id():
    bundle = run_labeled_api_calls(
        QUESTION,
        ["truncate", "llmlingua"],
        llm=EchoLlmClient(),
        generate_fn=fake_generate,
    )

    for result in bundle.results:
        answer = result.llm.text
        assert QUESTION in answer or result.technique_id in answer
        assert result.prompt.method_id == result.technique_id


def test_inbound_frontend_dict_question_history_conversation_id():
    inbound = {
        "question": QUESTION,
        "history": [
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "¿En qué puedo ayudarte?"},
        ],
        "conversation_id": 42,
    }
    bundle = run_labeled_api_calls(
        inbound,
        ["truncate"],
        generate_fn=fake_generate,
    )

    assert bundle.user_message.text == QUESTION
    assert bundle.user_message.conversation_id == 42
    assert [t.content for t in bundle.user_message.history] == [
        "Hola",
        "¿En qué puedo ayudarte?",
    ]
    assert len(bundle.results) == 1
    assert bundle.results[0].user_message.text == QUESTION


def test_generate_fn_is_injectable():
    seen = {}

    def tracking_generate(user_message, techniques, candidates=None, **kwargs):
        seen["text"] = user_message.text
        seen["techniques"] = list(techniques)
        seen["candidates"] = candidates
        return fake_generate(user_message, techniques, candidates, **kwargs)

    chunks_in = CandidateSet()
    bundle = run_labeled_api_calls(
        QUESTION,
        ["identity"],
        candidates=chunks_in,
        generate_fn=tracking_generate,
    )

    assert seen["text"] == QUESTION
    assert seen["techniques"] == ["identity"]
    assert seen["candidates"] is chunks_in
    assert bundle.results[0].technique_id == "identity"
    assert bundle.results[0].compressed_context.text == "contexto-identity"


def test_four_techniques_raise_too_many():
    with pytest.raises(TooManyTechniquesError):
        run_labeled_api_calls(
            QUESTION,
            ["a", "b", "c", "d"],
            generate_fn=fake_generate,
        )


def test_three_techniques_run_llm_in_parallel():
    started: list[float] = []

    class SlowLlm:
        name = "slow"
        accepts_embeddings = False

        def complete(self, prompt):
            started.append(time.perf_counter())
            time.sleep(0.15)
            from prototipo.core.context import LlmResult

            return LlmResult(
                text=f"ok:{prompt.method_id}",
                tokens_in=1,
                tokens_out=1,
                latency_ms=150,
                model="slow",
                provider="test",
            )

    t0 = time.perf_counter()
    bundle = run_labeled_api_calls(
        QUESTION,
        ["identity", "truncate_chars", "pruning"],
        llm=SlowLlm(),
        generate_fn=fake_generate,
        started_at=t0,
    )
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.4
    assert len(started) == 3
    assert max(started) - min(started) < 0.1
    walls = [item.wall_ms for item in bundle.results]
    assert all(ms >= 150 for ms in walls)
    assert max(walls) - min(walls) < 120


def test_wall_ms_includes_time_before_technique_starts():
    class InstantLlm:
        name = "instant"
        accepts_embeddings = False

        def complete(self, prompt):
            from prototipo.core.context import LlmResult

            return LlmResult(text="ok", tokens_in=0, tokens_out=1, latency_ms=0)

    origin = time.perf_counter()
    time.sleep(0.05)
    bundle = run_labeled_api_calls(
        QUESTION,
        ["identity", "truncate_chars"],
        llm=InstantLlm(),
        generate_fn=fake_generate,
        started_at=origin,
    )
    assert all(item.wall_ms >= 50 for item in bundle.results)
    assert all(item.wall_ms >= item.llm_send_from_t0_ms for item in bundle.results)
    assert all(item.reduce_ms >= 0 for item in bundle.results)


def test_thread_error_is_reraised_without_partial_bundle():
    class BoomLlm:
        name = "boom"
        accepts_embeddings = False

        def complete(self, prompt):
            raise RuntimeError("fallo de API")

    with pytest.raises(RuntimeError, match="fallo de API"):
        run_labeled_api_calls(
            QUESTION,
            ["truncate", "llmlingua"],
            llm=BoomLlm(),
            generate_fn=fake_generate,
        )


def test_identity_is_control_and_presentation_order_stays():
    assert is_control_technique("identity")
    assert is_control_technique("Identity")
    assert not is_control_technique("truncate_chars")
    bundle = run_labeled_api_calls(
        QUESTION,
        ["pruning", "identity", "truncate_chars"],
        generate_fn=fake_generate,
    )
    assert [item.technique_id for item in bundle.results] == [
        "pruning",
        "identity",
        "truncate_chars",
    ]
    assert [item.order for item in bundle.results] == [0, 1, 2]


def test_identity_llm_starts_while_others_still_compress():
    """C0 sale primero al modelo; el resto comprime en paralelo. Métricas por brazo."""
    events: list[tuple[str, str, float]] = []

    def slow_generate(user_message, techniques, candidates=None, **kwargs):
        tid = str(techniques[0])
        if tid != "identity":
            time.sleep(0.12)
        events.append(("reduce_done", tid, time.perf_counter()))
        return fake_generate(user_message, techniques, candidates, **kwargs)

    class SpyLlm:
        name = "spy"
        accepts_embeddings = False

        def complete(self, prompt):
            events.append(("llm", prompt.method_id, time.perf_counter()))
            from prototipo.core.context import LlmResult

            return LlmResult(
                text=f"ok:{prompt.method_id}",
                tokens_in=10 if prompt.method_id == "identity" else 4,
                tokens_out=2,
                latency_ms=5,
                model="spy",
                provider="test",
            )

    bundle = run_labeled_api_calls(
        QUESTION,
        ["pruning", "identity", "truncate_chars"],
        llm=SpyLlm(),
        generate_fn=slow_generate,
    )
    llm_at = {tid: t for kind, tid, t in events if kind == "llm"}
    reduce_at = {tid: t for kind, tid, t in events if kind == "reduce_done"}
    assert llm_at["identity"] < reduce_at["pruning"]
    assert llm_at["identity"] < reduce_at["truncate_chars"]
    by_id = bundle.by_technique()
    assert by_id["identity"].llm.tokens_in == 10
    assert by_id["pruning"].llm.tokens_in == 4
    assert by_id["identity"].reduce_ms < by_id["pruning"].reduce_ms
    assert by_id["identity"].llm_ms >= 0
    assert by_id["pruning"].llm_ms >= 0


def test_identity_keeps_uncut_context_on_compare_template():
    dni = Chunk(id="dni", text="RENAPER Posadas atiende de 8 a 14 para el DNI.")
    noise = Chunk(id="imusa", text="IMUSA hace castraciones en Zaiman.")

    def gen(user_message, techniques, candidates=None, **kwargs):
        tid = str(techniques[0])
        reduced = ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=[dni, noise],
            text=f"{dni.text}\n\n{noise.text}",
            method_id=tid,
            tokens_in=40,
            tokens_out=40 if tid == "identity" else 12,
        )
        return LabeledContextBundle(
            user_message=user_message,
            candidates=candidates or CandidateSet(),
            contexts=[
                LabeledContext(
                    technique_id=tid,
                    order=0,
                    reduced=reduced,
                    user_message=user_message,
                )
            ],
        )

    bundle = run_labeled_api_calls(
        "¿Cómo tramito el DNI en RENAPER?",
        ["identity", "truncate_chars"],
        llm=EchoLlmClient(),
        generate_fn=gen,
        template=load_compare_template(),
    )
    ident = bundle.by_technique()["identity"]
    other = bundle.by_technique()["truncate_chars"]
    ident_text = ident.compressed_context.as_text("test")
    other_text = other.compressed_context.as_text("test")
    assert "IMUSA" in ident_text
    assert "RENAPER" in ident_text
    assert ident.compressed_context.tokens_in == ident.compressed_context.tokens_out == 40
    assert "IMUSA" not in other_text
    assert other.compressed_context.tokens_out == 12
