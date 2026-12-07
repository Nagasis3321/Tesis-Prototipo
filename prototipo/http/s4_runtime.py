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


def _s4_policy_tag() -> str:
    """Versiona la clave de cache cuando cambia la política de retrieve/filtro."""
    import os

    ver = (os.environ.get("TESIS_S4_POLICY_VER") or "pass-v3").strip() or "pass-v3"
    hard = (os.environ.get("TESIS_S4_HARD_SOFT_ROUTE") or "1").strip().lower()
    focused = (os.environ.get("TESIS_S4_FINAL_K_FOCUSED") or "4").strip() or "4"
    rival = (os.environ.get("TESIS_S4_RIVAL_FILTER") or "1").strip().lower()
    passage = (os.environ.get("TESIS_S4_PASSAGE_FOCUS") or "1").strip().lower()
    budget = (os.environ.get("TESIS_S4_MAX_CHARS_PRE_S5") or "2800").strip() or "2800"
    return f"{ver}|hard={hard}|k={focused}|rival={rival}|pass={passage}|b={budget}"


def _s4_cache_question(inbound: IncomingUserPayload) -> str:
    """Misma pregunta + misma KB + política S4. El follow-up distingue historial."""
    text = (inbound.text or "").strip()
    policy = _s4_policy_tag()
    if not should_search_history_questions(text):
        return f"{text}\n@@s4_policy:{policy}"
    prior = "\n".join(
        f"{turn.role}:{(turn.content or '').strip()}"
        for turn in (inbound.history or [])
        if (turn.content or "").strip()
    )
    base = f"{text}\n---\n{prior}" if prior else text
    return f"{base}\n@@s4_policy:{policy}"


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


def _s4_remote_enabled() -> bool:
    """Si TESIS_S4_REMOTE=1, exige el módulo workers (sin fallback silencioso a local)."""
    import os

    raw = (os.environ.get("TESIS_S4_REMOTE") or "").strip().lower()
    want = raw in {"1", "true", "yes", "si", "sí", "on"}
    try:
        from prototipo.workers.s4_queue import remote_s4_enabled

        return remote_s4_enabled()
    except Exception as exc:
        if want:
            raise RuntimeError(
                f"TESIS_S4_REMOTE=1 pero falta prototipo.workers.s4_queue: {exc}"
            ) from exc
        return False


def _run_s4_via_worker(inbound: IncomingUserPayload) -> TurnS4Result:
    from prototipo.workers.s4_queue import retrieve_via_queue

    payload = {
        "text": inbound.text,
        "history": [
            {"role": t.role, "content": t.content} for t in (inbound.history or [])
        ],
        "conversation_id": inbound.conversation_id,
        "user_id": inbound.user_id,
        "extras": dict(inbound.extras or {}),
    }
    out = retrieve_via_queue(payload)
    if not out.get("ok", True) and out.get("error"):
        raise RuntimeError(str(out.get("error") or "s4_worker_error"))
    cached_shape = {
        "candidates": list(out.get("candidates") or []),
        "kb_fingerprint": out.get("kb_fingerprint"),
        "extras": {
            **dict(out.get("extras") or {}),
            "s4_remote": True,
            "s4_worker_latency_ms": out.get("latency_ms"),
            "remote_wait_ms": out.get("remote_wait_ms"),
        },
    }
    return turn_from_s4_cache(cached_shape, inbound)


def run_s4_cached(
    inbound: IncomingUserPayload,
    *,
    build_pipeline: Callable[[], Any],
    build_fallback: Optional[Callable[[], Any]] = None,
) -> TurnS4Result:
    """Corre S1–S4; reutiliza candidatos cacheados si la pregunta + KB coinciden."""
    agent = data_agent()
    remote = _s4_remote_enabled()
    pipeline = None
    kb_fp = None
    if not remote:
        pipeline = build_pipeline()
        kb_fp = peek_kb_fingerprint(pipeline)
    else:
        try:
            from prototipo.adapters.elmisio.retrieval_stack import cached_kb_fingerprint

            kb_fp = cached_kb_fingerprint()
        except Exception:
            kb_fp = None
    cache_question = _s4_cache_question(inbound)
    cached = agent.recall_s4(cache_question, kb_fp)
    if isinstance(cached, dict) and cached.get("candidates") is not None:
        return turn_from_s4_cache(cached, inbound)

    if remote:
        result = _run_s4_via_worker(inbound)
    else:
        try:
            assert pipeline is not None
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
