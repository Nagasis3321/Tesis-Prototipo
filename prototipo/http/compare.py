"""Comparación ciega: misma pregunta, hasta 3 técnicas en paralelo, un retrieve S4."""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from fastapi import HTTPException

from prototipo.core.context import IncomingUserPayload
from prototipo.core.chitchat import is_smalltalk, smalltalk_reply
from prototipo.core.exceptions import (
    EmptyTechniquesError,
    TooManyTechniquesError,
    UnknownMethodError,
    UnknownSequenceError,
)
from prototipo.core.registry import get_default_registry
from prototipo.data.agent import data_agent
from prototipo.http.catalog import ANSWER_LABELS, candidates_as_dicts
from prototipo.http.chat import _identity_config, _s4_config, alloc_conversation_id
from prototipo.http.contracts import (
    CompareAnswerOut,
    CompareChoiceResponse,
    CompareRequest,
    CompareResponse,
)
from prototipo.http.lexical import fill_empty_candidates
from prototipo.http.llm import COMPARE_TEMPLATE, resolve_runtime_llm
from prototipo.response import build_user_facing_response_from_orchestrator

_LOG = logging.getLogger(__name__)


def _run_s4(inbound: IncomingUserPayload):
    registry = get_default_registry()
    config = _s4_config()
    pipeline = registry.build_pipeline(config)
    try:
        result = pipeline.run_until_s4(inbound)
    except Exception:
        pipeline = registry.build_pipeline(_identity_config())
        result = pipeline.run_until_s4(inbound)
    return fill_empty_candidates(result)


def _record_compare_runs(
    participant_id: Optional[str],
    question: str,
    conversation_id: Optional[int],
    retrieved: int,
    runs: list[dict[str, Any]],
    *,
    kb_fingerprint: Optional[str] = None,
    s4_fallback: bool = False,
    labels: Optional[list[str]] = None,
    blind: Optional[dict[str, str]] = None,
) -> None:
    if not participant_id or not runs:
        return
    try:
        from prototipo.http.request_context import set_participant
        from prototipo.lab.service import lab_service

        set_participant(participant_id)
        lab_service().record_compare_runs(
            participant_id=participant_id,
            question=question,
            conversation_id=conversation_id,
            retrieved=retrieved,
            runs=runs,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
            labels=labels,
            blind=blind,
        )
    except Exception:
        _LOG.exception("lab: no se pudieron registrar las latencias compare")


def _publish_compare(
    cid: Optional[int],
    question: str,
    techniques: list[str],
    runs: list[dict[str, Any]],
    *,
    retrieved: int = 0,
    participant_id: Optional[str] = None,
    kb_fingerprint: Optional[str] = None,
    s4_fallback: bool = False,
    cache_answers: bool = False,
) -> CompareResponse:
    labels = ANSWER_LABELS[: len(techniques)]
    blind: dict[str, str] = {}
    answers: list[CompareAnswerOut] = []
    meta_answers: dict[str, Any] = {}
    agent = data_agent()
    for order, (label, technique_id, run) in enumerate(zip(labels, techniques, runs)):
        reply = str(run.get("answer") or "")
        tokens_in = int(run.get("tokens_in") or 0)
        tokens_out = int(run.get("tokens_out") or max(1, len(reply) // 4))
        latency_ms = int(run.get("latency_ms") or 0)
        blind[label] = technique_id
        answers.append(
            CompareAnswerOut(
                label=label,  # type: ignore[arg-type]
                order=order,
                answer=reply,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
            )
        )
        payload = dict(run)
        payload.update(
            {
                "answer": reply,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "latency_ms": latency_ms,
                "technique_id": technique_id,
            }
        )
        meta_answers[label] = payload
        if cache_answers:
            agent.remember_answer(question, technique_id, kb_fingerprint, payload)
    meta = {
        "question": question,
        "retrieved": retrieved,
        "answers": meta_answers,
        "participant_id": participant_id,
    }
    agent.put_blind(cid, blind, meta)
    _record_compare_runs(
        participant_id,
        question,
        cid,
        retrieved,
        list(meta_answers.values()),
        kb_fingerprint=kb_fingerprint,
        s4_fallback=s4_fallback,
        labels=list(labels),
        blind=blind,
    )
    return CompareResponse(
        conversation_id=cid,
        question=question,
        answers=answers,
        technique_count=len(answers),
    )


def _blind_payload(
    cid: Optional[int],
    question: str,
    techniques: list[str],
    replies: list[str],
    *,
    retrieved: int = 0,
    latency_ms: int = 0,
    participant_id: Optional[str] = None,
    kb_fingerprint: Optional[str] = None,
    s4_fallback: bool = False,
) -> CompareResponse:
    runs = [
        {
            "answer": reply,
            "tokens_in": 0,
            "tokens_out": max(1, len(reply) // 4),
            "latency_ms": latency_ms,
            "technique_id": technique_id,
        }
        for technique_id, reply in zip(techniques, replies)
    ]
    return _publish_compare(
        cid,
        question,
        techniques,
        runs,
        retrieved=retrieved,
        participant_id=participant_id,
        kb_fingerprint=kb_fingerprint,
        s4_fallback=s4_fallback,
    )


def _cached_compare_runs(
    question: str,
    techniques: list[str],
    kb_fingerprint: Optional[str],
) -> Optional[list[dict[str, Any]]]:
    agent = data_agent()
    runs: list[dict[str, Any]] = []
    for technique_id in techniques:
        hit = agent.recall_answer(question, technique_id, kb_fingerprint)
        if not hit:
            return None
        runs.append(dict(hit, technique_id=technique_id, latency_ms=0))
    return runs


def handle_compare(body: CompareRequest) -> CompareResponse:
    started_at = time.perf_counter()
    mapping = body.to_inbound_mapping()
    if mapping.get("conversation_id") is None:
        mapping["conversation_id"] = alloc_conversation_id()
    inbound = IncomingUserPayload.from_mapping(mapping)
    if is_smalltalk(body.text):
        reply = smalltalk_reply(body.text)
        latency_ms = max(0, int((time.perf_counter() - started_at) * 1000))
        return _blind_payload(
            inbound.conversation_id or mapping.get("conversation_id"),
            body.text,
            body.techniques,
            [reply] * len(body.techniques),
            retrieved=0,
            latency_ms=latency_ms,
            participant_id=body.participant_id,
        )
    s4 = _run_s4(inbound)
    retrieve_ms = max(0, int((time.perf_counter() - started_at) * 1000))
    kb_fingerprint = getattr(s4, "kb_fingerprint", None)
    retrieved = len(getattr(getattr(s4, "candidates", None), "chunks", []) or [])
    extras = getattr(s4, "extras", None) or {}
    s4_fallback = bool(extras.get("fallback"))
    cached = _cached_compare_runs(body.text, body.techniques, kb_fingerprint)
    if cached:
        cid = inbound.conversation_id or mapping.get("conversation_id")
        return _publish_compare(
            cid,
            body.text,
            body.techniques,
            cached,
            retrieved=retrieved,
            participant_id=body.participant_id,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
        )
    candidates = candidates_as_dicts(s4.candidates)
    try:
        facing = build_user_facing_response_from_orchestrator(
            inbound,
            body.techniques,
            candidates=candidates,
            llm=resolve_runtime_llm(),
            template=COMPARE_TEMPLATE,
            started_at=started_at,
            retrieve_ms=retrieve_ms,
        )
    except (
        EmptyTechniquesError,
        TooManyTechniquesError,
        UnknownMethodError,
        UnknownSequenceError,
    ) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="No se pudo generar la respuesta con el modelo.",
        ) from exc

    runs = [
        {
            "answer": trial.answer,
            "tokens_in": trial.tokens_in,
            "tokens_out": trial.tokens_out,
            "latency_ms": trial.latency_ms,
            "technique_id": trial.technique_id,
            "retrieve_ms": (trial.extras or {}).get("retrieve_ms"),
            "reduce_ms": (trial.extras or {}).get("reduce_ms"),
            "reduce_done_from_t0_ms": (trial.extras or {}).get("reduce_done_from_t0_ms"),
            "llm_send_from_t0_ms": (trial.extras or {}).get("llm_send_from_t0_ms"),
            "llm_ms": (trial.extras or {}).get("llm_ms"),
            "answer_from_t0_ms": (trial.extras or {}).get("answer_from_t0_ms")
            or trial.latency_ms,
            "tokens_received": (trial.extras or {}).get("tokens_received"),
            "tokens_reduced_to": (trial.extras or {}).get("tokens_reduced_to"),
            "tokens_cut": (trial.extras or {}).get("tokens_cut"),
            "processing_speed_tok_s": (trial.extras or {}).get("processing_speed_tok_s"),
            "cost_claude_usd": ((trial.extras or {}).get("cost_claude") or {}).get("usd_total"),
            "cost_groq_usd": ((trial.extras or {}).get("cost_groq") or {}).get("usd_total"),
        }
        for trial in facing.trials
    ]
    techniques = [trial.technique_id for trial in facing.trials]
    cid = facing.conversation_id or inbound.conversation_id
    return _publish_compare(
        cid,
        body.text,
        techniques,
        runs,
        retrieved=retrieved,
        participant_id=body.participant_id,
        kb_fingerprint=kb_fingerprint,
        s4_fallback=s4_fallback,
        cache_answers=True,
    )


def handle_compare_choice(
    conversation_id: Optional[int],
    choice: str,
    participant_id: Optional[str] = None,
) -> CompareChoiceResponse:
    key = str(conversation_id or "anon")
    state = None
    try:
        from prototipo.lab.store import get_store

        state = get_store().snapshot()
    except Exception:
        state = None
    blind = data_agent().get_blind(key, state)
    if choice not in blind:
        raise HTTPException(
            status_code=404,
            detail="No hay una comparación ciega para esa conversación o etiqueta.",
        )
    technique_id = blind[choice]
    if participant_id:
        try:
            from prototipo.lab.service import lab_service

            lab_service().save_compare(
                choice,
                technique_id,
                technique_id,
                participant_id,
                conversation_id=conversation_id,
            )
        except Exception:
            _LOG.exception("lab: no se pudo registrar la elección compare")
    return CompareChoiceResponse(
        ok=True,
        choice=choice,  # type: ignore[arg-type]
        technique_id=technique_id,
        reveal=dict(blind),
    )
