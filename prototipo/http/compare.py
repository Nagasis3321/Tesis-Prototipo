"""Comparación ciega: misma pregunta, hasta 3 técnicas en paralelo, un retrieve S4."""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Iterator, Optional

from fastapi import BackgroundTasks

from prototipo.core.api_errors import api_error, http_exception_from_api
from prototipo.core.context import IncomingUserPayload, LlmResult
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
    ComparePendingResponse,
    CompareRagasArmOut,
    CompareRagasResponse,
    CompareRequest,
    CompareResponse,
)
from prototipo.http.llm import (
    COMPARE_TEMPLATE,
    resolve_runtime_llm,
)
from prototipo.response import build_user_facing_response_from_orchestrator

_LOG = logging.getLogger(__name__)


def _s4_retrieved_texts(s4: Any) -> list[str]:
    """C_ret: textos de chunks S4. Lista, no JSON ciego."""
    from prototipo.evaluation.research.instance import retrieved_texts

    return retrieved_texts(getattr(s4, "candidates", None))


def _prepare_s4_shared_context(s4: Any, inbound: IncomingUserPayload) -> tuple[Any, list[str], dict[str, Any]]:
    """Filtro rivales + intent sobre el C_ret compartido (antes de las 3 S5)."""
    from prototipo.generation.s4_context_filter import filter_candidates_for_query

    cands = getattr(s4, "candidates", None)
    mode = ""
    chunks = list(getattr(cands, "chunks", None) or [])
    if chunks:
        mode = str((chunks[0].metadata or {}).get("soft_route_mode") or "")
    filtered = filter_candidates_for_query(
        cands,
        getattr(inbound, "text", "") or "",
        getattr(inbound, "history", None),
        soft_route_mode=mode,
    )
    try:
        s4.candidates = filtered.candidates
    except Exception:
        pass
    extras = dict(getattr(s4, "extras", None) or {})
    extras.update(filtered.extras)
    if filtered.warnings:
        extras["s4_filter_warnings"] = list(filtered.warnings)
    try:
        s4.extras = extras
    except Exception:
        pass
    return s4, list(filtered.retrieved_texts), extras


def _s4_quality_payload(s4: Any) -> dict[str, Any]:
    from prototipo.data.s4_quality import summarize_s4_quality

    extras = getattr(s4, "extras", None) or {}
    return summarize_s4_quality(
        getattr(s4, "candidates", None),
        from_cache=bool(extras.get("from_cache")),
        fallback=bool(extras.get("fallback")),
        soft_route_mode=str(extras.get("soft_route_mode") or "") or None,
        s4_intent=str(extras.get("s4_intent") or "") or None,
        s4_domain=str(extras.get("s4_domain") or "") or None,
        extra={
            k: extras[k]
            for k in (
                "n_pre_filter",
                "n_post_filter",
                "rival_filter",
                "s4_filter_warnings",
                "chars_pre_filter",
                "chars_post_filter",
                "passage_focus",
                "section_focus",
                "max_chars_pre_s5",
                "s4_topic_terms",
                "s4_sections_considered",
                "s4_top_section_score",
                "s4_topic_miss",
                "s4_docs",
            )
            if k in extras
        },
    )


def _llm_ops_from_result(llm: Any) -> dict[str, Any]:
    extras = getattr(llm, "extras", None) or {}
    if not isinstance(extras, dict):
        return {}
    out: dict[str, Any] = {}
    for key in (
        "ttft_ms",
        "llm_tok_s",
        "llm_retry_count",
        "llm_retry_backoff_ms",
        "cache_creation_input_tokens",
        "cache_read_input_tokens",
        "cost_claude_cache_usd",
        "llm_http_errors",
        "llm_fallback",
        "answer_guard",
        "answer_guard_reason",
        "answer_guard_warning",
        "ungrounded_facts",
    ):
        if extras.get(key) is not None:
            out[key] = extras[key]
    return out


def _enrich_runs_with_ops(
    runs: list[dict[str, Any]],
    *,
    s4: Any = None,
    s4_quality: Optional[dict[str, Any]] = None,
    queue_meta: Optional[dict[str, Any]] = None,
    client_rtt_ms: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Adjunta ops de host/Redis/cupo + calidad S4 a cada brazo."""
    from prototipo.data.ops_metrics import capture_ops_bundle, merge_ops_into_run

    quality = s4_quality
    if quality is None and s4 is not None:
        try:
            quality = _s4_quality_payload(s4)
        except Exception:
            quality = None
    base_ops = capture_ops_bundle(client_rtt_ms=client_rtt_ms)
    if queue_meta:
        for key in (
            "compare_inflight",
            "compare_inflight_max",
            "compare_cpu_inflight",
            "compare_cpu_inflight_max",
            "compare_llm_inflight",
            "compare_llm_inflight_max",
            "cpu_slot_released_before_llm",
            "llm_queue_wait_ms",
        ):
            if queue_meta.get(key) is not None:
                try:
                    base_ops[key] = int(queue_meta[key])
                except (TypeError, ValueError):
                    base_ops[key] = queue_meta[key]
    for run in runs:
        llm_ops = {}
        if isinstance(run.get("ops"), dict):
            llm_ops = {
                k: v
                for k, v in run["ops"].items()
                if k
                in {
                    "ttft_ms",
                    "llm_tok_s",
                    "llm_retry_count",
                    "llm_retry_backoff_ms",
                    "cache_creation_input_tokens",
                    "cache_read_input_tokens",
                    "cost_claude_cache_usd",
                    "llm_http_errors",
                }
            }
        for key in (
            "ttft_ms",
            "llm_tok_s",
            "llm_retry_count",
            "llm_retry_backoff_ms",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
            "cost_claude_cache_usd",
        ):
            if run.get(key) is not None:
                llm_ops[key] = run[key]
        if run.get("llm_http_errors"):
            llm_ops["llm_http_errors"] = run["llm_http_errors"]
        merge_ops_into_run(run, {**base_ops, **llm_ops})
        if quality:
            run["s4_quality"] = quality
    return runs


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
            raw_ctx = str(run.get("compressed_context_raw") or "")
            if raw_ctx:
                extras["context_raw"] = raw_ctx
            focus_warnings = list(run.get("focus_warnings") or [])
            if focus_warnings:
                extras["focus_warnings"] = focus_warnings
            quality = run.get("s4_quality")
            if isinstance(quality, dict):
                extras["s4_passages"] = list(quality.get("chunks") or [])
                extras["s4_meta"] = {
                    k: quality.get(k)
                    for k in (
                        "s4_intent",
                        "s4_domain",
                        "soft_route_mode",
                        "s4_topic_terms",
                        "s4_topic_miss",
                        "s4_sections_considered",
                        "s4_docs",
                        "s4_filter_warnings",
                        "chars_pre_filter",
                        "chars_post_filter",
                        "n_pre_filter",
                    )
                    if quality.get(k) is not None
                }
            timings = {
                k: run.get(k)
                for k in (
                    "retrieve_ms",
                    "reduce_ms",
                    "reduce_done_from_t0_ms",
                    "llm_send_from_t0_ms",
                    "llm_ms",
                    "answer_from_t0_ms",
                    "queue_wait_ms",
                    "heavy_wait_ms",
                )
                if run.get(k) is not None
            }
            if timings:
                extras["timings"] = timings
            for key in ("llm_provider", "llm_model", "llm_fallback"):
                if run.get(key) is not None:
                    extras[key] = run.get(key)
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


def _ragas_sync_enabled() -> bool:
    """Default off: RAGAS en background (como stream). 1=bloquear el compare."""
    import os

    raw = (os.environ.get("PROTOTIPO_RAGAS_SYNC") or "0").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def _score_ragas_now(run_id: Optional[str]) -> list[dict[str, Any]]:
    """Puntúa y persiste RAGAS antes de devolver el compare (con timeout + ContentJudge).

    Desactivado por defecto (`PROTOTIPO_RAGAS_SYNC=0`): libera hasta ~45s de wall
    y CPU/API del juez en el path crítico. El barrido / enqueue sigue puntuando.
    """
    if not run_id:
        return []
    if not _ragas_sync_enabled():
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

    Bajo carga (`metrics_defer_recommended`) no encola: deja el barrido para
    no competir con compares que responden al usuario.
    """
    if not run_id:
        return
    try:
        from prototipo.http.compare_limits import metrics_defer_recommended

        if metrics_defer_recommended():
            _LOG.info(
                "non_human: defer ragas rescore run_id=%s (cola/carga alta)",
                run_id,
            )
            return
    except Exception:
        pass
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
            from prototipo.evaluation.non_human.singleflight import run_once

            def _score() -> None:
                NonHumanAnalysisService(persist_jsonl=False).ensure_ready_scores(
                    run_id=run_id
                )

            run_once(str(run_id), _score)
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


def _schedule_lab_persist_after_compare(
    *,
    cid: Optional[int],
    question: str,
    techniques: list[str],
    runs: list[dict[str, Any]],
    retrieved: int,
    participant_id: Optional[str],
    kb_fingerprint: Optional[str],
    s4_fallback: bool,
    labels: list[str],
    blind: dict[str, str],
    retrieved_context: Optional[list[str]] = None,
    gold_answer: Optional[str] = None,
    background: Optional[BackgroundTasks] = None,
    already_persisted_ragas: bool = False,
) -> None:
    """Persiste RAGAS pending + traces fuera del wall HTTP cuando el defer está ON."""
    from prototipo.lab.write_queue import enqueue_lab_write, lab_defer_compare_persist

    runs_snapshot = [dict(run) for run in runs]
    labels_snapshot = list(labels)
    blind_snapshot = dict(blind)
    defer = bool(participant_id and lab_defer_compare_persist() and cid is not None)

    def _job() -> None:
        run_id = None
        if not already_persisted_ragas:
            run_id = _persist_pending_ragas(
                runs_snapshot,
                question=question,
                kb_fingerprint=kb_fingerprint,
                participant_id=participant_id,
                conversation_id=cid,
                retrieved_context=retrieved_context,
                gold_answer=gold_answer,
            )
        _record_compare_runs(
            participant_id,
            question,
            cid,
            retrieved,
            runs_snapshot,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
            labels=labels_snapshot,
            blind=blind_snapshot,
        )
        if run_id is not None:
            _enqueue_ragas_rescore(run_id, background)

    if defer:
        enqueue_lab_write(key=str(cid), fn=_job)
        return
    _job()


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
    retrieved_context: Optional[list[str]] = None,
    gold_answer: Optional[str] = None,
    background: Optional[BackgroundTasks] = None,
    persist_lab: bool = True,
) -> CompareResponse:
    from prototipo.lab.write_queue import lab_defer_compare_persist

    defer = bool(
        persist_lab
        and participant_id
        and lab_defer_compare_persist()
        and cid is not None
    )
    already_persisted_ragas = False
    # Path sync (tests / defer off): score antes de armar meta/blind.
    if persist_lab and not defer:
        run_id = _persist_pending_ragas(
            runs,
            question=question,
            kb_fingerprint=kb_fingerprint,
            participant_id=participant_id,
            conversation_id=cid,
            retrieved_context=retrieved_context,
            gold_answer=gold_answer,
        )
        _score_ragas_now(run_id)
        _attach_ragas_to_runs(runs, run_id)
        already_persisted_ragas = True
        if run_id is not None:
            _enqueue_ragas_rescore(run_id, background)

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
        "retrieved_context": list(retrieved_context or []),
    }
    # Reveal ciego en memoria YA: el HTTP puede volver sin esperar Postgres.
    agent.put_blind(cid, blind, meta)
    if persist_lab:
        _schedule_lab_persist_after_compare(
            cid=cid,
            question=question,
            techniques=list(techniques),
            runs=list(meta_answers.values()),
            retrieved=retrieved,
            participant_id=participant_id,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
            labels=list(labels),
            blind=blind,
            retrieved_context=retrieved_context,
            gold_answer=gold_answer,
            background=background,
            already_persisted_ragas=already_persisted_ragas,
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
        wait_models_ready(timeout_s=15.0)
    except Exception:
        pass
    from prototipo.http.compare_limits import (
        CompareAdmitRejected,
        begin_compare_cpu_slot,
        begin_compare_llm_slot,
        begin_compare_s4_slot,
        bind_cpu_release_for_remote,
    )

    try:
        s4_meta, release_s4 = begin_compare_s4_slot(where="compare/s4")
    except CompareAdmitRejected as exc:
        raise api_error("COMPARE_BUSY") from exc
    queue_meta = dict(s4_meta)
    s4_released = False
    cpu_released = True
    release_cpu: Optional[Any] = None
    release_llm: Optional[Any] = None

    def _release_s4_only() -> None:
        nonlocal s4_released
        if s4_released:
            return
        s4_released = True
        release_s4()

    def _release_cpu_only() -> None:
        nonlocal cpu_released
        if cpu_released or release_cpu is None:
            return
        cpu_released = True
        queue_meta["cpu_slot_released_before_llm"] = 1.0
        queue_meta["cpu_slot_released_for_remote"] = float(
            queue_meta.get("cpu_slot_released_for_remote") or 0.0
        )
        release_cpu()

    def _enter_s5_phase() -> None:
        """Tras retrieve: libera S4 YA (otros retrieves siguen) y espera cupo S5."""
        nonlocal release_cpu, cpu_released
        if release_cpu is not None:
            return
        # Holgura: no retener el cupo de retrieve mientras hay cola de compresión.
        _release_s4_only()
        cpu_meta, release_cpu = begin_compare_cpu_slot(
            where="compare/s5",
            reject_when_full=False,
        )
        cpu_released = False
        queue_meta.update(cpu_meta)
        s4_wait = float(queue_meta.get("s4_queue_wait_ms") or 0)
        s5_wait = float(cpu_meta.get("queue_wait_ms") or 0)
        queue_meta["queue_wait_ms"] = s4_wait + s5_wait

    def _on_skip_s5() -> None:
        """Simple / answer-cache: no fase S5 ni LLM."""
        _release_s4_only()

    def _on_s5_complete() -> None:
        """Tras S5 real: libera CPU y toma cupo LLM antes de Haiku."""
        nonlocal release_llm
        _release_cpu_only()
        if release_llm is None:
            llm_meta, release_llm = begin_compare_llm_slot(where="compare/llm")
            queue_meta.update(llm_meta)

    try:
        with bind_cpu_release_for_remote(_release_cpu_only):
            return _handle_compare_body(
                body,
                background,
                queue_wait_ms=float(queue_meta.get("queue_wait_ms") or 0),
                queue_meta=queue_meta,
                on_s5_complete=_on_s5_complete,
                on_cpu_release=_on_skip_s5,
                on_enter_s5=_enter_s5_phase,
            )
    finally:
        if release_llm is not None:
            release_llm()
        _release_cpu_only()
        _release_s4_only()


def _handle_compare_body(
    body: CompareRequest,
    background: Optional[BackgroundTasks] = None,
    *,
    queue_wait_ms: float = 0.0,
    queue_meta: Optional[dict[str, Any]] = None,
    on_s5_complete: Optional[Any] = None,
    on_cpu_release: Optional[Any] = None,
    on_enter_s5: Optional[Any] = None,
) -> CompareResponse:
    started_at = time.perf_counter()
    techniques = _resolve_compare_techniques(body)
    mapping = body.to_inbound_mapping()
    if mapping.get("conversation_id") is None:
        mapping["conversation_id"] = alloc_conversation_id()
    inbound = IncomingUserPayload.from_mapping(mapping)
    decision = filter_message(body.text, body.history)
    if decision.is_simple:
        if on_cpu_release is not None:
            try:
                on_cpu_release()
            except Exception:
                pass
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
    s4, retrieved_context, extras = _prepare_s4_shared_context(s4, inbound)
    kb_fingerprint = getattr(s4, "kb_fingerprint", None)
    retrieved = len(getattr(getattr(s4, "candidates", None), "chunks", []) or [])
    s4_fallback = bool(extras.get("fallback"))
    gold_answer = _lookup_gold_answer(body.text)
    cached = _cached_compare_runs(body.text, techniques, kb_fingerprint)
    if cached:
        # Answer-cache: no Haiku → liberar S4 (sin cupo S5/LLM).
        _cpu_done = on_cpu_release or on_s5_complete
        if _cpu_done is not None:
            try:
                _cpu_done()
            except Exception:
                pass
        cid = inbound.conversation_id or mapping.get("conversation_id")
        for run in cached:
            run.setdefault("retrieved_context", retrieved_context)
        _enrich_runs_with_ops(
            cached,
            s4=s4,
            queue_meta=queue_meta,
            client_rtt_ms=body.client_rtt_ms,
        )
        response = _publish_compare(
            cid,
            body.text,
            techniques,
            cached,
            retrieved=retrieved,
            participant_id=body.participant_id,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
            retrieved_context=retrieved_context,
            gold_answer=gold_answer,
            background=background,
        )
        return response
    if on_enter_s5 is not None:
        on_enter_s5()
        if queue_meta is not None:
            queue_wait_ms = float(queue_meta.get("queue_wait_ms") or queue_wait_ms)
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
            on_s5_complete=on_s5_complete,
        )
    except (
        EmptyTechniquesError,
        TooManyTechniquesError,
        UnknownMethodError,
        UnknownSequenceError,
    ) as exc:
        raise http_exception_from_api(exc, where="POST /v1/compare") from exc
    except (TimeoutError, RuntimeError) as exc:
        msg = str(exc).lower()
        if (
            "queue_full" in msg
            or "remote timeout" in msg
            or "llmlingua remote timeout" in msg
            or "summarization remote timeout" in msg
            or "s4 remote timeout" in msg
            or "pruning remote timeout" in msg
        ):
            raise api_error("COMPARE_BUSY") from exc
        raise api_error("COMPARE_MODEL_FAILED") from exc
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
            "queue_wait_ms": int(round(queue_wait_ms)),
            "heavy_wait_ms": (trial.extras or {}).get("heavy_wait_ms"),
            "s4_from_cache": bool(extras.get("from_cache")),
            "s5_from_cache": (trial.extras or {}).get("s5_from_cache"),
            "reduce_ms_orig": (trial.extras or {}).get("reduce_ms_orig"),
            "s5_family": (trial.extras or {}).get("s5_family"),
            "torch_threads_effective": (trial.extras or {}).get(
                "torch_threads_effective"
            ),
            "cpu_slot_released_before_llm": bool(
                (queue_meta or {}).get("cpu_slot_released_before_llm")
            ),
            "llm_fallback": (trial.extras or {}).get("llm_fallback"),
        }
        for trial in facing.trials
    ]
    _enrich_runs_with_ops(
        runs,
        s4=s4,
        queue_meta=queue_meta,
        client_rtt_ms=body.client_rtt_ms,
    )
    techniques = [trial.technique_id for trial in facing.trials]
    cid = facing.conversation_id or inbound.conversation_id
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
        retrieved_context=retrieved_context,
        gold_answer=gold_answer,
        background=background,
    )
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
        cret = run.get("retrieved_context")
        if not isinstance(cret, list):
            cret = meta.get("retrieved_context") if isinstance(meta.get("retrieved_context"), list) else None
        raw_ctx = run.get("compressed_context_raw")
        if raw_ctx is None and isinstance(run.get("extras"), dict):
            raw_ctx = run["extras"].get("context_raw")
        focus_warnings = run.get("focus_warnings")
        if not isinstance(focus_warnings, list) and isinstance(run.get("extras"), dict):
            focus_warnings = run["extras"].get("focus_warnings")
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
                s5_from_cache=s5.get("s5_from_cache"),
                heavy_wait_ms=s5.get("heavy_wait_ms"),
                queue_wait_ms=s5.get("queue_wait_ms"),
                ragas=ragas,
                retrieved_context=[str(x) for x in cret] if isinstance(cret, list) else None,
                compressed_context_raw=str(raw_ctx) if raw_ctx is not None else None,
                compressed_context=(
                    str(run.get("compressed_context"))
                    if run.get("compressed_context") is not None
                    else None
                ),
                focus_warnings=(
                    [str(w) for w in focus_warnings]
                    if isinstance(focus_warnings, list)
                    else None
                ),
            )
        )
    return arms


def handle_compare_ragas(
    conversation_id: Optional[int],
    *,
    force: bool = False,
) -> CompareRagasResponse:
    """GET = solo lectura. Scoring solo con force=True (botón / POST)."""
    cid = conversation_id
    if force:
        _force_conversation_ragas(cid)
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


def handle_compare_pending(
    conversation_id: Optional[int],
    participant_id: Optional[str] = None,
) -> ComparePendingResponse:
    """Devuelve A/B/C ya generados (pending_blind) sin volver a calcular."""
    from prototipo.data.ledger import get_pending_blind

    key = str(conversation_id or "").strip()
    if not key:
        raise api_error("COMPARE_BLIND_NOT_FOUND")
    try:
        from prototipo.lab.store import get_store

        state = get_store().snapshot(copy=False)
    except TypeError:
        from prototipo.lab.store import get_store

        state = get_store().snapshot()
    except Exception:
        state = None
    pending = get_pending_blind(state or {}, key) if state is not None else None
    if not pending:
        # Cache en memoria del agent (misma sesión de API).
        agent = data_agent()
        meta = agent.get_compare_meta(key)
        blind = agent.get_blind(key)
        if not meta or not blind:
            raise api_error("COMPARE_BLIND_NOT_FOUND")
        pending = meta if isinstance(meta, dict) else {}
        pending.setdefault("blind", blind)
        pending.setdefault("question", str(meta.get("question") or ""))
        pending.setdefault("answers", meta.get("answers") if isinstance(meta.get("answers"), dict) else {})

    owner = str(pending.get("participant_id") or "").strip()
    pid = str(participant_id or "").strip()
    if owner and pid and owner != pid:
        raise api_error("COMPARE_BLIND_NOT_FOUND")

    answers_meta = pending.get("answers") if isinstance(pending.get("answers"), dict) else {}
    blind = pending.get("blind") if isinstance(pending.get("blind"), dict) else {}
    labels = [lab for lab in ("A", "B", "C") if lab in blind or lab in answers_meta]
    if not labels:
        labels = [lab for lab in ("A", "B", "C") if lab in answers_meta]
    out: list[CompareAnswerOut] = []
    for order, label in enumerate(labels):
        run = answers_meta.get(label) if isinstance(answers_meta.get(label), dict) else {}
        answer = str((run or {}).get("answer") or "").strip()
        if not answer:
            continue
        out.append(CompareAnswerOut(label=label, order=order, answer=answer))  # type: ignore[arg-type]
    if not out:
        raise api_error("COMPARE_BLIND_NOT_FOUND")
    cid: Optional[int]
    try:
        cid = int(key)
    except (TypeError, ValueError):
        cid = conversation_id
    return ComparePendingResponse(
        conversation_id=cid,
        question=str(pending.get("question") or "").strip(),
        answers=out,
        participant_id=owner or pid or None,
    )


def handle_compare_choice(
    conversation_id: Optional[int],
    choice: str,
    participant_id: Optional[str] = None,
    background_tasks: Optional[BackgroundTasks] = None,
    *,
    dwell_ms: Optional[int] = None,
    client_rtt_ms: Optional[int] = None,
    abandoned: Optional[bool] = None,
) -> CompareChoiceResponse:
    key = str(conversation_id or "anon")
    # Si el compare diferió la persistencia, esperar traces de esta conversación.
    try:
        from prototipo.lab.write_queue import wait_lab_write

        wait_lab_write(key, timeout_s=90.0)
    except Exception:
        _LOG.debug("compare choice: wait_lab_write falló/omitido", exc_info=True)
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
    # La elección/Likert del usuario no es tiempo perdido. Bajo carga, no
    # bloqueamos el reveal leyendo RAGAS en DB: el barrido lo completa después.
    include_db_ragas = True
    try:
        from prototipo.http.compare_limits import metrics_defer_recommended

        if metrics_defer_recommended():
            include_db_ragas = False
    except Exception:
        include_db_ragas = True
    arms = _arm_stats_from_meta(
        blind,
        meta,
        conversation_id=conversation_id,
        include_db_ragas=include_db_ragas,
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
                dwell_ms=dwell_ms,
                client_rtt_ms=client_rtt_ms,
                abandoned=abandoned,
            )
        except Exception:
            _LOG.exception("lab: no se pudo registrar la elección compare")

    # Pegar dwell/RTT en meta en memoria (arms revelados) aunque no haya participante.
    if dwell_ms is not None or client_rtt_ms is not None or abandoned is not None:
        try:
            from prototipo.data.ops_metrics import merge_ops_into_run

            client_ops = {}
            if dwell_ms is not None:
                client_ops["dwell_ms"] = int(dwell_ms)
            if client_rtt_ms is not None:
                client_ops["client_rtt_ms"] = int(client_rtt_ms)
            if abandoned is not None:
                client_ops["abandoned"] = bool(abandoned)
            for arm in meta.get("arms") or []:
                if isinstance(arm, dict):
                    merge_ops_into_run(arm, client_ops)
            if conversation_id is not None and meta:
                agent.put_blind(str(conversation_id), blind, meta)
        except Exception:
            _LOG.debug("compare choice: no se pudo anexar dwell/rtt a meta", exc_info=True)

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


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _run_dict_from_arm(
    *,
    answer: str,
    technique_id: str,
    compressed_context: str,
    llm: LlmResult,
    retrieve_ms: int,
    reduce_ms: int,
    reduce_done_from_t0_ms: int,
    llm_send_from_t0_ms: int,
    llm_ms: int,
    answer_from_t0_ms: int,
    tokens_received: int,
    tokens_reduced_to: int,
    retrieved_context: list[str],
    queue_wait_ms: int = 0,
    heavy_wait_ms: int = 0,
    s4_from_cache: bool = False,
    s5_from_cache: bool = False,
    reduce_ms_orig: int = 0,
    llm_fallback: bool = False,
    s5_family: str = "",
    torch_threads_effective: int = 0,
    cpu_slot_released_before_llm: bool = False,
    compressed_context_raw: str = "",
    focus_warnings: Optional[list[str]] = None,
) -> dict[str, Any]:
    tokens_in = int(llm.tokens_in or 0)
    tokens_out = int(llm.tokens_out or max(1, len(answer) // 4))
    tokens_cut = max(0, int(tokens_received) - int(tokens_reduced_to))
    processing_speed = (
        round(tokens_received / (reduce_ms / 1000.0), 2) if reduce_ms > 0 else None
    )
    compression_ratio = (
        float(tokens_reduced_to) / float(tokens_received)
        if tokens_received > 0
        else None
    )
    llm_ops = _llm_ops_from_result(llm)
    cache_w = int(llm_ops.get("cache_creation_input_tokens") or 0)
    cache_r = int(llm_ops.get("cache_read_input_tokens") or 0)
    try:
        from prototipo.evaluation.cost_model import cost_usd

        model = str(getattr(llm, "model", "") or "")
        provider = (
            "claude_haiku" if "haiku" in model.lower() else "claude_sonnet"
        )
        cost_claude = cost_usd(
            tokens_in,
            tokens_out,
            provider=provider,
            cache_creation_input_tokens=cache_w,
            cache_read_input_tokens=cache_r,
        )
        cost_groq = cost_usd(tokens_in, tokens_out, provider="groq_llama70")
    except Exception:
        cost_claude, cost_groq = {}, {}
    provider_name = str(getattr(llm, "provider", "") or "")
    fallback = (
        bool(llm_fallback)
        or bool(llm_ops.get("llm_fallback"))
        or provider_name in {"extractive", "echo"}
        or "fallback" in provider_name.lower()
    )
    payload = {
        "answer": answer,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_ms": answer_from_t0_ms or llm_ms,
        "technique_id": technique_id,
        "compressed_context": compressed_context,
        "compressed_context_raw": str(compressed_context_raw or ""),
        "retrieve_ms": retrieve_ms,
        "reduce_ms": reduce_ms,
        "reduce_done_from_t0_ms": reduce_done_from_t0_ms,
        "llm_send_from_t0_ms": llm_send_from_t0_ms,
        "llm_ms": llm_ms,
        "answer_from_t0_ms": answer_from_t0_ms,
        "tokens_received": tokens_received,
        "tokens_reduced_to": tokens_reduced_to,
        "tokens_cut": tokens_cut,
        "processing_speed_tok_s": processing_speed,
        "compression_ratio": compression_ratio,
        "cost_claude_usd": (cost_claude or {}).get("usd_total"),
        "cost_groq_usd": (cost_groq or {}).get("usd_total"),
        "retrieved_context": retrieved_context,
        "queue_wait_ms": int(queue_wait_ms or 0),
        "heavy_wait_ms": int(heavy_wait_ms or 0),
        "s4_from_cache": bool(s4_from_cache),
        "s5_from_cache": bool(s5_from_cache),
        "reduce_ms_orig": int(reduce_ms_orig or reduce_ms or 0),
        "s5_family": str(s5_family or ""),
        "torch_threads_effective": int(torch_threads_effective or 0),
        "cpu_slot_released_before_llm": bool(cpu_slot_released_before_llm),
        "llm_fallback": fallback,
        "llm_provider": provider_name or None,
        "llm_model": str(getattr(llm, "model", "") or "") or None,
        "focus_warnings": list(focus_warnings or []),
    }
    payload.update({k: v for k, v in llm_ops.items() if k != "llm_fallback"})
    if llm_ops:
        payload["ops"] = dict(llm_ops)
    return payload


def _stream_chunk_pause_s() -> float:
    """Pausa entre deltas para que el front vea escritura (0 en pytest)."""
    import os

    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get(
        "TESIS_DISABLE_LIVE_LLM", ""
    ).strip() in {"1", "true", "yes"}:
        return 0.0
    # Default 0: no alargar TTFB artificialmente (capacidad / UX real).
    raw = (os.environ.get("TESIS_STREAM_CHUNK_PAUSE_S") or "0").strip()
    try:
        return max(0.0, min(0.08, float(raw)))
    except ValueError:
        return 0.0


def _stream_overlap_ratio() -> float:
    """Al llegar a este % del brazo actual, arranca el LLM del siguiente."""
    import os

    raw = (os.environ.get("TESIS_STREAM_OVERLAP") or "0.65").strip()
    try:
        return max(0.4, min(0.9, float(raw)))
    except ValueError:
        return 0.65


def _emit_answer_chunks(label: str, text: str) -> Iterator[str]:
    """Emisión simple de un solo brazo (p. ej. modo simple)."""
    from prototipo.core.identity import text_stream_chunks

    parts = text_stream_chunks(text or "", size=12)
    pause = _stream_chunk_pause_s()
    for delta in parts:
        yield _sse("answer_delta", {"label": label, "delta": delta})
        if pause:
            time.sleep(pause)
    yield _sse("answer_done", {"label": label, "answer": text or ""})


def _iter_overlapped_texts_sse(
    labels: list[str],
    resolve_text: Any,
    *,
    on_arm_start: Any = None,
) -> Iterator[str]:
    """Escribe A→B→C con solape visual: al ~65% del actual arranca el siguiente.

    `resolve_text(i) -> str` puede bloquear (p. ej. esperar el LLM).
    `on_arm_start(i)` se llama al empezar a emitir el brazo i (útil para
    disparar el LLM del i+1 mientras se tipea el actual).

    Al llegar al umbral se fuerza el siguiente brazo aunque el LLM aún no
    haya terminado: se espera ahí y luego se entrelazan los deltas.
    """
    from prototipo.core.identity import text_stream_chunks

    overlap_at = _stream_overlap_ratio()
    pause = _stream_chunk_pause_s()
    n = len(labels)
    if n == 0:
        return

    parts_list: list[list[str]] = [[] for _ in range(n)]
    texts: list[str] = [""] * n
    cursor = [0] * n
    started = [False] * n
    finished = [False] * n
    resolved = [False] * n

    def _resolve(index: int) -> None:
        if resolved[index]:
            return
        text = str(resolve_text(index) or "")
        texts[index] = text
        parts_list[index] = text_stream_chunks(text, size=12) or [""]
        resolved[index] = True

    def _begin(index: int) -> Iterator[str]:
        if started[index] or index >= n:
            return
        started[index] = True
        # Phase ya, para que la UI muestre el brazo mientras espera el LLM.
        yield _sse(
            "phase",
            {"id": "S4", "title": f"Generar respuesta {labels[index]}"},
        )
        _resolve(index)
        if on_arm_start is not None:
            on_arm_start(index)

    yield from _begin(0)

    while not all(finished):
        active = [i for i in range(n) if started[i] and not finished[i]]
        for i in active:
            if cursor[i] < len(parts_list[i]):
                delta = parts_list[i][cursor[i]]
                cursor[i] += 1
                if delta:
                    yield _sse(
                        "answer_delta",
                        {"label": labels[i], "delta": delta},
                    )
            if cursor[i] >= len(parts_list[i]) and not finished[i]:
                yield _sse(
                    "answer_done",
                    {"label": labels[i], "answer": texts[i]},
                )
                finished[i] = True

        for i in range(n - 1):
            if not started[i] or started[i + 1]:
                continue
            total = max(1, len(parts_list[i]))
            progress = cursor[i] / total
            if not (finished[i] or progress >= overlap_at):
                continue
            yield from _begin(i + 1)

        if all(finished):
            break

        still_typing = any(started[i] and not finished[i] for i in range(n))
        if not still_typing:
            nxt = next((i for i in range(n) if not started[i]), None)
            if nxt is None:
                break
            yield from _begin(nxt)

        if pause:
            time.sleep(pause)


def handle_compare_stream(
    body: CompareRequest,
    *,
    queue_wait_ms: float = 0.0,
    queue_meta: Optional[dict[str, Any]] = None,
    on_s5_complete: Optional[Any] = None,
    on_cpu_release: Optional[Any] = None,
    on_enter_s5: Optional[Any] = None,
) -> Iterator[str]:
    """SSE: misma semántica que handle_compare, sin RAGAS sync en vivo.

    El cupo S4 se adquiere en el endpoint ANTES del StreamingResponse;
    `on_enter_s5` toma el cupo S5 tras retrieve; `on_s5_complete` libera S5
    antes de Haiku.
    """
    try:
        if not (body.text or "").strip():
            raise api_error("COMPARE_EMPTY_QUERY")
        if not body.techniques:
            raise api_error("COMPARE_TECHNIQUES_MISSING")
        # Emitir fase S1 antes de esperar warmup: evita SSE en blanco / proxies
        # que cortan por falta de primer byte mientras models cargan.
        yield _sse("phase", {"id": "S1", "title": "Normalizar pregunta"})
        try:
            from prototipo.http.warmup import wait_models_ready

            wait_models_ready(timeout_s=15.0)
        except Exception:
            pass

        yield from _handle_compare_stream_body(
            body,
            queue_wait_ms=float(queue_wait_ms or 0),
            queue_meta=queue_meta,
            on_s5_complete=on_s5_complete,
            on_cpu_release=on_cpu_release,
            on_enter_s5=on_enter_s5,
            skip_initial_phase=True,
        )
    except Exception as exc:
        # Errores previos al slot / validate: emitir SSE error.
        _LOG.exception("compare stream setup failed")
        detail = getattr(exc, "detail", None)
        if isinstance(detail, dict):
            message = str(detail.get("message") or detail.get("error") or exc)
            code = str(detail.get("code") or "COMPARE_STREAM_FAILED")
        else:
            message = str(detail or exc) or "COMPARE_STREAM_FAILED"
            code = getattr(exc, "code", None) or type(exc).__name__
        yield _sse("error", {"message": message, "code": str(code)})
        yield _sse("done", {"ok": False})


def _handle_compare_stream_body(
    body: CompareRequest,
    *,
    queue_wait_ms: float = 0.0,
    queue_meta: Optional[dict[str, Any]] = None,
    on_s5_complete: Optional[Any] = None,
    on_cpu_release: Optional[Any] = None,
    on_enter_s5: Optional[Any] = None,
    skip_initial_phase: bool = False,
) -> Iterator[str]:
    """Cuerpo SSE (cupo S4 ya adquirido; S5 al terminar retrieve)."""
    from prototipo.http.compare_limits import begin_compare_llm_slot

    from prototipo.compression.s5_share import clear_share, new_share_id

    llm_release: Optional[Any] = None
    share_id: Optional[str] = None

    def _skip_s5() -> None:
        done = on_cpu_release or on_s5_complete
        if done is not None:
            try:
                done()
            except Exception:
                pass

    try:
        started_at = time.perf_counter()
        s4_from_cache = False
        if not skip_initial_phase:
            yield _sse("phase", {"id": "S1", "title": "Normalizar pregunta"})
        techniques = _resolve_compare_techniques(body)
        mapping = body.to_inbound_mapping()
        if mapping.get("conversation_id") is None:
            mapping["conversation_id"] = alloc_conversation_id()
        inbound = IncomingUserPayload.from_mapping(mapping)
        decision = filter_message(body.text, body.history)
        cid = inbound.conversation_id or mapping.get("conversation_id")

        if decision.is_simple:
            _skip_s5()
            reply = decision.reply or ""
            for event in _emit_answer_chunks("A", reply):
                yield event
            yield _sse(
                "meta",
                {
                    "mode": MODE_SIMPLE,
                    "conversation_id": cid,
                    "question": body.text,
                    "intent": decision.intent,
                    "technique_count": 0,
                    "arms": [],
                    "reply": reply,
                },
            )
            yield _sse("done", {"ok": True})
            return

        yield _sse("phase", {"id": "S2", "title": "Recuperar fragmentos"})
        s4 = _run_s4(inbound)
        retrieve_ms = max(0, int((time.perf_counter() - started_at) * 1000))
        s4, retrieved_context, extras = _prepare_s4_shared_context(s4, inbound)
        kb_fingerprint = getattr(s4, "kb_fingerprint", None)
        retrieved = len(getattr(getattr(s4, "candidates", None), "chunks", []) or [])
        s4_fallback = bool(extras.get("fallback"))
        s4_from_cache = bool(extras.get("from_cache"))
        gold_answer = _lookup_gold_answer(body.text)
        candidates = candidates_as_dicts(s4.candidates)
        labels = ANSWER_LABELS[: len(techniques)]
        runs: list[dict[str, Any]] = []

        cached = _cached_compare_runs(body.text, techniques, kb_fingerprint)
        if cached:
            _skip_s5()
            cached_answers = [str(run.get("answer") or "") for run in cached]
            for event in _iter_overlapped_texts_sse(
                list(labels),
                lambda index, _answers=cached_answers: _answers[index],
            ):
                yield event
            for run in cached:
                run.setdefault("retrieved_context", retrieved_context)
                runs.append(run)
            _enrich_runs_with_ops(
                runs,
                s4=s4,
                queue_meta=queue_meta,
                client_rtt_ms=body.client_rtt_ms,
            )
            _publish_compare(
                cid,
                body.text,
                techniques,
                runs,
                retrieved=retrieved,
                participant_id=body.participant_id,
                kb_fingerprint=kb_fingerprint,
                s4_fallback=s4_fallback,
                retrieved_context=retrieved_context,
                gold_answer=gold_answer,
                background=None,
            )
            yield _sse(
                "meta",
                {
                    "mode": MODE_CONTEXT,
                    "conversation_id": cid,
                    "question": body.text,
                    "intent": "tramite",
                    "technique_count": len(runs),
                    "arms": [],
                },
            )
            yield _sse("done", {"ok": True})
            return

        if on_enter_s5 is not None:
            on_enter_s5()
            if queue_meta is not None:
                queue_wait_ms = float(queue_meta.get("queue_wait_ms") or queue_wait_ms)

        from prototipo.core.identity import IdentityQuerySource
        from prototipo.core.pipeline import DEFAULT_TEMPLATE as _DEFAULT
        from prototipo.generation import generate_labeled_contexts, warm_generation_catalog
        from prototipo.orchestration.orchestrator import (
            acquire_s5_slot,
            is_control_technique,
            is_heavy_s5_technique,
            s5_family,
        )

        from concurrent.futures import Future, ThreadPoolExecutor

        from prototipo.core.identity import ApproxTokenCounter, IdentityPromptBuilder
        from prototipo.http.prompting import COMPARE_CONTEXT_HEADER

        # Tablero por terna BIBD: rerank (y futuros prerreq) 1× entre brazos en paralelo.
        share_id = new_share_id(prefix=f"cmp-{cid or 'x'}")
        inbound.extras = dict(inbound.extras or {})
        inbound.extras["s5_share_id"] = share_id

        warm_generation_catalog(method_ids=list(techniques))
        llm = resolve_runtime_llm()
        query_source = IdentityQuerySource()
        user_message = query_source.load(inbound)
        user_message.extras = dict(user_message.extras or {})
        user_message.extras["s5_share_id"] = share_id
        prepared: list[dict[str, Any]] = []

        for label in labels:
            yield _sse(
                "phase",
                {"id": "S3", "title": f"Comprimir respuesta {label}"},
            )

        def _compress_arm(
            order: int, label: str, technique_id: str
        ) -> dict[str, Any]:
            family = s5_family(technique_id)
            with acquire_s5_slot(technique_id) as slot_meta:
                from prototipo.runtime_threads import (
                    effective_torch_threads,
                    heavy_s5_thread_boost,
                )

                t_reduce = time.perf_counter()
                with heavy_s5_thread_boost():
                    bundle = generate_labeled_contexts(
                        user_message, [technique_id], candidates=candidates
                    )
                reduce_ms = max(0, int((time.perf_counter() - t_reduce) * 1000))
                torch_n = effective_torch_threads()
            if is_heavy_s5_technique(technique_id):
                try:
                    from prototipo.runtime_memory import reclaim_inference_memory

                    reclaim_inference_memory()
                except Exception:
                    pass
            labeled_list = bundle.ordered()
            if not labeled_list:
                raise RuntimeError(f"La técnica {technique_id} no produjo contexto.")
            labeled = labeled_list[0]
            labeled.order = order
            labeled.technique_id = technique_id
            params = getattr(labeled.reduced, "params", None) or {}
            if labeled.reduced.latency_ms <= 0:
                labeled.reduced.latency_ms = reduce_ms
            reduce_done = max(0, int((time.perf_counter() - started_at) * 1000))
            from prototipo.generation.tramite_focus import prepare_context_for_llm

            try:
                context_raw = labeled.reduced.as_text("compare_stream_raw")
            except Exception:
                context_raw = labeled.reduced.text or ""
            if COMPARE_TEMPLATE == _DEFAULT:
                prepared_reduced = labeled.reduced
                compressed_text = context_raw
                focus_warnings: list[str] = []
            else:
                prepared = prepare_context_for_llm(
                    labeled.reduced,
                    user_message,
                    technique_id=technique_id,
                    skip_focus=True,
                )
                prepared_reduced = prepared.reduced
                compressed_text = prepared.context_sent
                context_raw = prepared.context_raw or context_raw
                focus_warnings = list(prepared.warnings)
            header = (
                "Contexto de documentos:\n"
                if COMPARE_TEMPLATE == _DEFAULT
                else COMPARE_CONTEXT_HEADER
            )
            prompt = IdentityPromptBuilder().build(
                user_message,
                prepared_reduced,
                COMPARE_TEMPLATE,
                technique_id,
                ApproxTokenCounter(),
                context_header=header,
            )
            return {
                "label": label,
                "technique_id": technique_id,
                "prompt": prompt,
                "reduce_ms": reduce_ms,
                "reduce_done_from_t0_ms": reduce_done,
                "compressed_text": compressed_text,
                "compressed_context_raw": context_raw,
                "focus_warnings": focus_warnings,
                "tokens_received": int(labeled.reduced.tokens_in or 0),
                "tokens_reduced_to": int(labeled.reduced.tokens_out or 0),
                "heavy_wait_ms": int(slot_meta.get("heavy_wait_ms") or 0),
                "s5_family": family,
                "torch_threads_effective": int(torch_n),
                "s5_from_cache": bool(params.get("s5_from_cache")),
                "reduce_ms_orig": int(params.get("s5_reduce_ms_orig") or reduce_ms),
                "queue_wait_ms": int(round(queue_wait_ms)),
                "s4_from_cache": s4_from_cache,
            }

        # 1) Comprimir A/B/C en paralelo y disparar Haiku por brazo apenas termina S5
        #    (solapa LLM de identity/truncate con llmlingua/pruning aún comprimiendo).
        def _llm_complete(prompt: Any) -> tuple[str, LlmResult]:
            from prototipo.generation.answer_guard import guarded_complete

            # Guardas: contexto vacío/basura → «no figura» sin LLM; eco → «no figura».
            result = guarded_complete(llm, prompt)
            answer = (result.text or "").strip()
            return answer, result

        n_arms = max(1, len(techniques))
        prepared_slots: list[Optional[dict[str, Any]]] = [None] * n_arms
        futures: dict[int, Future] = {}
        llm_send_by_index: dict[int, int] = {}
        answers_by_index: dict[int, str] = {}
        results_by_index: dict[int, LlmResult] = {}
        llm_ms_by_index: dict[int, int] = {}
        started_llm: set[int] = set()

        from concurrent.futures import as_completed

        with ThreadPoolExecutor(max_workers=n_arms) as s5_pool, ThreadPoolExecutor(
            max_workers=n_arms
        ) as llm_pool:
            s5_futs = {
                s5_pool.submit(_compress_arm, order, label, technique_id): order
                for order, (label, technique_id) in enumerate(zip(labels, techniques))
            }
            s5_remaining = len(s5_futs)

            for fut in as_completed(s5_futs):
                order = s5_futs[fut]
                arm = fut.result()
                prepared_slots[order] = arm
                s5_remaining -= 1
                if llm_release is None:
                    llm_meta, llm_release = begin_compare_llm_slot(
                        where="compare/stream/llm"
                    )
                    if queue_meta is not None:
                        queue_meta.update(llm_meta)
                if order not in started_llm:
                    started_llm.add(order)
                    llm_send_by_index[order] = max(
                        0, int((time.perf_counter() - started_at) * 1000)
                    )
                    futures[order] = llm_pool.submit(_llm_complete, arm["prompt"])
                if s5_remaining <= 0 and on_s5_complete is not None:
                    try:
                        on_s5_complete()
                    except Exception:
                        pass

            prepared = [arm for arm in prepared_slots if arm is not None]
            if len(prepared) != n_arms:
                raise RuntimeError("compare/stream: faltan brazos S5")

            def _ensure_llm(index: int) -> None:
                if index in started_llm or index >= len(prepared):
                    return
                started_llm.add(index)
                arm = prepared[index]
                llm_send_by_index[index] = max(
                    0, int((time.perf_counter() - started_at) * 1000)
                )
                futures[index] = llm_pool.submit(_llm_complete, arm["prompt"])

            def _resolve_text(index: int) -> str:
                if index in answers_by_index:
                    return answers_by_index[index]
                _ensure_llm(index)
                t_llm = time.perf_counter()
                answer, llm_result = futures[index].result()
                llm_ms_by_index[index] = max(
                    0,
                    int((time.perf_counter() - t_llm) * 1000),
                    int(llm_result.latency_ms or 0),
                )
                answers_by_index[index] = answer
                results_by_index[index] = llm_result
                return answer

            def _on_arm_start(index: int) -> None:
                # Mientras se tipa este brazo, el LLM del siguiente ya corre.
                if index + 1 < len(prepared):
                    _ensure_llm(index + 1)

            stream_labels = [str(arm["label"]) for arm in prepared]
            for event in _iter_overlapped_texts_sse(
                stream_labels,
                _resolve_text,
                on_arm_start=_on_arm_start,
            ):
                yield event

            for index, arm in enumerate(prepared):
                answer = answers_by_index.get(index) or ""
                llm_result = results_by_index.get(index)
                if llm_result is None:
                    answer = _resolve_text(index)
                    llm_result = results_by_index[index]
                answer_from_t0 = max(
                    0, int((time.perf_counter() - started_at) * 1000)
                )
                runs.append(
                    _run_dict_from_arm(
                        answer=answer,
                        technique_id=str(arm["technique_id"]),
                        compressed_context=str(arm["compressed_text"]),
                        compressed_context_raw=str(
                            arm.get("compressed_context_raw") or ""
                        ),
                        focus_warnings=list(arm.get("focus_warnings") or []),
                        llm=llm_result,
                        retrieve_ms=retrieve_ms,
                        reduce_ms=int(arm["reduce_ms"]),
                        reduce_done_from_t0_ms=int(arm["reduce_done_from_t0_ms"]),
                        llm_send_from_t0_ms=int(llm_send_by_index.get(index) or 0),
                        llm_ms=int(llm_ms_by_index.get(index) or 0),
                        answer_from_t0_ms=answer_from_t0,
                        tokens_received=int(arm["tokens_received"]),
                        tokens_reduced_to=int(arm["tokens_reduced_to"]),
                        retrieved_context=retrieved_context,
                        queue_wait_ms=int(arm.get("queue_wait_ms") or 0),
                        heavy_wait_ms=int(arm.get("heavy_wait_ms") or 0),
                        s4_from_cache=bool(arm.get("s4_from_cache")),
                        s5_from_cache=bool(arm.get("s5_from_cache")),
                        reduce_ms_orig=int(arm.get("reduce_ms_orig") or 0),
                        s5_family=str(arm.get("s5_family") or ""),
                        torch_threads_effective=int(
                            arm.get("torch_threads_effective") or 0
                        ),
                        cpu_slot_released_before_llm=bool(
                            (queue_meta or {}).get("cpu_slot_released_before_llm")
                        ),
                    )
                )

        _enrich_runs_with_ops(
            runs,
            s4=s4,
            queue_meta=queue_meta,
            client_rtt_ms=body.client_rtt_ms,
        )
        techniques = [str(run.get("technique_id") or "") for run in runs]
        _publish_compare(
            cid,
            body.text,
            techniques,
            runs,
            retrieved=retrieved,
            participant_id=body.participant_id,
            kb_fingerprint=kb_fingerprint,
            s4_fallback=s4_fallback,
            cache_answers=True,
            retrieved_context=retrieved_context,
            gold_answer=gold_answer,
            background=None,
        )
        yield _sse(
            "meta",
            {
                "mode": MODE_CONTEXT,
                "conversation_id": cid,
                "question": body.text,
                "intent": "tramite",
                "technique_count": len(runs),
                "arms": [],
            },
        )
        yield _sse("done", {"ok": True})
    except (
        EmptyTechniquesError,
        TooManyTechniquesError,
        UnknownMethodError,
        UnknownSequenceError,
    ) as exc:
        err = http_exception_from_api(exc, where="POST /v1/compare/stream")
        detail = getattr(err, "detail", None)
        message = (
            detail.get("message")
            if isinstance(detail, dict)
            else (str(detail) if detail else str(exc))
        )
        code = detail.get("code") if isinstance(detail, dict) else type(exc).__name__
        yield _sse("error", {"message": str(message), "code": str(code)})
        yield _sse("done", {"ok": False})
    except Exception as exc:
        _LOG.exception("compare stream failed")
        detail = getattr(exc, "detail", None)
        if isinstance(detail, dict):
            message = str(detail.get("message") or detail.get("error") or exc)
            code = str(detail.get("code") or "COMPARE_STREAM_FAILED")
        else:
            message = str(detail or exc) or "COMPARE_STREAM_FAILED"
            code = "COMPARE_STREAM_FAILED"
        yield _sse("error", {"message": message, "code": code})
        yield _sse("done", {"ok": False})
    finally:
        if share_id:
            try:
                clear_share(share_id)
            except Exception:
                pass
        if llm_release is not None:
            try:
                llm_release()
            except Exception:
                pass
