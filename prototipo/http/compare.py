"""Comparación ciega: misma pregunta, hasta 3 técnicas en paralelo, un retrieve S4."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Optional

from fastapi import BackgroundTasks

from prototipo.core.api_errors import api_error, http_exception_from_api
from prototipo.core.context import IncomingUserPayload
from prototipo.core.message_filter import MODE_CONTEXT, MODE_SIMPLE, filter_message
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
from prototipo.data.s5_metrics import pick_metrics
from prototipo.http.contracts import (
    CompareAnswerOut,
    CompareArmStatsOut,
    CompareChoiceResponse,
    CompareRagasArmOut,
    CompareRagasResponse,
    CompareRequest,
    CompareResponse,
)
from prototipo.http.llm import COMPARE_TEMPLATE, resolve_runtime_llm
from prototipo.response import build_user_facing_response_from_orchestrator

_LOG = logging.getLogger(__name__)


def _s4_retrieved_texts(s4: Any) -> list[str]:
    """C_ret: textos de chunks S4. Lista, no JSON ciego."""
    from prototipo.evaluation.research.instance import retrieved_texts

    return retrieved_texts(getattr(s4, "candidates", None))


def _lookup_gold_answer(question: str) -> str:
    try:
        from prototipo.evaluation.research.instance import lookup_gold_answer

        found = lookup_gold_answer(question)
        return str(found or "")
    except Exception:
        return ""


def _persist_pending_ragas(
    runs: list[dict[str, Any]],
    *,
    question: str,
    kb_fingerprint: Optional[str] = None,
    participant_id: Optional[str] = None,
    conversation_id: Optional[int] = None,
    retrieved_context: Optional[list[str]] = None,
    gold_answer: str = "",
) -> Optional[str]:
    """Persiste filas RAGAS en pending. El score inmediato va en `_score_ragas_now`."""
    if not runs:
        return None
    try:
        from prototipo.evaluation.non_human.contract import pending_ragas
        from prototipo.evaluation.non_human.persist import build_record, new_run_id
        from prototipo.lab.service import lab_service

        run_id = new_run_id("CMP")
        records: list[dict[str, Any]] = []
        for index, run in enumerate(runs):
            cret = run.get("retrieved_context")
            if not isinstance(cret, list):
                cret = retrieved_context
            extras: dict[str, Any] = {}
            if cret:
                extras["retrieved_context"] = cret
            records.append(
                build_record(
                    run_id=run_id,
                    technique_id=str(run.get("technique_id") or run.get("method_id") or "identity"),
                    order=int(run.get("order") if run.get("order") is not None else index),
                    question=question,
                    answer=str(run.get("answer") or ""),
                    compressed_context=str(run.get("compressed_context") or ""),
                    ragas=pending_ragas(reason="queued_after_compare"),
                    tokens_in=run.get("tokens_in"),
                    tokens_out=run.get("tokens_out"),
                    t_comp_ms=run.get("reduce_ms") or run.get("t_comp_ms"),
                    t_inf_ms=run.get("llm_ms") or run.get("t_inf_ms") or run.get("latency_ms"),
                    tokens_pre=run.get("tokens_received") or run.get("tokens_pre"),
                    tokens_post=run.get("tokens_reduced_to") or run.get("tokens_post"),
                    kb_hash=kb_fingerprint,
                    gold_answer=gold_answer or None,
                    extras=extras or None,
                    retrieved_context=cret if isinstance(cret, list) else None,
                )
            )
            payload = dict(run)
            payload["ragas"] = pending_ragas(reason="queued_after_compare")
            if cret and not payload.get("retrieved_context"):
                payload["retrieved_context"] = cret
            if gold_answer and not payload.get("gold_answer"):
                payload["gold_answer"] = gold_answer
            runs[index] = payload
        lab_service().save_ragas_scores(
            records,
            participant_id=participant_id,
            conversation_id=conversation_id,
            kb_fingerprint=kb_fingerprint,
            question=question,
            compare_run_id=run_id,
        )
        return run_id
    except Exception:
        _LOG.exception("non_human: no se pudo persistir RAGAS pending")
        return None


def _ragas_wait_seconds() -> float:
    import os

    raw = (os.environ.get("PROTOTIPO_RAGAS_WAIT_S") or "45").strip()
    try:
        return max(5.0, min(120.0, float(raw)))
    except ValueError:
        return 45.0


def _score_ragas_now(run_id: Optional[str]) -> list[dict[str, Any]]:
    """Puntúa y persiste RAGAS antes de devolver el compare (con timeout + ContentJudge)."""
    if not run_id:
        return []
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout

    from prototipo.evaluation.non_human import NonHumanAnalysisService

    service = NonHumanAnalysisService(persist_jsonl=False)
    wait_s = _ragas_wait_seconds()

    def _job() -> list[dict[str, Any]]:
        return service.ensure_ready_scores(run_id=run_id)

    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="ragas-wait") as pool:
            future = pool.submit(_job)
            try:
                return future.result(timeout=wait_s)
            except FuturesTimeout:
                _LOG.warning(
                    "non_human: timeout %.0fs en score sync run_id=%s; forzando ContentJudge",
                    wait_s,
                    run_id,
                )
                from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

                return NonHumanAnalysisService(
                    persist_jsonl=False,
                    engine=ContentJudgeEngine(),
                ).ensure_ready_scores(run_id=run_id)
    except Exception:
        _LOG.exception("non_human: score sync falló run_id=%s", run_id)
        try:
            return NonHumanAnalysisService(persist_jsonl=False).ensure_ready_scores(
                run_id=run_id
            )
        except Exception:
            _LOG.exception("non_human: fallback ContentJudge también falló run_id=%s", run_id)
            return []


def _attach_ragas_to_runs(runs: list[dict[str, Any]], run_id: Optional[str]) -> None:
    """Copia scores ready de DB a cada brazo para que traces/meta no queden en pending."""
    if not run_id or not runs:
        return
    try:
        from prototipo.lab.store import get_store

        rows = get_store().list_ragas(run_id=run_id, limit=50)
    except Exception:
        _LOG.exception("non_human: no se pudieron leer scores para adjuntar a runs")
        return
    by_tech: dict[str, dict[str, Any]] = {}
    for row in rows:
        tech = str(row.get("technique_id") or "")
        if not tech:
            continue
        # Preferir ready; si hay varios, el más reciente ya viene ordenado por list.
        if tech not in by_tech or (row.get("status") == "ready"):
            by_tech[tech] = _ragas_payload(row)
    for index, run in enumerate(runs):
        tech = str(run.get("technique_id") or run.get("method_id") or "")
        ragas = by_tech.get(tech)
        if ragas:
            payload = dict(run)
            payload["ragas"] = ragas
            runs[index] = payload


def _enqueue_ragas_rescore(
    run_id: Optional[str],
    background: Optional[BackgroundTasks] = None,
) -> None:
    """Red de seguridad inmediata: solo si quedó pending tras el score sync.

    El barrido periódico (`evaluation.non_human.sweeper`) cubre huecos viejos
    y runs cuyo hilo de fondo murió; este enqueue no los mira.
    """
    if not run_id:
        return
    try:
        from prototipo.lab.store import get_store

        leftover = get_store().ragas_rescore_candidates(run_id=run_id, limit=10)
        if not leftover:
            return
    except Exception:
        leftover = [{"score_id": "unknown"}]

    def _job() -> None:
        try:
            from prototipo.evaluation.non_human import NonHumanAnalysisService

            NonHumanAnalysisService(persist_jsonl=False).ensure_ready_scores(run_id=run_id)
        except Exception:
            _LOG.exception(
                "non_human: rescore en segundo plano falló; queda pending para "
                "POST /v1/lab/metrics/non-human/rescore"
            )

    try:
        if background is not None:
            background.add_task(_job)
            return
        threading.Thread(target=_job, daemon=True, name=f"ragas-{run_id}").start()
    except Exception:
        _LOG.exception(
            "non_human: no se pudo encolar rescore; queda pending para "
            "POST /v1/lab/metrics/non-human/rescore"
        )


def _fill_conversation_ragas(conversation_id: Optional[int]) -> None:
    """Al leer métricas, completa huecos pending/skipped/error de esa conversación."""
    if conversation_id is None:
        return
    try:
        from prototipo.evaluation.non_human import NonHumanAnalysisService
        from prototipo.lab.store import get_store

        rows = get_store().list_ragas(conversation_id=conversation_id, limit=200)
        if any((row.get("status") or "") != "ready" for row in rows):
            NonHumanAnalysisService(persist_jsonl=False).ensure_ready_scores(
                conversation_id=conversation_id
            )
    except Exception:
        _LOG.exception(
            "non_human: no se pudieron completar RAGAS de conversation_id=%s",
            conversation_id,
        )


def _force_conversation_ragas(conversation_id: Optional[int]) -> None:
    """Cálculo síncrono pedido por el usuario (botón Calcular ragas)."""
    if conversation_id is None:
        return
    try:
        from prototipo.evaluation.non_human import NonHumanAnalysisService
        from prototipo.lab.store import get_store

        store = get_store()
        svc = NonHumanAnalysisService(persist_jsonl=False)
        rows = store.list_ragas(conversation_id=conversation_id, limit=200)
        run_ids = {
            str(row.get("run_id") or "").strip()
            for row in rows
            if str(row.get("run_id") or "").strip()
        }
        if not run_ids:
            try:
                state = store.snapshot()
            except Exception:
                state = None
            meta = data_agent().get_compare_meta(str(conversation_id), state) or {}
            rid = str(meta.get("run_id") or "").strip()
            if rid:
                run_ids.add(rid)
        if run_ids:
            for rid in sorted(run_ids):
                svc.ensure_ready_scores(run_id=rid)
        else:
            svc.ensure_ready_scores(conversation_id=conversation_id)
        try:
            from prototipo.lab.service import lab_service

            # Propaga scores ready a lab_traces para que el resumen/tabla los vea ya.
            lab_service().backfill_ragas_onto_traces()
        except Exception:
            _LOG.exception(
                "non_human: backfill traces tras force falló conversation_id=%s",
                conversation_id,
            )
    except Exception:
        _LOG.exception(
            "non_human: force RAGAS falló conversation_id=%s",
            conversation_id,
        )


def _run_s4(inbound: IncomingUserPayload):
    from prototipo.http.s4_runtime import run_s4_cached

    registry = get_default_registry()
    return run_s4_cached(
        inbound,
        build_pipeline=lambda: registry.build_pipeline(_s4_config()),
        build_fallback=lambda: registry.build_pipeline(_identity_config()),
    )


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
    labels = ANSWER_LABELS[: len(runs)]
    blind: dict[str, str] = {}
    answers: list[CompareAnswerOut] = []
    meta_answers: dict[str, Any] = {}
    agent = data_agent()
    for order, (label, run) in enumerate(zip(labels, runs)):
        technique_id = str(
            run.get("technique_id")
            or (techniques[order] if order < len(techniques) else "")
            or "identity"
        )
        reply = str(run.get("answer") or "")
        tokens_in = int(run.get("tokens_in") or 0)
        tokens_out = int(run.get("tokens_out") or max(1, len(reply) // 4))
        latency_ms = int(run.get("latency_ms") or 0)
        s5 = pick_metrics(run)
        if s5.get("compression_ratio") is None:
            received = s5.get("tokens_received")
            reduced = s5.get("tokens_reduced_to")
            if received and int(received) > 0 and reduced is not None:
                s5["compression_ratio"] = float(reduced) / float(received)
        blind[label] = technique_id
        answers.append(
            CompareAnswerOut(
                label=label,  # type: ignore[arg-type]
                order=order,
                answer=reply,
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
                **s5,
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
        mode=MODE_CONTEXT,
        intent="tramite",
        reply="",
        answers=answers,
        technique_count=len(answers),
        needs_rating=True,
    )


def _cached_compare_runs(
    question: str,
    techniques: list[str],
    kb_fingerprint: Optional[str],
) -> Optional[list[dict[str, Any]]]:
    """Reusa respuestas cacheadas sin falsear latency_ms (conserva la medición original)."""
    agent = data_agent()
    runs: list[dict[str, Any]] = []
    for technique_id in techniques:
        hit = agent.recall_answer(question, technique_id, kb_fingerprint)
        if not hit:
            return None
        runs.append(dict(hit, technique_id=technique_id, from_cache=True))
    return runs


def _resolve_compare_techniques(body: CompareRequest) -> list[str]:
    """En campaña compare, la API elige la terna rotativa (no confía en el cliente).

    Sin participante o sin bloque assign, respeta `body.techniques` (lab manual).
    """
    try:
        from prototipo.lab.service import lab_service

        forced = lab_service().campaign_techniques_for_compare(body.participant_id)
    except Exception:
        forced = None
    if forced:
        if forced != list(body.techniques):
            _LOG.info(
                "compare campaign rotate participant=%s client=%s server=%s",
                body.participant_id,
                body.techniques,
                forced,
            )
        return list(forced)
    return list(body.techniques)


def handle_compare(
    body: CompareRequest,
    background: Optional[BackgroundTasks] = None,
) -> CompareResponse:
    if not (body.text or "").strip():
        raise api_error("COMPARE_EMPTY_QUERY")
    if not body.techniques:
        raise api_error("COMPARE_TECHNIQUES_MISSING")
    try:
        from prototipo.http.warmup import wait_models_ready

        # Paquete B: no empezar S5 hasta que PromptCompressor/MiniLM estén listos.
        wait_models_ready(timeout_s=180.0)
    except Exception:
        pass
    started_at = time.perf_counter()
    techniques = _resolve_compare_techniques(body)
    mapping = body.to_inbound_mapping()
    if mapping.get("conversation_id") is None:
        mapping["conversation_id"] = alloc_conversation_id()
    inbound = IncomingUserPayload.from_mapping(mapping)
    decision = filter_message(body.text, body.history)
    if decision.is_simple:
        cid = inbound.conversation_id or mapping.get("conversation_id")
        return CompareResponse(
            conversation_id=cid,
            question=body.text,
            mode=MODE_SIMPLE,
            intent=decision.intent,
            reply=decision.reply,
            answers=[],
            technique_count=0,
            needs_rating=False,
        )
    s4 = _run_s4(inbound)
    retrieve_ms = max(0, int((time.perf_counter() - started_at) * 1000))
    kb_fingerprint = getattr(s4, "kb_fingerprint", None)
    retrieved = len(getattr(getattr(s4, "candidates", None), "chunks", []) or [])
    extras = getattr(s4, "extras", None) or {}
    s4_fallback = bool(extras.get("fallback"))
    retrieved_context = _s4_retrieved_texts(s4)
    gold_answer = _lookup_gold_answer(body.text)
    cached = _cached_compare_runs(body.text, techniques, kb_fingerprint)
    if cached:
        cid = inbound.conversation_id or mapping.get("conversation_id")
        for run in cached:
            run.setdefault("retrieved_context", retrieved_context)
        run_id = _persist_pending_ragas(
            cached,
            question=body.text,
            kb_fingerprint=kb_fingerprint,
            participant_id=body.participant_id,
            conversation_id=cid,
            retrieved_context=retrieved_context,
            gold_answer=gold_answer,
        )
        _score_ragas_now(run_id)
        _attach_ragas_to_runs(cached, run_id)
        response = _publish_compare(
            cid,
            body.text,
            techniques,
            cached,
            retrieved=retrieved,
            participant_id=body.participant_id,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
        )
        _enqueue_ragas_rescore(run_id, background)
        return response
    candidates = candidates_as_dicts(s4.candidates)
    try:
        facing = build_user_facing_response_from_orchestrator(
            inbound,
            techniques,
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
        raise http_exception_from_api(exc, where="POST /v1/compare") from exc
    except Exception as exc:
        raise api_error("COMPARE_MODEL_FAILED") from exc

    runs = [
        {
            "answer": trial.answer,
            "tokens_in": trial.tokens_in,
            "tokens_out": trial.tokens_out,
            "latency_ms": trial.latency_ms,
            "technique_id": trial.technique_id,
            "compressed_context": trial.compressed_context,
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
            "compression_ratio": (
                (
                    float((trial.extras or {}).get("tokens_reduced_to") or 0)
                    / float((trial.extras or {}).get("tokens_received"))
                )
                if (trial.extras or {}).get("tokens_received")
                else None
            ),
            "cost_claude_usd": ((trial.extras or {}).get("cost_claude") or {}).get("usd_total"),
            "cost_groq_usd": ((trial.extras or {}).get("cost_groq") or {}).get("usd_total"),
            "retrieved_context": retrieved_context,
        }
        for trial in facing.trials
    ]
    techniques = [trial.technique_id for trial in facing.trials]
    cid = facing.conversation_id or inbound.conversation_id
    run_id = _persist_pending_ragas(
        runs,
        question=body.text,
        kb_fingerprint=kb_fingerprint,
        participant_id=body.participant_id,
        conversation_id=cid,
        retrieved_context=retrieved_context,
        gold_answer=gold_answer,
    )
    _score_ragas_now(run_id)
    _attach_ragas_to_runs(runs, run_id)
    response = _publish_compare(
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
    _enqueue_ragas_rescore(run_id, background)
    return response


def _ragas_rows_for_conversation(conversation_id: Optional[int]) -> list[dict[str, Any]]:
    if conversation_id is None:
        return []
    try:
        from prototipo.lab.store import get_store

        return get_store().list_ragas(conversation_id=conversation_id, limit=200)
    except Exception:
        _LOG.exception("non_human: no se pudieron leer scores RAGAS de la conversación")
        return []


def _ragas_payload(row: dict[str, Any]) -> dict[str, Any]:
    nested = row.get("ragas") if isinstance(row.get("ragas"), dict) else {}
    return {
        "status": row.get("status") or nested.get("status") or "pending",
        "source": nested.get("source") or row.get("source"),
        "faithfulness": nested.get("faithfulness", row.get("faithfulness")),
        "answer_relevancy": nested.get("answer_relevancy", row.get("answer_relevancy")),
        "context_precision": nested.get("context_precision", row.get("context_precision")),
        "judge_model": nested.get("judge_model", row.get("judge_model")),
        "reason": nested.get("reason", row.get("reason")),
    }


def _latest_ragas_for_technique(
    rows: list[dict[str, Any]],
    technique_id: Optional[str],
    *,
    question: str = "",
) -> Optional[dict[str, Any]]:
    tid = (technique_id or "").strip()
    if not tid:
        return None
    wanted_q = (question or "").strip()
    matches = [row for row in rows if str(row.get("technique_id") or "") == tid]
    if wanted_q:
        same_q = [row for row in matches if str(row.get("question") or "").strip() == wanted_q]
        if same_q:
            matches = same_q
    if not matches:
        return None
    return _ragas_payload(matches[0])


def _arm_stats_from_meta(
    blind: dict[str, str],
    meta: dict[str, Any],
    *,
    conversation_id: Optional[int] = None,
    include_db_ragas: bool = True,
) -> list[CompareArmStatsOut]:
    answers = meta.get("answers") if isinstance(meta.get("answers"), dict) else {}
    db_rows = _ragas_rows_for_conversation(conversation_id) if include_db_ragas else []
    question = str(meta.get("question") or "")
    arms: list[CompareArmStatsOut] = []
    for label in sorted(blind.keys()):
        run = answers.get(label) if isinstance(answers.get(label), dict) else {}
        s5 = pick_metrics(run)
        if s5.get("compression_ratio") is None:
            received = s5.get("tokens_received")
            reduced = s5.get("tokens_reduced_to")
            if received and int(received) > 0 and reduced is not None:
                s5["compression_ratio"] = float(reduced) / float(received)
        latency_ms = run.get("latency_ms")
        technique_id = blind.get(label)
        ragas = _latest_ragas_for_technique(db_rows, technique_id, question=question)
        if ragas is None:
            ragas = run.get("ragas") if isinstance(run.get("ragas"), dict) else None
        arms.append(
            CompareArmStatsOut(
                label=label,  # type: ignore[arg-type]
                technique_id=technique_id,
                tokens_in=run.get("tokens_in"),
                tokens_out=run.get("tokens_out"),
                latency_ms=int(latency_ms) if latency_ms is not None else None,
                retrieve_ms=s5.get("retrieve_ms"),
                reduce_ms=s5.get("reduce_ms"),
                reduce_done_from_t0_ms=s5.get("reduce_done_from_t0_ms"),
                llm_send_from_t0_ms=s5.get("llm_send_from_t0_ms"),
                llm_ms=s5.get("llm_ms"),
                answer_from_t0_ms=s5.get("answer_from_t0_ms")
                or (int(latency_ms) if latency_ms is not None else None),
                tokens_received=s5.get("tokens_received"),
                tokens_reduced_to=s5.get("tokens_reduced_to"),
                tokens_cut=s5.get("tokens_cut"),
                processing_speed_tok_s=s5.get("processing_speed_tok_s"),
                compression_ratio=s5.get("compression_ratio"),
                cost_claude_usd=s5.get("cost_claude_usd"),
                cost_groq_usd=s5.get("cost_groq_usd"),
                ragas=ragas,
            )
        )
    return arms


def handle_compare_ragas(
    conversation_id: Optional[int],
    *,
    force: bool = False,
) -> CompareRagasResponse:
    cid = conversation_id
    if force:
        _force_conversation_ragas(cid)
    else:
        _fill_conversation_ragas(cid)
    rows = _ragas_rows_for_conversation(cid)
    blind: dict[str, str] = {}
    meta: dict[str, Any] = {}
    if cid is not None:
        try:
            from prototipo.lab.store import get_store

            state = get_store().snapshot()
        except Exception:
            state = None
        agent = data_agent()
        key = str(cid)
        blind = agent.get_blind(key, state) or {}
        meta = agent.get_compare_meta(key, state) or {}
    label_of = {technique_id: label for label, technique_id in blind.items()}
    current_q = str(meta.get("question") or "")
    arms: list[CompareRagasArmOut] = []
    for row in rows:
        technique_id = str(row.get("technique_id") or "")
        question = str(row.get("question") or "")
        label = label_of.get(technique_id) if (not current_q or question == current_q) else None
        arms.append(
            CompareRagasArmOut(
                label=label,  # type: ignore[arg-type]
                technique_id=technique_id or None,
                question=question,
                ragas=_ragas_payload(row),
            )
        )
    return CompareRagasResponse(conversation_id=cid, arms=arms, forced=force)


def handle_compare_choice(
    conversation_id: Optional[int],
    choice: str,
    participant_id: Optional[str] = None,
    background_tasks: Optional[BackgroundTasks] = None,
) -> CompareChoiceResponse:
    key = str(conversation_id or "anon")
    agent = data_agent()
    state = None
    blind = agent.get_blind(key)
    if not blind:
        try:
            from prototipo.lab.store import get_store

            state = get_store().snapshot()
        except Exception:
            state = None
        blind = agent.get_blind(key, state)
    if choice not in blind:
        raise api_error("COMPARE_BLIND_NOT_FOUND")
    technique_id = blind[choice]
    meta = agent.get_compare_meta(key, state)
    _fill_conversation_ragas(conversation_id)
    arms = _arm_stats_from_meta(
        blind, meta, conversation_id=conversation_id, include_db_ragas=True
    )

    def persist_choice() -> None:
        if not participant_id:
            return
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

    if participant_id:
        if background_tasks is not None:
            background_tasks.add_task(persist_choice)
        else:
            persist_choice()
    return CompareChoiceResponse(
        ok=True,
        choice=choice,  # type: ignore[arg-type]
        technique_id=technique_id,
        reveal=dict(blind),
        arms=arms,
    )
