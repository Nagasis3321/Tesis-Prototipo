"""Módulo de respuesta al usuario: LabeledApiBundle → UserFacingResponse.

Convierte las respuestas etiquetadas del orquestador en la estructura que
muestra la UI de evaluación comparativa (ciega). El DTO conserva
`technique_id` para el análisis; `to_display_dict` lo oculta por defecto.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from prototipo.core.context import ChatTurn, ReducedContext
from prototipo.core.exceptions import UnsupportedRepresentationError
from prototipo.core.trials import (
    AutomatedScores,
    LabeledApiBundle,
    LabeledApiResult,
    UserFacingResponse,
    UserFacingTrial,
)
from prototipo.evaluation.cost_model import cost_usd

LIKERT_MIN = 1.0
LIKERT_MAX = 5.0


def _compressed_context_text(reduced: ReducedContext) -> str:
    """Texto que se mandó al LLM, no el CandidateSet crudo."""
    try:
        return reduced.as_text("user_response")
    except UnsupportedRepresentationError:
        return reduced.text or ""


def _trial_from_result(result: LabeledApiResult) -> UserFacingTrial:
    tokens_in = result.llm.tokens_in
    if tokens_in is None:
        tokens_in = result.prompt.token_estimate

    extras: dict[str, Any] = {
        "method_id": result.compressed_context.method_id,
        "warnings": list(result.compressed_context.warnings),
        "conversation_id": result.user_message.conversation_id,
        "llm_latency_ms": result.llm.latency_ms,
        "compression_ms": result.compressed_context.latency_ms,
        "retrieve_ms": result.retrieve_ms,
        "reduce_ms": result.reduce_ms,
        "reduce_done_from_t0_ms": result.reduce_done_from_t0_ms,
        "llm_send_from_t0_ms": result.llm_send_from_t0_ms,
        "llm_ms": result.llm_ms,
        "answer_from_t0_ms": result.wall_ms,
        "tokens_received": result.compressed_context.tokens_in,
        "tokens_reduced_to": result.compressed_context.tokens_out,
        "tokens_cut": max(
            0,
            int(result.compressed_context.tokens_in or 0)
            - int(result.compressed_context.tokens_out or 0),
        ),
        "heavy_wait_ms": int(getattr(result, "heavy_wait_ms", 0) or 0),
        "s5_from_cache": bool(getattr(result, "s5_from_cache", False)),
        "reduce_ms_orig": int(
            getattr(result, "reduce_ms_orig", 0) or result.reduce_ms or 0
        ),
        "s5_family": str(getattr(result, "s5_family", "") or ""),
        "torch_threads_effective": int(
            getattr(result, "torch_threads_effective", 0) or 0
        ),
        "llm_fallback": str(getattr(result.llm, "provider", "") or "") == "extractive"
        or "fallback" in str(getattr(result.llm, "provider", "") or "").lower(),
    }
    received = int(result.compressed_context.tokens_in or 0)
    reduce_ms = int(result.reduce_ms or 0)
    extras["processing_speed_tok_s"] = (
        round(received / (reduce_ms / 1000.0), 2) if reduce_ms > 0 else None
    )
    prompt_tokens = int(tokens_in or 0)
    completion_tokens = int(result.llm.tokens_out or 0)
    extras["cost_claude"] = cost_usd(prompt_tokens, completion_tokens, provider="claude_sonnet")
    extras["cost_groq"] = cost_usd(prompt_tokens, completion_tokens, provider="groq_llama70")

    return UserFacingTrial(
        technique_id=result.technique_id,
        order=result.order,
        user_message=result.user_message.text,
        history=list(result.user_message.history),
        compressed_context=_compressed_context_text(result.compressed_context),
        answer=result.llm.text,
        user_rating=None,
        tokens_in=tokens_in,
        tokens_out=result.llm.tokens_out,
        latency_ms=result.wall_ms or result.llm.latency_ms,
        automated_scores=AutomatedScores.pending(),
        extras=extras,
    )


def build_user_facing_response(bundle: LabeledApiBundle) -> UserFacingResponse:
    """Una UserFacingTrial por LabeledApiResult, order preservado, rating=None."""
    trials = [_trial_from_result(result) for result in bundle.ordered()]
    return UserFacingResponse(
        conversation_id=bundle.user_message.conversation_id,
        user_id=bundle.user_message.user_id,
        trials=trials,
    )


def _validate_likert(rating: float) -> float:
    if isinstance(rating, bool) or not isinstance(rating, (int, float)):
        raise ValueError("user_rating debe ser un número Likert en [1, 5]")
    value = float(rating)
    if value < LIKERT_MIN or value > LIKERT_MAX:
        raise ValueError(
            f"user_rating Likert debe estar en [{LIKERT_MIN:g}, {LIKERT_MAX:g}]; "
            f"recibió {rating}"
        )
    return value


def apply_user_rating(
    response: UserFacingResponse, technique_id: str, rating: float
) -> UserFacingResponse:
    """Delegá en UserFacingResponse.apply_user_rating. Validá Likert 1..5."""
    validated = _validate_likert(rating)
    if technique_id not in response.by_technique():
        raise ValueError(f"technique_id desconocido: {technique_id}")
    return response.apply_user_rating(technique_id, validated)


def attach_automated_scores(
    response: UserFacingResponse,
    technique_id: str,
    *,
    ares: dict | None = None,
    adaptive_retrieval: dict | None = None,
    ragas: dict | None = None,
) -> UserFacingResponse:
    """Pisa solo las ramas provistas; el resto sigue pending."""
    trials: list[UserFacingTrial] = []
    found = False
    for trial in response.trials:
        if trial.technique_id != technique_id:
            trials.append(trial)
            continue
        found = True
        scores = trial.automated_scores
        trials.append(
            replace(
                trial,
                automated_scores=replace(
                    scores,
                    ares=ares if ares is not None else scores.ares,
                    adaptive_retrieval=(
                        adaptive_retrieval
                        if adaptive_retrieval is not None
                        else scores.adaptive_retrieval
                    ),
                    ragas=ragas if ragas is not None else scores.ragas,
                ),
            )
        )
    if not found:
        raise ValueError(f"technique_id desconocido: {technique_id}")
    return replace(response, trials=trials)


def _history_to_dicts(history: list[ChatTurn]) -> list[dict[str, str]]:
    return [{"role": turn.role, "content": turn.content} for turn in history]


def _scores_to_dict(scores: AutomatedScores) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ares": scores.ares,
        "adaptive_retrieval": scores.adaptive_retrieval,
        "ragas": scores.ragas,
    }
    if scores.extras:
        payload["extras"] = dict(scores.extras)
    return payload


def _trial_to_display_dict(
    trial: UserFacingTrial, *, reveal_technique: bool
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "order": trial.order,
        "user_message": trial.user_message,
        "history": _history_to_dicts(trial.history),
        "compressed_context": trial.compressed_context,
        "answer": trial.answer,
        "user_rating": trial.user_rating,
    }
    if reveal_technique:
        payload["technique_id"] = trial.technique_id
        payload["tokens_in"] = trial.tokens_in
        payload["tokens_out"] = trial.tokens_out
        payload["latency_ms"] = trial.latency_ms
        payload["automated_scores"] = _scores_to_dict(trial.automated_scores)
    return payload


def to_display_dict(
    response: UserFacingResponse, *, reveal_technique: bool = False
) -> dict:
    """JSON-serializable para UI. Por defecto oculta técnica y telemetría (ciego).

    El DTO interno `UserFacingTrial` conserva tokens, latencia y scores.
    Con `reveal_technique=True` el display incluye technique_id, tokens,
    latency_ms y automated_scores (uso admin / post-análisis).
    """
    return {
        "conversation_id": response.conversation_id,
        "user_id": response.user_id,
        "trials": [
            _trial_to_display_dict(trial, reveal_technique=reveal_technique)
            for trial in response.trials
        ],
    }


def build_user_facing_response_from_orchestrator(
    *args: Any, **kwargs: Any
) -> UserFacingResponse:
    """Helper opcional: encadena `run_labeled_api_calls` si el orquestador existe."""
    try:
        from prototipo.orchestration import run_labeled_api_calls
    except ImportError as exc:
        raise ImportError(
            "prototipo.orchestration.run_labeled_api_calls no está disponible"
        ) from exc
    bundle = run_labeled_api_calls(*args, **kwargs)
    return build_user_facing_response(bundle)
