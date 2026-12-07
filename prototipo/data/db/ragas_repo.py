"""Repositorio SQL de scores RAGAS (fuente canónica, escala miles de filas)."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from prototipo.data.db.models import LabRagasScore
from prototipo.data.ids import durable_id
from prototipo.data.ledger import now_iso, query_hash
from prototipo.evaluation.non_human.contract import METRIC_KEYS, SOURCE_RAGAS


def _opt_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def row_from_record(record: dict[str, Any], **meta: Any) -> dict[str, Any]:
    """Normaliza un record del servicio non_human → fila DB.

    Acepta tanto `{ragas: {...}}` como columnas planas ya normalizadas.
    """
    ragas = record.get("ragas") if isinstance(record.get("ragas"), dict) else {}
    question = str(record.get("question") or meta.get("question") or "")
    run_id = str(record.get("run_id") or meta.get("run_id") or "anon")
    technique_id = str(record.get("technique_id") or "identity")
    score_id = str(record.get("score_id") or durable_id("RG", run_id, technique_id, max_len=64))
    status = str(
        ragas.get("status")
        or record.get("status")
        or "pending"
    )
    payload = {
        "score_id": score_id[:64],
        "run_id": run_id[:64],
        "query_id": record.get("query_id") or meta.get("query_id"),
        "query_hash": str(record.get("query_hash") or query_hash(question)),
        "technique_id": technique_id[:64],
        "order_index": int(
            record.get("order")
            if record.get("order") is not None
            else record.get("order_index") or 0
        ),
        "question": question,
        "answer": str(record.get("answer") or ""),
        "compressed_context": str(record.get("compressed_context") or ""),
        "gold_answer": record.get("gold_answer"),
        "status": status,
        "source": str(ragas.get("source") or record.get("source") or SOURCE_RAGAS),
        "judge_model": ragas.get("judge_model") or record.get("judge_model"),
        "faithfulness": _opt_float(ragas.get("faithfulness", record.get("faithfulness"))),
        "answer_relevancy": _opt_float(
            ragas.get("answer_relevancy", record.get("answer_relevancy"))
        ),
        "context_precision": _opt_float(
            ragas.get("context_precision", record.get("context_precision"))
        ),
        "reason": ragas.get("reason") or record.get("reason"),
        "extras": {
            **dict(record.get("extras") or {}),
            **dict(ragas.get("extras") or {}),
        }
        or None,
        "participant_id": meta.get("participant_id") or record.get("participant_id"),
        "conversation_id": (
            str(meta["conversation_id"])
            if meta.get("conversation_id") is not None
            else (
                str(record["conversation_id"])
                if record.get("conversation_id") is not None
                else None
            )
        ),
        "kb_fingerprint": meta.get("kb_fingerprint")
        or record.get("kb_hash")
        or record.get("kb_fingerprint"),
        "trace_id": meta.get("trace_id") or record.get("trace_id"),
        "compare_run_id": meta.get("compare_run_id") or record.get("compare_run_id"),
        "tokens_pre": _opt_int(record.get("tokens_pre") or record.get("tokens_received")),
        "tokens_post": _opt_int(record.get("tokens_post") or record.get("tokens_reduced_to")),
        "compression_ratio": _opt_float(record.get("ratio") or record.get("compression_ratio")),
        "tokens_in": _opt_int(record.get("tokens_in")),
        "tokens_out": _opt_int(record.get("tokens_out")),
        "t_comp_ms": _opt_int(record.get("t_comp_ms") or record.get("reduce_ms")),
        "t_inf_ms": _opt_int(record.get("t_inf_ms") or record.get("llm_ms") or record.get("latency_ms")),
        "retrieved_context": _opt_retrieved(record.get("retrieved_context")),
        "cost_aux_usd": _opt_float(record.get("cost_aux_usd")),
        "at": str(record.get("ts_utc") or record.get("at") or now_iso()),
    }
    from prototipo.evaluation.research.formulas import remaining_ratio
    from prototipo.evaluation.research.instance import derive_instance_metrics

    # Homónimo: compression_ratio es la fracción que queda (remaining_ratio),
    # NO el %CR. Si viene vacío, se deriva como Tks_comp / Tks_base.
    if payload["compression_ratio"] is None:
        payload["compression_ratio"] = remaining_ratio(
            payload["tokens_pre"], payload["tokens_post"]
        )
    derived = derive_instance_metrics(payload)
    # remaining_ratio vive en el record/API, no es columna SQL (homónimo = compression_ratio).
    derived.pop("remaining_ratio", None)
    return derived


def _opt_int(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _opt_retrieved(value: Any) -> Optional[list[str]]:
    """Normaliza C_ret: list[str] o un string → lista. None si vacío."""
    if value is None or value == "":
        return None
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else None
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            if isinstance(item, str) and item.strip():
                out.append(item)
            elif isinstance(item, dict) and item.get("text"):
                out.append(str(item["text"]))
        return out
    return None


def upsert_scores(session: Session, rows: list[dict[str, Any]]) -> int:
    """Inserta o actualiza por (run_id, technique_id). Devuelve cantidad tocada."""
    if not rows:
        return 0
    touched = 0
    for raw in rows:
        payload = row_from_record(raw)
        existing = session.scalar(
            select(LabRagasScore).where(
                LabRagasScore.run_id == payload["run_id"],
                LabRagasScore.technique_id == payload["technique_id"],
            )
        )
        if existing is None:
            by_id = session.get(LabRagasScore, payload["score_id"])
            if by_id is not None:
                existing = by_id
        if existing is None:
            session.add(LabRagasScore(**payload))
        else:
            for key, value in payload.items():
                if key == "score_id":
                    continue
                setattr(existing, key, value)
        touched += 1
    session.flush()
    return touched


def score_out(row: LabRagasScore) -> dict[str, Any]:
    return {
        "score_id": row.score_id,
        "run_id": row.run_id,
        "query_id": row.query_id,
        "query_hash": row.query_hash,
        "technique_id": row.technique_id,
        "order_index": row.order_index,
        "question": row.question,
        "answer": row.answer,
        "compressed_context": row.compressed_context,
        "gold_answer": row.gold_answer,
        "status": row.status,
        "source": row.source,
        "judge_model": row.judge_model,
        "faithfulness": row.faithfulness,
        "answer_relevancy": row.answer_relevancy,
        "context_precision": row.context_precision,
        "reason": row.reason,
        "extras": row.extras,
        "participant_id": row.participant_id,
        "conversation_id": row.conversation_id,
        "kb_fingerprint": row.kb_fingerprint,
        "trace_id": row.trace_id,
        "compare_run_id": row.compare_run_id,
        "tokens_pre": row.tokens_pre,
        "tokens_post": row.tokens_post,
        "compression_ratio": row.compression_ratio,
        "tokens_in": row.tokens_in,
        "tokens_out": row.tokens_out,
        "t_comp_ms": row.t_comp_ms,
        "t_inf_ms": row.t_inf_ms,
        "retrieved_context": list(row.retrieved_context)
        if isinstance(row.retrieved_context, list)
        else row.retrieved_context,
        "t_total_ms": row.t_total_ms,
        "cr_pct": row.cr_pct,
        "oh_pct": row.oh_pct,
        "cost_aux_usd": row.cost_aux_usd,
        "cost_claude_usd": row.cost_claude_usd,
        "cost_identity_claude_usd": row.cost_identity_claude_usd,
        "delta_cost_usd": row.delta_cost_usd,
        "at": row.at,
        "ragas": {
            "status": row.status,
            "source": row.source,
            "faithfulness": row.faithfulness,
            "answer_relevancy": row.answer_relevancy,
            "context_precision": row.context_precision,
            "judge_model": row.judge_model,
            "reason": row.reason,
        },
    }


def list_scores(
    session: Session,
    *,
    technique_id: Optional[str] = None,
    run_id: Optional[str] = None,
    status: Optional[str] = None,
    query_hash_value: Optional[str] = None,
    conversation_id: Optional[str] = None,
    limit: int = 500,
    offset: int = 0,
) -> list[dict[str, Any]]:
    stmt: Select[Any] = select(LabRagasScore).order_by(LabRagasScore.at.desc(), LabRagasScore.score_id.desc())
    if technique_id:
        stmt = stmt.where(LabRagasScore.technique_id == technique_id)
    if run_id:
        stmt = stmt.where(LabRagasScore.run_id == run_id)
    if status:
        stmt = stmt.where(LabRagasScore.status == status)
    if query_hash_value:
        stmt = stmt.where(LabRagasScore.query_hash == query_hash_value)
    if conversation_id is not None and str(conversation_id).strip():
        stmt = stmt.where(LabRagasScore.conversation_id == str(conversation_id).strip())
    stmt = stmt.offset(max(0, int(offset))).limit(max(1, min(int(limit or 500), 5000)))
    return [score_out(row) for row in session.scalars(stmt).all()]
    stmt: Select[Any] = select(LabRagasScore).order_by(LabRagasScore.at.desc(), LabRagasScore.score_id.desc())
    if technique_id:
        stmt = stmt.where(LabRagasScore.technique_id == technique_id)
    if run_id:
        stmt = stmt.where(LabRagasScore.run_id == run_id)
    if status:
        stmt = stmt.where(LabRagasScore.status == status)
    if query_hash_value:
        stmt = stmt.where(LabRagasScore.query_hash == query_hash_value)
    stmt = stmt.offset(max(0, int(offset))).limit(max(1, min(int(limit or 500), 5000)))
    return [score_out(row) for row in session.scalars(stmt).all()]


def _incomplete_ragas_clause():
    """Huecos: pending/skipped/error, status vacío, o ready sin ninguna métrica."""
    return or_(
        LabRagasScore.status.in_(("pending", "skipped", "error")),
        LabRagasScore.status.is_(None),
        LabRagasScore.status == "",
        and_(
            LabRagasScore.faithfulness.is_(None),
            LabRagasScore.answer_relevancy.is_(None),
            LabRagasScore.context_precision.is_(None),
        ),
    )


def list_rescore_candidates(
    session: Session,
    *,
    run_id: Optional[str] = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    stmt = select(LabRagasScore).where(_incomplete_ragas_clause())
    if run_id:
        stmt = stmt.where(LabRagasScore.run_id == run_id)
    stmt = stmt.order_by(LabRagasScore.at.asc()).limit(max(1, min(int(limit or 500), 5000)))
    return [score_out(row) for row in session.scalars(stmt).all()]


def count_rescore_candidates(session: Session) -> int:
    stmt = select(func.count()).select_from(LabRagasScore).where(_incomplete_ragas_clause())
    return int(session.scalar(stmt) or 0)


def aggregate_by_technique(session: Session) -> dict[str, Any]:
    """Medias SQL por técnica (solo status=ready para scores)."""
    rows = session.scalars(select(LabRagasScore)).all()
    buckets: dict[str, list[LabRagasScore]] = {}
    for row in rows:
        buckets.setdefault(row.technique_id or "identity", []).append(row)

    techniques: list[dict[str, Any]] = []
    for technique_id, items in sorted(buckets.items()):
        ready = [r for r in items if r.status == "ready"]
        entry: dict[str, Any] = {
            "technique_id": technique_id,
            "n_records": len(items),
            "n_ready": len(ready),
            "n_pending": sum(1 for r in items if r.status == "pending"),
            "n_skipped": sum(1 for r in items if r.status == "skipped"),
            "n_error": sum(1 for r in items if r.status == "error"),
        }
        for key in METRIC_KEYS:
            values = [
                float(getattr(r, key))
                for r in ready
                if getattr(r, key) is not None
            ]
            entry[f"mean_{key}"] = round(sum(values) / len(values), 4) if values else None
        techniques.append(entry)

    total = int(session.scalar(select(func.count()).select_from(LabRagasScore)) or 0)
    return {
        "schema": "tesis.non_human.aggregate.v1",
        "source": "lab_ragas_scores",
        "n_records": total,
        "techniques": techniques,
    }


def apply_ragas_update(session: Session, score_id: str, ragas: dict[str, Any]) -> Optional[dict[str, Any]]:
    row = session.get(LabRagasScore, score_id)
    if row is None:
        return None
    # No pisar un ready (o ready_fallback) ya calculado con un reintento tardío.
    current = str(row.status or "")
    if current in {"ready", "ready_fallback"}:
        return score_out(row)
    row.status = str(ragas.get("status") or row.status)
    row.source = str(ragas.get("source") or row.source)
    row.judge_model = ragas.get("judge_model")
    row.faithfulness = _opt_float(ragas.get("faithfulness"))
    row.answer_relevancy = _opt_float(ragas.get("answer_relevancy"))
    row.context_precision = _opt_float(ragas.get("context_precision"))
    row.reason = ragas.get("reason")
    if isinstance(ragas.get("extras"), dict):
        row.extras = {**dict(row.extras or {}), **dict(ragas["extras"])}
    row.at = now_iso()
    session.flush()
    return score_out(row)
