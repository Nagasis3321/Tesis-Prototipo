"""Retrieve S4 con cache Redis/memoria (misma pregunta + misma KB)."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from prototipo.core.context import (
    CandidateSet,
    Chunk,
    IncomingUserPayload,
    RetrievalRoute,
    TurnS4Result,
    UserMessage,
)
from prototipo.core.message_filter import should_search_history_questions
from prototipo.data.agent import data_agent
from prototipo.http.catalog import candidates_as_dicts
from prototipo.http.lexical import fill_empty_candidates

_LOG = logging.getLogger(__name__)


def peek_kb_fingerprint(pipeline: Any) -> Optional[str]:
    try:
        from prototipo.adapters.elmisio.retrieval_stack import cached_kb_fingerprint

        cached = cached_kb_fingerprint()
        if cached:
            return str(cached)
    except Exception:
        pass
    fn = getattr(getattr(pipeline, "retriever", None), "kb_fingerprint", None)
    if not callable(fn):
        return None
    try:
        value = fn()
    except Exception:
        return None
    return str(value) if value is not None else None


def _s4_cache_question(inbound: IncomingUserPayload) -> str:
    """Misma pregunta + misma KB. El follow-up también distingue el historial."""
    text = (inbound.text or "").strip()
    if not should_search_history_questions(text):
        return text
    prior = "\n".join(
        f"{turn.role}:{(turn.content or '').strip()}"
        for turn in (inbound.history or [])
        if (turn.content or "").strip()
    )
    return f"{text}\n---\n{prior}" if prior else text


def turn_from_s4_cache(payload: dict[str, Any], inbound: IncomingUserPayload) -> TurnS4Result:
    chunks_raw = payload.get("candidates") or []
    chunks = [
        Chunk(
            id=str(row.get("id") or ""),
            text=str(row.get("text") or ""),
            score=float(row.get("score") or 0.0),
            metadata=dict(row.get("metadata") or {}),
        )
        for row in chunks_raw
        if isinstance(row, dict)
    ]
    history = list(inbound.history or [])
    return TurnS4Result(
        user_message=UserMessage(
            text=inbound.text,
            history=history,
            conversation_id=inbound.conversation_id,
            user_id=inbound.user_id,
            extras=dict(inbound.extras or {}),
        ),
        conversation=list(history),
        candidates=CandidateSet(chunks=chunks, route=RetrievalRoute.ONCE),
        kb_fingerprint=payload.get("kb_fingerprint"),
        extras={**(payload.get("extras") or {}), "from_cache": True},
    )


def run_s4_cached(
    inbound: IncomingUserPayload,
    *,
    build_pipeline: Callable[[], Any],
    build_fallback: Optional[Callable[[], Any]] = None,
) -> TurnS4Result:
    """Corre S1–S4; reutiliza candidatos cacheados si la pregunta + KB coinciden."""
    agent = data_agent()
    pipeline = build_pipeline()
    kb_fp = peek_kb_fingerprint(pipeline)
    cache_question = _s4_cache_question(inbound)
    cached = agent.recall_s4(cache_question, kb_fp)
    if isinstance(cached, dict) and cached.get("candidates") is not None:
        return turn_from_s4_cache(cached, inbound)

    try:
        result = pipeline.run_until_s4(inbound)
    except Exception:
        if build_fallback is None:
            raise
        _LOG.exception("s4: fallo retrieve primario; se usa fallback")
        result = build_fallback().run_until_s4(inbound)

    result = fill_empty_candidates(result)
    agent.remember_s4(
        cache_question,
        result.kb_fingerprint or kb_fp,
        {
            "candidates": candidates_as_dicts(result.candidates),
            "kb_fingerprint": result.kb_fingerprint,
            "extras": dict(result.extras or {}),
        },
    )
    return result
