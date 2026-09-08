"""Orquestador: S1 → una tubería por técnica (comprimir + API) en paralelo."""

import time

import pytest

from prototipo.core.context import (
    CandidateSet,
    ReducedContext,
    RepresentationKind,
    UserMessage,
)
from prototipo.core.exceptions import TooManyTechniquesError
from prototipo.core.identity import EchoLlmClient, IdentityPromptBuilder
from prototipo.core.trials import LabeledApiBundle, LabeledContext, LabeledContextBundle
from prototipo.orchestration import run_labeled_api_calls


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
