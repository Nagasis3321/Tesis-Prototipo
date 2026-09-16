"""Caso de uso público: mensaje del frontend → S1–S4 local, sin prompt.

S6 (PromptBuilder + LLM) solo si ChatRequest.generate es true, y siempre
después de haber corrido run_until_s4.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from prototipo.core.message_filter import MODE_CONTEXT, MODE_SIMPLE, FilterDecision, filter_message
from prototipo.core.context import IncomingUserPayload, ReducedContext, TurnS4Result
from prototipo.core.identity import ApproxTokenCounter
from prototipo.core.registry import get_default_registry
from prototipo.core.exceptions import UnknownMethodError, UnknownSequenceError
from prototipo.http.catalog import apply_method, method_kind
from prototipo.http.contracts import (
    ChatRequest,
    ChatResponse,
    PhaseS1Out,
    PhaseS2Out,
    PhaseS3Out,
    PhaseS4Out,
    PhaseTrace,
    SourceHit,
)

_LOG = logging.getLogger(__name__)
_EXCERPT = 280
_next_conversation_id = 1000
_ratings: dict[str, list[dict[str, Any]]] = {}


def alloc_conversation_id() -> int:
    try:
        from prototipo.data.agent import data_agent

        return data_agent().alloc_conversation_id()
    except Exception:
        global _next_conversation_id
        value = _next_conversation_id
        _next_conversation_id += 1
        return value


def _s4_config() -> dict[str, Any]:
    registry = get_default_registry()
    known_q = registry.known("query_source")
    known_r = registry.known("retriever")
    known_c = registry.known("conversation_source")
    return {
        "method_id": "s1_s4",
        "gate": "allow_all",
        "query_source": "elmisio" if "elmisio" in known_q else "identity",
        "conversation_source": "elmisio" if "elmisio" in known_c else "identity",
        "retriever": "elmisio_hybrid" if "elmisio_hybrid" in known_r else "identity",
        "reducer": "identity",
        "prompt_builder": "identity",
        "llm": "echo",
        "retrieve_k": 7,
        "observers": ["metrics", "data_manager"],
    }


def _identity_config() -> dict[str, Any]:
    cfg = _s4_config()
    cfg["query_source"] = "identity"
    cfg["conversation_source"] = "identity"
    cfg["retriever"] = "identity"
    return cfg


def _excerpt(text: str) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= _EXCERPT:
        return compact
    return compact[: _EXCERPT - 1] + "…"


def _sources(result: TurnS4Result) -> list[SourceHit]:
    hits: list[SourceHit] = []
    for chunk in result.candidates.chunks:
        meta = chunk.metadata or {}
        category = meta.get("category") or meta.get("category_norm")
        hits.append(
            SourceHit(
                id=str(chunk.id),
                score=float(chunk.score or 0.0),
                excerpt=_excerpt(chunk.text),
                category=str(category) if category else None,
            )
        )
    return hits


def _local_reply(result: TurnS4Result) -> str:
    hits = result.candidates.chunks
    if not hits:
        return (
            "Recibí tu consulta y corrí S1–S4 en local. "
            "No hay fragmentos recuperados en esta vuelta "
            "(índice identity o base no disponible). El prompt al modelo no se armó."
        )
    lines = [
        f"Recuperé {len(hits)} fragmento(s) de la base de trámites. "
        "El prompt al modelo no se armó (S1–S4 solamente).",
        "",
    ]
    for index, chunk in enumerate(hits[:5], start=1):
        meta = chunk.metadata or {}
        category = meta.get("category") or meta.get("category_norm") or ""
        prefix = f"{index}. [{category}] " if category else f"{index}. "
        lines.append(prefix + _excerpt(chunk.text))
    return "\n".join(lines)


def _phase_trace(
    inbound: IncomingUserPayload,
    result: TurnS4Result,
    *,
    retriever_name: str,
    fallback_reason: Optional[str],
) -> PhaseTrace:
    query = result.user_message
    tokens = query.token_estimate
    if tokens is None:
        tokens = ApproxTokenCounter().count(query.text)
    fingerprint = result.kb_fingerprint
    index_ok = retriever_name != "identity" and not fallback_reason
    return PhaseTrace(
        S1=PhaseS1Out(
            text=query.text,
            history_turns=len(result.conversation),
            conversation_id=query.conversation_id or inbound.conversation_id,
            user_id=query.user_id or inbound.user_id,
        ),
        S2=PhaseS2Out(query_tokens=int(tokens or 0)),
        S3=PhaseS3Out(
            status="ok" if index_ok or fingerprint else "unavailable",
            index=retriever_name,
            kb_fingerprint=fingerprint,
        ),
        S4=PhaseS4Out(
            status="fallback" if fallback_reason else "ok",
            retrieved=len(result.candidates.chunks),
            route=result.candidates.route.value,
            sources=_sources(result),
            fallback_reason=fallback_reason,
        ),
    )


def _simple_phases(
    inbound: IncomingUserPayload,
    text: str,
) -> PhaseTrace:
    tokens = ApproxTokenCounter().count(text)
    return PhaseTrace(
        S1=PhaseS1Out(
            text=text,
            history_turns=len(inbound.history),
            conversation_id=inbound.conversation_id,
            user_id=inbound.user_id,
        ),
        S2=PhaseS2Out(query_tokens=int(tokens or 0)),
        S3=PhaseS3Out(
            status="ok",
            index="skipped",
            note="Filtro local: respuesta simple, sin índice ni retrieve.",
        ),
        S4=PhaseS4Out(status="ok", retrieved=0, route="skipped"),
    )


def _simple_chat_response(
    body: ChatRequest,
    inbound: IncomingUserPayload,
    decision: FilterDecision,
    chosen: str,
    kind: str,
) -> ChatResponse:
    return ChatResponse(
        conversation_id=inbound.conversation_id,
        reply=decision.reply,
        prompt_built=False,
        generate=False,
        phases=_simple_phases(inbound, body.text),
        method_id=chosen,
        method_kind=kind,  # type: ignore[arg-type]
        mode=MODE_SIMPLE,
        intent=decision.intent,
        needs_rating=False,
    )


def handle_chat(body: ChatRequest) -> ChatResponse:
    started = time.perf_counter()
    mapping = body.to_inbound_mapping()
    if mapping.get("conversation_id") is None:
        mapping["conversation_id"] = alloc_conversation_id()
    inbound = IncomingUserPayload.from_mapping(mapping)
    chosen = (body.method_id or "identity").strip() or "identity"
    try:
        kind = method_kind(chosen)
    except UnknownMethodError as exc:
        from prototipo.core.api_errors import http_exception_from_api

        raise http_exception_from_api(exc, where="POST /v1/chat") from exc

    decision = filter_message(body.text, body.history)
    if decision.is_simple:
        # #region agent log
        try:
            from prototipo.lab.service import _agent_dbg

            _agent_dbg(
                "C",
                "http/chat.py:handle_chat",
                "chat_simple_no_trace",
                {
                    "intent": decision.intent,
                    "reason": decision.reason,
                    "has_participant": bool(body.participant_id),
                    "query": (body.text or "")[:80],
                },
            )
        except Exception:
            pass
        # #endregion
        return _simple_chat_response(body, inbound, decision, chosen, kind)

    from prototipo.http.s4_runtime import run_s4_cached

    registry = get_default_registry()
    config = _s4_config()
    fallback_reason: Optional[str] = None
    retrieve_ms = 0
    try:
        result = run_s4_cached(
            inbound,
            build_pipeline=lambda: registry.build_pipeline(_s4_config()),
            build_fallback=lambda: registry.build_pipeline(_identity_config()),
        )
        retrieve_ms = max(0, int((time.perf_counter() - started) * 1000))
        if result.extras.get("from_cache"):
            fallback_reason = None
        elif result.extras.get("retriever") == "lexical_pdf":
            fallback_reason = None
            config["retriever"] = "lexical_pdf"
    except Exception as exc:
        fallback_reason = str(exc)
        config = _identity_config()
        result = run_s4_cached(
            inbound,
            build_pipeline=lambda: registry.build_pipeline(config),
        )
        retrieve_ms = max(0, int((time.perf_counter() - started) * 1000))
    if result.extras.get("retriever") == "lexical_pdf":
        fallback_reason = None
        config["retriever"] = "lexical_pdf"

    try:
        reduced = apply_method(chosen, result.user_message, result.candidates)
    except (UnknownMethodError, UnknownSequenceError) as exc:
        from prototipo.core.api_errors import http_exception_from_api

        raise http_exception_from_api(exc, where="POST /v1/chat") from exc
    result.candidates.chunks = list(reduced.chunks or [])

    prompt_built = False
    llm_ms = 0
    reply = _local_reply(result)
    if body.generate:
        from prototipo.http.llm import COMPARE_TEMPLATE, build_prompt, resolve_runtime_llm
        from prototipo.core.api_errors import api_error

        packed = build_prompt(result.user_message, reduced, chosen, COMPARE_TEMPLATE)
        t_llm = time.perf_counter()
        try:
            llm_result = resolve_runtime_llm().complete(packed)
        except Exception as exc:
            raise api_error("CHAT_GENERATION_FAILED") from exc
        llm_ms = max(0, int((time.perf_counter() - t_llm) * 1000))
        reply = llm_result.text
        prompt_built = True

    wall_ms = int((time.perf_counter() - started) * 1000)
    response = ChatResponse(
        conversation_id=result.user_message.conversation_id or inbound.conversation_id,
        reply=reply,
        prompt_built=prompt_built,
        generate=body.generate,
        phases=_phase_trace(
            inbound,
            result,
            retriever_name=config["retriever"],
            fallback_reason=fallback_reason,
        ),
        method_id=chosen,
        method_kind=kind,
        mode=MODE_CONTEXT,
        intent=decision.intent,
        needs_rating=True,
    )
    _log_lab_chat(
        body,
        response,
        wall_ms,
        reduced,
        retrieve_ms=retrieve_ms,
        llm_ms=llm_ms,
    )
    return response


def _log_lab_chat(
    body: ChatRequest,
    response: ChatResponse,
    started_ms: int,
    reduced: Optional[ReducedContext] = None,
    *,
    retrieve_ms: int = 0,
    llm_ms: int = 0,
) -> None:
    if not body.participant_id:
        return
    try:
        from prototipo.http.request_context import set_participant
        from prototipo.data.s5_metrics import from_reduced
        from prototipo.lab.service import lab_service

        set_participant(body.participant_id)
        metrics = from_reduced(reduced, retrieve_ms=retrieve_ms, llm_ms=llm_ms, wall_ms=started_ms) if reduced else {}
        lab_service().record_from_chat(
            participant_id=body.participant_id,
            question=body.text,
            answer=response.reply,
            method_id=response.method_id,
            conversation_id=response.conversation_id,
            retrieved=response.phases.S4.retrieved,
            tokens_in=reduced.tokens_in if reduced is not None else response.phases.S2.query_tokens,
            tokens_out=reduced.tokens_out if reduced is not None else None,
            latency_ms=started_ms,
            kb_fingerprint=response.phases.S3.kb_fingerprint,
            s4_fallback=response.phases.S4.status == "fallback",
            metrics=metrics,
        )
        # #region agent log
        from prototipo.lab.service import _agent_dbg

        _agent_dbg(
            "C",
            "http/chat.py:_log_lab_chat",
            "chat_trace_saved",
            {
                "participant_id": body.participant_id,
                "method_id": response.method_id,
                "query": (body.text or "")[:80],
                "mode": response.mode,
            },
        )
        # #endregion
    except Exception:
        # #region agent log
        try:
            from prototipo.lab.service import _agent_dbg

            _agent_dbg(
                "C",
                "http/chat.py:_log_lab_chat",
                "chat_trace_failed",
                {"participant_id": body.participant_id, "query": (body.text or "")[:80]},
            )
        except Exception:
            pass
        # #endregion
        _LOG.exception("lab: no se pudo registrar el turno de chat")
        return


def store_rating(conversation_id: Optional[int], rating: float, comment: str = "") -> int:
    key = str(conversation_id or "anon")
    try:
        from prototipo.data.agent import data_agent

        count = data_agent().remember_rating(key, rating, comment)
        _ratings[key] = _ratings.get(key) or []
        return count
    except Exception:
        _ratings.setdefault(key, []).append({"rating": rating, "comment": comment})
        return len(_ratings[key])


def phase_catalog() -> dict[str, Any]:
    return {
        "S1": {
            "id": "S1",
            "name": "Mensaje del usuario",
            "in_container": True,
            "summary": "Normaliza el texto y el historial que manda el frontend.",
        },
        "S2": {
            "id": "S2",
            "name": "Tokens de la consulta",
            "in_container": True,
            "summary": "Estima tokens del turno (ApproxTokenCounter).",
        },
        "S3": {
            "id": "S3",
            "name": "Índice",
            "in_container": True,
            "summary": "Reutiliza FAISS/BM25 embebidos (PDFs de trámites dentro de la imagen).",
        },
        "S4": {
            "id": "S4",
            "name": "Recuperación",
            "in_container": True,
            "summary": "Devuelve fragments de trámites. No arma el prompt.",
        },
        "S5": {
            "id": "S5",
            "name": "Reducción de contexto",
            "in_container": True,
            "summary": "Aplica una técnica o secuencia del catálogo sobre los fragmentos de S4.",
        },
        "S6": {
            "id": "S6",
            "name": "Prompt + LLM",
            "in_container": False,
            "summary": "Opt-in con generate=true o POST /v1/compare: pregunta + historial + contexto S5 → Claude.",
        },
        "S7": {
            "id": "S7",
            "name": "Evaluación",
            "in_container": False,
            "summary": "Agente gestor de datos (Redis/memoria): stats, compare, cupos y consultas frecuentes.",
        },
    }
