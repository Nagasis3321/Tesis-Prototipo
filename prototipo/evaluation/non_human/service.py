"""Orquestación del análisis no humano (RAGAS) sobre trials / brazos compare.

Persistencia canónica: `lab_ragas_scores` (PostgreSQL/SQLite del lab).
JSONL es export opcional (`persist_jsonl=True` o env PROTOTIPO_NON_HUMAN_JSONL=1).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from typing import Any, Optional

from prototipo.core.trials import AutomatedScores, UserFacingResponse, UserFacingTrial
from prototipo.evaluation.non_human.contract import pending_ragas
from prototipo.evaluation.non_human.engine import (
    RagasEngine,
    contexts_from_text,
    resolve_engine,
)
from prototipo.evaluation.non_human.persist import (
    NonHumanRunStore,
    build_record,
    new_run_id,
)
from prototipo.response.user_response import attach_automated_scores


def _jsonl_enabled(explicit: Optional[bool] = None) -> bool:
    if explicit is not None:
        return bool(explicit)
    return os.environ.get("PROTOTIPO_NON_HUMAN_JSONL", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


@dataclass
class NonHumanAnalysisService:
    """Score + registro. Modular: engine inyectable; DB vía lab store."""

    engine: RagasEngine = field(default_factory=resolve_engine)
    store: NonHumanRunStore = field(default_factory=NonHumanRunStore)
    persist_jsonl: Optional[bool] = None

    def score_triplet(
        self,
        *,
        question: str,
        answer: str,
        compressed_context: str,
        reference: Optional[str] = None,
        retrieved_context: Optional[list[str]] = None,
        gold_answer: Optional[str] = None,
    ) -> dict[str, Any]:
        """Puntúa la tripleta. Faithfulness mira C_comp; retrieved_contexts = C_ret si hay."""
        contexts = contexts_from_text(compressed_context)
        cret = [str(c).strip() for c in (retrieved_context or []) if str(c).strip()]
        ref = gold_answer if gold_answer is not None else reference
        kwargs: dict[str, Any] = {
            "question": question,
            "answer": answer,
            "contexts": contexts,
            "reference": ref,
            "retrieved_contexts": cret or None,
            "compressed_context": compressed_context,
        }
        try:
            return self.engine.score(**kwargs)
        except TypeError:
            return self.engine.score(
                question=question,
                answer=answer,
                contexts=contexts,
                reference=ref,
            )

    def analyze_trial(
        self,
        trial: UserFacingTrial,
        *,
        run_id: str,
        query_id: Optional[str] = None,
        kb_hash: Optional[str] = None,
        gold_answer: Optional[str] = None,
        retrieved_context: Optional[list[str]] = None,
    ) -> tuple[UserFacingTrial, dict[str, Any]]:
        extras = trial.extras or {}
        if gold_answer is None:
            from prototipo.evaluation.research.instance import lookup_gold_answer

            gold_answer = lookup_gold_answer(trial.user_message)
        cret = retrieved_context
        if not cret:
            extra_ret = extras.get("retrieved_context")
            if isinstance(extra_ret, list):
                cret = extra_ret
        ragas = self.score_triplet(
            question=trial.user_message,
            answer=trial.answer,
            compressed_context=trial.compressed_context,
            reference=gold_answer,
            retrieved_context=cret,
            gold_answer=gold_answer,
        )
        record = build_record(
            run_id=run_id,
            technique_id=trial.technique_id,
            order=trial.order,
            question=trial.user_message,
            answer=trial.answer,
            compressed_context=trial.compressed_context,
            ragas=ragas,
            query_id=query_id,
            tokens_in=trial.tokens_in,
            tokens_out=trial.tokens_out,
            t_comp_ms=extras.get("compression_ms") or extras.get("reduce_ms"),
            t_inf_ms=extras.get("llm_ms") or trial.latency_ms,
            tokens_pre=extras.get("tokens_received"),
            tokens_post=extras.get("tokens_reduced_to"),
            kb_hash=kb_hash,
            gold_answer=gold_answer,
            extras={"method_id": extras.get("method_id")},
            retrieved_context=cret,
            cost_aux_usd=extras.get("cost_aux_usd"),
        )
        if _jsonl_enabled(self.persist_jsonl):
            self.store.append(record)
        scores = trial.automated_scores or AutomatedScores.pending()
        updated = replace(
            trial,
            automated_scores=replace(scores, ragas=ragas),
        )
        return updated, record

    def analyze_response(
        self,
        response: UserFacingResponse,
        *,
        run_id: Optional[str] = None,
        query_id: Optional[str] = None,
        kb_hash: Optional[str] = None,
        gold_answer: Optional[str] = None,
        retrieved_context: Optional[list[str]] = None,
    ) -> tuple[UserFacingResponse, list[dict[str, Any]]]:
        rid = run_id or new_run_id()
        records: list[dict[str, Any]] = []
        trials: list[UserFacingTrial] = []
        for trial in response.trials:
            updated, record = self.analyze_trial(
                trial,
                run_id=rid,
                query_id=query_id,
                kb_hash=kb_hash,
                gold_answer=gold_answer,
                retrieved_context=retrieved_context,
            )
            trials.append(updated)
            records.append(record)
        return replace(response, trials=trials), records

    def analyze_arm_dicts(
        self,
        arms: list[dict[str, Any]],
        *,
        question: str,
        run_id: Optional[str] = None,
        query_id: Optional[str] = None,
        kb_hash: Optional[str] = None,
        gold_answer: Optional[str] = None,
        retrieved_context: Optional[list[str]] = None,
    ) -> list[dict[str, Any]]:
        rid = run_id or new_run_id()
        if gold_answer is None:
            from prototipo.evaluation.research.instance import lookup_gold_answer

            gold_answer = lookup_gold_answer(question)
        out: list[dict[str, Any]] = []
        for index, arm in enumerate(arms):
            technique_id = str(arm.get("technique_id") or arm.get("method_id") or "identity")
            answer = str(arm.get("answer") or "")
            context = str(arm.get("compressed_context") or arm.get("context") or "")
            cret = arm.get("retrieved_context") or retrieved_context
            ragas = self.score_triplet(
                question=question,
                answer=answer,
                compressed_context=context,
                reference=gold_answer,
                retrieved_context=cret if isinstance(cret, list) else None,
                gold_answer=gold_answer,
            )
            payload = dict(arm)
            payload["ragas"] = ragas
            payload["technique_id"] = technique_id
            record = build_record(
                run_id=rid,
                technique_id=technique_id,
                order=int(arm.get("order") if arm.get("order") is not None else index),
                question=question,
                answer=answer,
                compressed_context=context,
                ragas=ragas,
                query_id=query_id,
                tokens_in=arm.get("tokens_in"),
                tokens_out=arm.get("tokens_out"),
                t_comp_ms=arm.get("reduce_ms"),
                t_inf_ms=arm.get("llm_ms") or arm.get("latency_ms"),
                tokens_pre=arm.get("tokens_received"),
                tokens_post=arm.get("tokens_reduced_to"),
                kb_hash=kb_hash,
                gold_answer=gold_answer,
                retrieved_context=cret if isinstance(cret, list) else None,
                cost_aux_usd=arm.get("cost_aux_usd"),
            )
            payload["_non_human_record"] = record
            if _jsonl_enabled(self.persist_jsonl):
                self.store.append(record)
            out.append(payload)
        return out

    def rescore_pending_from_db(self, *, run_id: Optional[str] = None) -> list[dict[str, Any]]:
        """Relee filas pending/skipped/error desde lab_ragas_scores y actualiza.

        Los brazos de un mismo compare se puntúan en paralelo (hasta 3 workers)
        para no sumar latencias Claude en serie (~5 s × 3).
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import logging

        from prototipo.lab.store import get_store

        _log = logging.getLogger(__name__)
        store = get_store()
        candidates = store.ragas_rescore_candidates(run_id=run_id)
        if not candidates:
            return []

        def _score_one(row: dict[str, Any]) -> Optional[dict[str, Any]]:
            ragas = self.score_triplet(
                question=str(row.get("question") or ""),
                answer=str(row.get("answer") or ""),
                compressed_context=str(row.get("compressed_context") or ""),
                reference=row.get("gold_answer"),
                retrieved_context=row.get("retrieved_context")
                if isinstance(row.get("retrieved_context"), list)
                else None,
                gold_answer=row.get("gold_answer"),
            )
            return store.update_ragas_score(str(row["score_id"]), ragas)

        updated: list[dict[str, Any]] = []
        workers = min(3, max(1, len(candidates)))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ragas") as pool:
            futures = {pool.submit(_score_one, row): row for row in candidates}
            for future in as_completed(futures):
                row = futures[future]
                try:
                    refreshed = future.result()
                except Exception:
                    _log.exception(
                        "non_human: fallo al puntuar score_id=%s technique=%s",
                        row.get("score_id"),
                        row.get("technique_id"),
                    )
                    continue
                if refreshed:
                    updated.append(refreshed)
        return updated

    def ensure_ready_scores(
        self,
        *,
        run_id: Optional[str] = None,
        conversation_id: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Puntúa pendientes y fuerza ContentJudge si algo queda sin status=ready.

        Garantiza filas usables para la tesis: nunca dejar pending/skipped/error
        cuando hay pregunta+respuesta para evaluar.
        """
        import logging

        from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine
        from prototipo.lab.store import get_store

        _log = logging.getLogger(__name__)
        store = get_store()
        updated: list[dict[str, Any]] = []
        if run_id:
            updated = self.rescore_pending_from_db(run_id=run_id)
        elif conversation_id is None:
            updated = self.rescore_pending_from_db()

        terminal = {"ready", "ready_fallback"}
        remaining: list[dict[str, Any]] = []
        if run_id:
            remaining = [
                row
                for row in store.list_ragas(run_id=run_id, limit=50)
                if (row.get("status") or "") not in terminal
            ]
        elif conversation_id is not None:
            remaining = [
                row
                for row in store.list_ragas(conversation_id=conversation_id, limit=200)
                if (row.get("status") or "") in {"pending", "skipped", "error", ""}
            ]
        else:
            remaining = store.ragas_rescore_candidates(limit=5000)

        if not remaining:
            return updated

        # Primero el motor activo; lo que no quede ready → ContentJudge (ready_fallback).
        still: list[dict[str, Any]] = []
        for row in remaining:
            try:
                ragas = self.score_triplet(
                    question=str(row.get("question") or ""),
                    answer=str(row.get("answer") or ""),
                    compressed_context=str(row.get("compressed_context") or ""),
                    reference=row.get("gold_answer"),
                    retrieved_context=row.get("retrieved_context")
                    if isinstance(row.get("retrieved_context"), list)
                    else None,
                    gold_answer=row.get("gold_answer"),
                )
                if (ragas or {}).get("status") == "ready":
                    refreshed = store.update_ragas_score(str(row["score_id"]), ragas)
                    if refreshed:
                        updated.append(refreshed)
                    continue
            except Exception:
                _log.exception(
                    "non_human: reintento motor falló score_id=%s", row.get("score_id")
                )
            still.append(row)

        fallback = ContentJudgeEngine()
        for row in still:
            try:
                cret = row.get("retrieved_context")
                ragas = fallback.score(
                    question=str(row.get("question") or ""),
                    answer=str(row.get("answer") or ""),
                    contexts=contexts_from_text(str(row.get("compressed_context") or "")),
                    reference=row.get("gold_answer"),
                    retrieved_contexts=cret if isinstance(cret, list) else None,
                    compressed_context=str(row.get("compressed_context") or ""),
                )
                extras = dict(ragas.get("extras") or {})
                extras["fallback_after"] = row.get("status") or "pending"
                ragas["extras"] = extras
                # Distinguible del juez LLM: no contaminar agregados de tesis.
                ragas["status"] = "ready_fallback"
                refreshed = store.update_ragas_score(str(row["score_id"]), ragas)
                if refreshed:
                    updated.append(refreshed)
            except Exception:
                _log.exception(
                    "non_human: ContentJudge fallback falló score_id=%s",
                    row.get("score_id"),
                )
        return updated


def analyze_user_facing(
    response: UserFacingResponse,
    *,
    engine: Optional[RagasEngine] = None,
    persist_jsonl: Optional[bool] = None,
    run_id: Optional[str] = None,
    kb_hash: Optional[str] = None,
) -> tuple[UserFacingResponse, list[dict[str, Any]]]:
    service = NonHumanAnalysisService(
        engine=engine or resolve_engine(),
        persist_jsonl=persist_jsonl,
    )
    return service.analyze_response(response, run_id=run_id, kb_hash=kb_hash)


def attach_ragas_branch(
    response: UserFacingResponse,
    technique_id: str,
    ragas: dict[str, Any],
) -> UserFacingResponse:
    return attach_automated_scores(response, technique_id, ragas=ragas or pending_ragas())
