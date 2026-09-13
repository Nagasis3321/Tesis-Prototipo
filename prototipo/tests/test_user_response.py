"""Módulo de respuesta al usuario: LabeledApiBundle → UI ciega."""

import json

import pytest

from prototipo.core.context import (
    ChatTurn,
    LlmResult,
    PackedPrompt,
    ReducedContext,
    RepresentationKind,
    UserMessage,
)
from prototipo.core.trials import LabeledApiBundle, LabeledApiResult
from prototipo.response import (
    apply_user_rating,
    attach_automated_scores,
    build_user_facing_response,
    to_display_dict,
)


def _make_user_message() -> UserMessage:
    return UserMessage(
        text="¿Cuál es el horario de inscripción?",
        history=[
            ChatTurn(role="user", content="Hola"),
            ChatTurn(role="assistant", content="¿En qué te ayudo?"),
        ],
        conversation_id=42,
        user_id=7,
    )


def _make_result(
    user: UserMessage,
    *,
    technique_id: str,
    order: int,
    context_text: str,
    answer: str,
    tokens_in: int | None,
    tokens_out: int,
    latency_ms: int,
    token_estimate: int = 100,
) -> LabeledApiResult:
    return LabeledApiResult(
        technique_id=technique_id,
        order=order,
        user_message=user,
        compressed_context=ReducedContext(
            kind=RepresentationKind.TEXT,
            text=context_text,
            method_id=technique_id,
            warnings=["demo"],
        ),
        prompt=PackedPrompt(
            messages=[],
            method_id=technique_id,
            token_estimate=token_estimate,
        ),
        llm=LlmResult(
            text=answer,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
        ),
    )


def _make_bundle() -> LabeledApiBundle:
    user = _make_user_message()
    return LabeledApiBundle(
        user_message=user,
        results=[
            _make_result(
                user,
                technique_id="truncate_chars",
                order=0,
                context_text="Inscripciones de 8 a 14.",
                answer="De 8 a 14.",
                tokens_in=50,
                tokens_out=12,
                latency_ms=120,
            ),
            _make_result(
                user,
                technique_id="identity",
                order=1,
                context_text="Texto largo de identidad sobre inscripciones.",
                answer="El horario completo es de 8 a 14.",
                tokens_in=80,
                tokens_out=20,
                latency_ms=200,
            ),
        ],
    )


def test_two_techniques_yield_two_trials_with_null_ratings():
    bundle = _make_bundle()
    response = build_user_facing_response(bundle)

    assert len(response.trials) == 2
    assert [trial.technique_id for trial in response.trials] == [
        "truncate_chars",
        "identity",
    ]
    assert all(trial.user_rating is None for trial in response.trials)

    user = bundle.user_message
    for trial in response.trials:
        assert trial.user_message == user.text
        assert trial.history == list(user.history)
        assert trial.automated_scores.ares["status"] == "pending"
        assert trial.automated_scores.ares["context_relevance"] is None
        assert trial.automated_scores.ares["answer_faithfulness"] is None
        assert trial.automated_scores.ares["answer_relevance"] is None
        assert trial.automated_scores.adaptive_retrieval["status"] == "pending"
        sources = " ".join(trial.automated_scores.adaptive_retrieval["source"])
        assert "asai" in sources
        assert "jeong" in sources


def test_apply_user_rating_updates_only_target_trial():
    response = build_user_facing_response(_make_bundle())
    updated = apply_user_rating(response, "truncate_chars", 4)

    by_id = updated.by_technique()
    assert by_id["truncate_chars"].user_rating == 4.0
    assert by_id["identity"].user_rating is None
    assert response.by_technique()["truncate_chars"].user_rating is None


@pytest.mark.parametrize("bad_rating", [0, 6])
def test_apply_user_rating_rejects_out_of_range(bad_rating):
    response = build_user_facing_response(_make_bundle())
    with pytest.raises(ValueError):
        apply_user_rating(response, "truncate_chars", bad_rating)


def test_to_display_dict_hides_technique_id_by_default():
    response = build_user_facing_response(_make_bundle())
    blind = to_display_dict(response, reveal_technique=False)
    revealed = to_display_dict(response, reveal_technique=True)

    json.dumps(blind)
    json.dumps(revealed)

    user = _make_user_message()
    for card in blind["trials"]:
        assert "technique_id" not in card
        assert card["user_message"] == user.text
        assert card["history"] == [
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "¿En qué te ayudo?"},
        ]
        assert "compressed_context" in card
        assert "answer" in card
        assert "user_rating" in card
        for hidden in ("tokens_in", "tokens_out", "latency_ms", "automated_scores", "technique_id"):
            assert hidden not in card

    assert "technique_id" not in json.dumps(blind)
    assert [card["technique_id"] for card in revealed["trials"]] == [
        "truncate_chars",
        "identity",
    ]
    for card in revealed["trials"]:
        assert "tokens_in" in card
        assert "tokens_out" in card
        assert "latency_ms" in card
        assert "automated_scores" in card


def test_automated_scores_pending_shape():
    response = build_user_facing_response(_make_bundle())
    scores = response.trials[0].automated_scores

    assert scores.ares["status"] == "pending"
    assert set(scores.ares) >= {
        "context_relevance",
        "answer_faithfulness",
        "answer_relevance",
    }
    sources = scores.adaptive_retrieval["source"]
    assert scores.adaptive_retrieval["status"] == "pending"
    assert any("asai" in str(item) for item in sources)
    assert any("jeong" in str(item) for item in sources)


def test_attach_automated_scores_overrides_only_provided_branch():
    response = build_user_facing_response(_make_bundle())
    ares = {
        "status": "ready",
        "source": "saadfalcon2024ares",
        "context_relevance": 0.8,
        "answer_faithfulness": 0.7,
        "answer_relevance": 0.9,
    }
    updated = attach_automated_scores(response, "identity", ares=ares)
    identity = updated.by_technique()["identity"].automated_scores
    truncate = updated.by_technique()["truncate_chars"].automated_scores

    assert identity.ares["status"] == "ready"
    assert identity.ares["context_relevance"] == 0.8
    assert identity.adaptive_retrieval["status"] == "pending"
    assert identity.ragas["status"] == "pending"
    assert truncate.ares["status"] == "pending"


def test_tokens_in_falls_back_to_prompt_estimate():
    user = _make_user_message()
    bundle = LabeledApiBundle(
        user_message=user,
        results=[
            _make_result(
                user,
                technique_id="truncate_chars",
                order=0,
                context_text="ctx",
                answer="ok",
                tokens_in=None,
                tokens_out=3,
                latency_ms=10,
                token_estimate=77,
            )
        ],
    )
    response = build_user_facing_response(bundle)
    assert response.trials[0].tokens_in == 77
    assert response.trials[0].compressed_context == "ctx"
