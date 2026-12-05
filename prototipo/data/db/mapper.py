"""Mapeo estado del lab (dict de servicio) ↔ tablas relacionales."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from prototipo.data.db.audit import audit_collection, write_audit
from prototipo.data.db.models import (
    LabAssignment,
    LabAssignmentGold,
    LabAssignmentMethod,
    LabAuditLog,
    LabBlockedIp,
    LabClientQuota,
    LabCompareArm,
    LabCompareChoice,
    LabCompareRun,
    LabFeedback,
    LabGoldQuery,
    LabParticipant,
    LabPendingBlind,
    LabProtocol,
    LabQueryIndex,
    LabRagasScore,
    LabSnapshot,
    LabSnapshotPayload,
    LabTechniqueStat,
    LabTrace,
)
from prototipo.data.ledger import empty_ledger, ensure_ledger
from prototipo.data.ragas_metrics import build_metrics_json
from prototipo.data.s5_metrics import apply_to_orm, dump_from_orm, pick_metrics


def load_state(session: Session) -> dict[str, Any]:
    from prototipo.lab.seed import empty_state

    state = empty_state()
    proto = session.get(LabProtocol, 1)
    if proto is None:
        return state
    state["protocol"] = {
        "version": proto.version,
        "n_target": proto.n_target,
        "quota_likert": proto.quota_likert,
        "quota_compare": proto.quota_compare,
        "gold_per_session": proto.gold_per_session,
        "inclusion": proto.inclusion,
        "exclusion": proto.exclusion,
        "seed": proto.seed,
        "frozen": proto.frozen,
        "kb_fingerprint": proto.kb_fingerprint,
        "api_version": proto.api_version,
    }
    state["current_id"] = proto.current_id or ""
    state["last_turn"] = proto.last_turn
    gold_rows = session.scalars(select(LabGoldQuery).order_by(LabGoldQuery.position, LabGoldQuery.gold_id)).all()
    if gold_rows:
        state["gold"] = [
            {
                "id": row.gold_id,
                "category": row.category,
                "difficulty": row.difficulty,
                "prompt": row.prompt,
                "expected_hint": row.expected_hint,
                "gold_answer": row.gold_answer or "",
            }
            for row in gold_rows
        ]
    people = session.scalars(
        select(LabParticipant)
        .options(
            selectinload(LabParticipant.assignment).selectinload(LabAssignment.methods),
            selectinload(LabParticipant.assignment).selectinload(LabAssignment.gold_items),
        )
        .order_by(LabParticipant.created_at, LabParticipant.participant_id)
    ).all()
    state["participants"] = [_participant_out(person) for person in people]
    traces = session.scalars(select(LabTrace).order_by(LabTrace.at, LabTrace.trace_id)).all()
    state["traces"] = [_trace_out(row) for row in traces]
    feedback = session.scalars(select(LabFeedback)).all()
    state["feedback"] = [
        {
            "id": row.feedback_id,
            "participant_id": row.participant_id,
            "overall": row.overall,
            "failed": row.failed,
            "missing": row.missing,
            "comment": row.comment,
            "submitted_at": row.submitted_at,
        }
        for row in feedback
    ]
    snaps = session.scalars(select(LabSnapshot)).all()
    payloads = {row.snapshot_id: row.payload for row in session.scalars(select(LabSnapshotPayload)).all()}
    state["snapshots"] = [dict(row.meta or {}, id=row.snapshot_id, created_at=row.created_at) for row in snaps]
    state["snapshot_payloads"] = payloads
    ledger = empty_ledger()
    ledger["revision"] = int(proto.revision or 0)
    ledger["conversation_seq"] = int(proto.conversation_seq or 1000)
    ledger["cache_stats"] = proto.cache_stats or {"hits": 0, "misses": 0}
    ledger["compare_runs"] = [
        _run_out(row)
        for row in session.scalars(
            select(LabCompareRun)
            .options(selectinload(LabCompareRun.arms))
            .order_by(LabCompareRun.at, LabCompareRun.run_id)
        ).all()
    ]
    ledger["compare_choices"] = [
        {
            "id": row.choice_id,
            "conversation_id": row.conversation_id,
            "participant_id": row.participant_id,
            "choice": row.choice,
            "winner_id": row.winner_id,
            "run_id": row.run_id,
            "at": row.at,
        }
        for row in session.scalars(select(LabCompareChoice)).all()
    ]
    ledger["pending_blind"] = {
        row.conversation_id: {
            "conversation_id": row.conversation_id,
            "blind": row.blind or {},
            "question": row.question,
            "retrieved": row.retrieved,
            "answers": row.answers or {},
            "participant_id": row.participant_id,
            "at": row.at,
        }
        for row in session.scalars(select(LabPendingBlind)).all()
    }
    ledger["technique_assignments"] = {}
    for person in people:
        assigned = (person.assignment)
        if assigned is None:
            continue
        ledger["technique_assignments"][person.participant_id] = {
            "participant_id": person.participant_id,
            "method_ids": [item.method_id for item in assigned.methods],
            "seed": assigned.seed,
            "at": assigned.assigned_at,
        }
    ledger["technique_ledger"] = {
        row.method_id: {
            "method_id": row.method_id,
            "n_assigned": row.n_assigned,
            "n_shown": row.n_shown,
            "n_selected": row.n_selected,
            "n_responses": row.n_responses,
        }
        for row in session.scalars(select(LabTechniqueStat)).all()
    }
    ledger["client_quotas"] = {
        row.participant_id: {
            "participant_id": row.participant_id,
            "n_responses": row.n_responses,
            "n_compare_runs": row.n_compare_runs,
            "n_choices": row.n_choices,
            "n_likert": row.n_likert,
            "gold_done": row.gold_done,
            "gold_total": row.gold_total,
            "quota_compare": row.quota_compare,
            "remaining_gold": row.remaining_gold,
            "remaining_compare": row.remaining_compare,
            "updated_at": row.updated_at,
        }
        for row in session.scalars(select(LabClientQuota)).all()
    }
    ledger["query_index"] = {
        row.query_hash: {
            "hash": row.query_hash,
            "text": row.text,
            "n_hits": row.n_hits,
            "n_compare": row.n_compare,
            "by_technique": row.by_technique or {},
            "last_at": row.last_at,
        }
        for row in session.scalars(select(LabQueryIndex)).all()
    }
    state["data_ledger"] = ledger
    return state


def persist_state(
    session: Session,
    state: dict[str, Any],
    previous: Optional[dict[str, Any]] = None,
    *,
    light_audit: bool = False,
) -> None:
    ensure_ledger(state)
    prev_ledger = (previous or {}).get("data_ledger") or empty_ledger()
    ledger = state.get("data_ledger") or empty_ledger()
    _upsert_protocol(session, state)
    _sync_gold(session, state.get("gold") or [], previous=(previous or {}).get("gold") if previous else None)
    _sync_participants(
        session,
        state.get("participants") or [],
        previous=(previous or {}).get("participants") if previous else None,
    )
    _sync_traces(
        session,
        state.get("traces") or [],
        previous=(previous or {}).get("traces") if previous else None,
    )
    _sync_feedback(
        session,
        state.get("feedback") or [],
        previous=(previous or {}).get("feedback") if previous else None,
    )
    _sync_snapshots(
        session,
        state.get("snapshots") or [],
        state.get("snapshot_payloads") or {},
        previous_snaps=(previous or {}).get("snapshots") if previous else None,
        previous_payloads=(previous or {}).get("snapshot_payloads") if previous else None,
    )
    _sync_compare_runs(
        session,
        ledger.get("compare_runs") or [],
        previous=prev_ledger.get("compare_runs") if previous else None,
    )
    _sync_compare_choices(
        session,
        ledger.get("compare_choices") or [],
        previous=prev_ledger.get("compare_choices") if previous else None,
    )
    _sync_pending_blind(
        session,
        ledger.get("pending_blind") or {},
        previous=prev_ledger.get("pending_blind") if previous else None,
    )
    _sync_quotas(
        session,
        ledger.get("client_quotas") or {},
        previous=prev_ledger.get("client_quotas") if previous else None,
    )
    _sync_technique_stats(
        session,
        ledger.get("technique_ledger") or {},
        previous=prev_ledger.get("technique_ledger") if previous else None,
    )
    _sync_query_index(
        session,
        ledger.get("query_index") or {},
        previous=prev_ledger.get("query_index") if previous else None,
    )
    if previous is not None:
        if light_audit:
            # identify/profile: no deep-diff de compares/trazas (era segundos con ledger grande).
            write_audit(
                session,
                action="mutate_light",
                entity="lab",
                entity_id=str(ledger.get("revision") or ""),
                summary=(
                    f"revisión {ledger.get('revision')} · "
                    f"{len(state.get('participants') or [])} testers (light)"
                ),
                extra={
                    "revision": ledger.get("revision"),
                    "n_participants": len(state.get("participants") or []),
                    "light": True,
                },
            )
            audit_collection(
                session,
                entity="lab_participants",
                key="id",
                previous=previous.get("participants") or [],
                current=state.get("participants") or [],
                summary_fields=("status", "email", "dni"),
            )
        else:
            _write_mutation_audit(session, previous, state)


LAB_TABLE_MODELS = {
    "lab_protocol": LabProtocol,
    "lab_gold_queries": LabGoldQuery,
    "lab_participants": LabParticipant,
    "lab_assignments": LabAssignment,
    "lab_assignment_methods": LabAssignmentMethod,
    "lab_assignment_gold": LabAssignmentGold,
    "lab_traces": LabTrace,
    "lab_compare_runs": LabCompareRun,
    "lab_compare_arms": LabCompareArm,
    "lab_compare_choices": LabCompareChoice,
    "lab_pending_blind": LabPendingBlind,
    "lab_feedback": LabFeedback,
    "lab_client_quotas": LabClientQuota,
    "lab_technique_stats": LabTechniqueStat,
    "lab_query_index": LabQueryIndex,
    "lab_snapshots": LabSnapshot,
    "lab_snapshot_payloads": LabSnapshotPayload,
    "lab_audit_log": LabAuditLog,
    "lab_blocked_ips": LabBlockedIp,
    "lab_ragas_scores": LabRagasScore,
}


def lab_table_names() -> list[str]:
    return list(LAB_TABLE_MODELS.keys())


def _dump_cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, default=str)
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def dump_lab_table(session: Session, table_name: str) -> tuple[list[str], list[list[Any]]]:
    model = LAB_TABLE_MODELS.get(table_name)
    if model is None:
        raise KeyError(table_name)
    columns = [column.name for column in model.__table__.columns]
    rows = session.query(model).all()
    out: list[list[Any]] = []
    for row in rows:
        out.append([_dump_cell(getattr(row, column, None)) for column in columns])
    return columns, out


def table_counts(session: Session) -> dict[str, int]:
    out: dict[str, int] = {}
    for name, model in LAB_TABLE_MODELS.items():
        out[name] = int(session.scalar(select(func.count()).select_from(model)) or 0)
    return out


def _participant_out(person: LabParticipant) -> dict[str, Any]:
    profile = None
    if any(
        [
            person.age_range,
            person.role,
            person.scope,
            person.study_link,
            person.tramite_experience,
            person.chatbot_experience,
            person.device,
        ]
    ):
        profile = {
            "age_range": person.age_range,
            "role": person.role,
            "scope": person.scope,
            "study_link": person.study_link,
            "tramite_experience": person.tramite_experience,
            "chatbot_experience": person.chatbot_experience,
            "device": person.device,
        }
    assigned = None
    if person.assignment is not None:
        assigned = {
            "seed": person.assignment.seed,
            "protocol": person.assignment.protocol,
            "gold_query_ids": [item.gold_id for item in person.assignment.gold_items],
            "method_ids": [item.method_id for item in person.assignment.methods],
            "current_query_index": person.assignment.current_query_index,
        }
    return {
        "id": person.participant_id,
        "code": person.code,
        "status": person.status,
        "exclude_reason": person.exclude_reason,
        "consent_at": person.consent_at,
        "protocol_version": person.protocol_version,
        "first_name": person.first_name,
        "last_name": person.last_name,
        "email": person.email,
        "dni": person.dni,
        "profile": profile,
        "assigned": assigned,
        "created_at": person.created_at,
    }


def _trace_out(row: LabTrace) -> dict[str, Any]:
    likert = None
    if row.likert_overall is not None or row.likert_utilidad is not None:
        likert = {
            "utilidad": row.likert_utilidad,
            "claridad": row.likert_claridad,
            "completitud": row.likert_completitud,
            "confianza": row.likert_confianza,
            "overall": row.likert_overall,
        }
    metrics = dump_from_orm(row)
    compare_label = metrics.get("compare_label")
    out = {
        "id": row.trace_id,
        "session_id": row.session_id,
        "participant_id": row.participant_id,
        "query_id": row.query_id,
        "query": row.query,
        "answer": row.answer,
        "method_id": row.method_id,
        "tokens_in": row.tokens_in,
        "tokens_out": row.tokens_out,
        "latency_ms": row.latency_ms,
        **metrics,
        "retrieved": row.retrieved,
        "kb_fingerprint": row.kb_fingerprint,
        "api_version": row.api_version,
        "eval_kind": row.eval_kind,
        "likert": likert,
        "compare_choice": row.compare_choice,
        "compare_winner_id": row.compare_winner_id,
        "justification": row.justification,
        "s4_fallback": row.s4_fallback,
        "at": row.at,
    }
    # Top-level explícito para reconstruir A/B/C en chat/resumen del participante.
    if isinstance(compare_label, str) and compare_label.strip():
        out["compare_label"] = compare_label.strip()
    conv = metrics.get("conversation_id")
    if conv not in (None, ""):
        out["conversation_id"] = conv
    return out


def _run_out(row: LabCompareRun) -> dict[str, Any]:
    return {
        "id": row.run_id,
        "conversation_id": row.conversation_id,
        "participant_id": row.participant_id,
        "query": row.query,
        "query_hash": row.query_hash,
        "retrieved": row.retrieved,
        "kb_fingerprint": row.kb_fingerprint,
        "s4_fallback": row.s4_fallback,
        "arms": [
            {
                "label": arm.label,
                "technique_id": arm.technique_id,
                "answer": arm.answer,
                "tokens_in": arm.tokens_in,
                "tokens_out": arm.tokens_out,
                "latency_ms": arm.latency_ms,
                **dump_from_orm(arm),
            }
            for arm in row.arms
        ],
        "choice": row.choice,
        "winner_id": row.winner_id,
        "at": row.at,
    }


def _upsert_protocol(session: Session, state: dict[str, Any]) -> None:
    proto = state.get("protocol") or {}
    ledger = state.get("data_ledger") or {}
    row = session.get(LabProtocol, 1)
    if row is None:
        row = LabProtocol(id=1)
        session.add(row)
    row.version = str(proto.get("version") or "v1")
    row.n_target = int(proto.get("n_target") or 0)
    row.quota_likert = int(proto.get("quota_likert") or 0)
    row.quota_compare = int(proto.get("quota_compare") or 0)
    row.gold_per_session = int(proto.get("gold_per_session") or 0)
    row.inclusion = str(proto.get("inclusion") or "")
    row.exclusion = str(proto.get("exclusion") or "")
    row.seed = str(proto.get("seed") or "")
    row.frozen = bool(proto.get("frozen"))
    row.kb_fingerprint = str(proto.get("kb_fingerprint") or "")
    row.api_version = str(proto.get("api_version") or "v1")
    row.revision = int(ledger.get("revision") or 0)
    row.conversation_seq = int(ledger.get("conversation_seq") or 1000)
    row.current_id = str(state.get("current_id") or "")
    row.last_turn = state.get("last_turn")
    row.cache_stats = ledger.get("cache_stats") or {"hits": 0, "misses": 0}


def _sync_simple(
    session: Session,
    model,
    pk_attr: str,
    incoming: dict[str, Any],
    apply,
    *,
    previous: Optional[dict[str, Any]] = None,
) -> None:
    """Upsert/delete por PK. Con `previous`, solo toca altas/bajas/cambios (hot path VPS)."""
    pk_col = getattr(model, pk_attr)
    if previous is None:
        existing = {
            getattr(row, pk_attr): row for row in session.scalars(select(model)).all()
        }
        keep = set(incoming)
        for key, payload in incoming.items():
            row = existing.get(key)
            if row is None:
                row = model()
                setattr(row, pk_attr, key)
                session.add(row)
            apply(row, payload)
        for key, row in existing.items():
            if key not in keep:
                session.delete(row)
        return

    prev_map = {str(k): v for k, v in previous.items()}
    curr_map = {str(k): v for k, v in incoming.items()}
    deleted = [k for k in prev_map if k not in curr_map]
    added = [k for k in curr_map if k not in prev_map]
    updated = [k for k in curr_map if k in prev_map and curr_map[k] != prev_map[k]]
    if deleted:
        session.query(model).filter(pk_col.in_(deleted)).delete(synchronize_session=False)
    need = added + updated
    if not need:
        return
    existing = {
        str(getattr(row, pk_attr)): row
        for row in session.scalars(select(model).where(pk_col.in_(need))).all()
    }
    for key in need:
        payload = curr_map[key]
        row = existing.get(key)
        if row is None:
            row = model()
            setattr(row, pk_attr, key)
            session.add(row)
        apply(row, payload)


def _sync_gold(
    session: Session,
    gold: list[dict[str, Any]],
    *,
    previous: Optional[list[dict[str, Any]]] = None,
) -> None:
    incoming = {str(item.get("id")): (index, item) for index, item in enumerate(gold) if item.get("id")}
    prev_map = None
    if previous is not None:
        prev_map = {
            str(item.get("id")): (index, item)
            for index, item in enumerate(previous)
            if item.get("id")
        }

    def apply(row: LabGoldQuery, payload: tuple[int, dict[str, Any]]) -> None:
        index, item = payload
        row.position = index
        row.category = str(item.get("category") or "General")
        row.difficulty = str(item.get("difficulty") or "media")
        row.prompt = str(item.get("prompt") or "")
        row.expected_hint = str(item.get("expected_hint") or "")
        row.gold_answer = str(item.get("gold_answer") or "")

    _sync_simple(session, LabGoldQuery, "gold_id", incoming, apply, previous=prev_map)


def _sync_participants(
    session: Session,
    people: list[dict[str, Any]],
    *,
    previous: Optional[list[dict[str, Any]]] = None,
) -> None:
    incoming = {str(item.get("id")): item for item in people if item.get("id")}
    if previous is None:
        existing = {
            row.participant_id: row for row in session.scalars(select(LabParticipant)).all()
        }
        keep = set(incoming)
        for pid, item in incoming.items():
            row = existing.get(pid)
            if row is None:
                row = LabParticipant(participant_id=pid)
                session.add(row)
            _apply_participant_row(session, row, item)
        for pid, row in existing.items():
            if pid not in keep:
                session.delete(row)
        return

    prev_map = {str(item.get("id")): item for item in previous if item.get("id")}
    deleted = [pid for pid in prev_map if pid not in incoming]
    need = [
        pid
        for pid, item in incoming.items()
        if pid not in prev_map or item != prev_map[pid]
    ]
    if deleted:
        session.query(LabParticipant).filter(
            LabParticipant.participant_id.in_(deleted)
        ).delete(synchronize_session=False)
    if not need:
        return
    existing = {
        row.participant_id: row
        for row in session.scalars(
            select(LabParticipant)
            .where(LabParticipant.participant_id.in_(need))
            .options(
                selectinload(LabParticipant.assignment).selectinload(LabAssignment.methods),
                selectinload(LabParticipant.assignment).selectinload(LabAssignment.gold_items),
            )
        ).all()
    }
    for pid in need:
        item = incoming[pid]
        row = existing.get(pid)
        if row is None:
            row = LabParticipant(participant_id=pid)
            session.add(row)
        _apply_participant_row(session, row, item)


def _apply_participant_row(
    session: Session, row: LabParticipant, item: dict[str, Any]
) -> None:
    row.code = str(item.get("code") or "")
    row.status = str(item.get("status") or "invited")
    row.exclude_reason = item.get("exclude_reason")
    row.consent_at = item.get("consent_at")
    row.protocol_version = item.get("protocol_version")
    row.first_name = str(item.get("first_name") or "")
    row.last_name = str(item.get("last_name") or "")
    row.email = str(item.get("email") or "")
    row.dni = str(item.get("dni") or "")
    profile = item.get("profile") or {}
    row.age_range = str(profile.get("age_range") or "")
    row.role = str(profile.get("role") or "")
    row.scope = str(profile.get("scope") or "")
    row.study_link = str(profile.get("study_link") or "")
    row.tramite_experience = str(profile.get("tramite_experience") or "")
    row.chatbot_experience = str(profile.get("chatbot_experience") or "")
    row.device = str(profile.get("device") or "")
    row.created_at = str(item.get("created_at") or "")
    _sync_assignment(session, row, item.get("assigned"))


def _sync_assignment(session: Session, person: LabParticipant, assigned: Optional[dict[str, Any]]) -> None:
    if not assigned:
        if person.assignment is not None:
            session.delete(person.assignment)
        return
    row = person.assignment
    if row is None:
        row = LabAssignment(participant_id=person.participant_id)
        session.add(row)
        person.assignment = row
    row.seed = str(assigned.get("seed") or "")
    row.protocol = str(assigned.get("protocol") or "compare")
    row.current_query_index = int(assigned.get("current_query_index") or 0)
    row.assigned_at = str(assigned.get("at") or person.created_at or "")
    for child in list(row.methods):
        session.delete(child)
    for child in list(row.gold_items):
        session.delete(child)
    session.flush()
    for position, method_id in enumerate(assigned.get("method_ids") or []):
        session.add(
            LabAssignmentMethod(
                participant_id=person.participant_id,
                position=position,
                method_id=str(method_id),
            )
        )
    for position, gold_id in enumerate(assigned.get("gold_query_ids") or []):
        session.add(
            LabAssignmentGold(
                participant_id=person.participant_id,
                position=position,
                gold_id=str(gold_id),
            )
        )


def _sync_traces(
    session: Session,
    traces: list[dict[str, Any]],
    *,
    previous: Optional[list[dict[str, Any]]] = None,
) -> None:
    incoming = {str(item.get("id")): item for item in traces if item.get("id")}
    prev_map = None
    if previous is not None:
        prev_map = {str(item.get("id")): item for item in previous if item.get("id")}

    def apply(row: LabTrace, item: dict[str, Any]) -> None:
        likert = item.get("likert") or {}
        row.session_id = str(item.get("session_id") or "")
        row.participant_id = str(item.get("participant_id") or "")
        row.query_id = item.get("query_id")
        row.query = str(item.get("query") or "")
        row.answer = str(item.get("answer") or "")
        row.method_id = str(item.get("method_id") or "identity")
        row.tokens_in = item.get("tokens_in")
        row.tokens_out = item.get("tokens_out")
        row.latency_ms = int(item.get("latency_ms") or 0)
        apply_to_orm(row, item)
        row.metrics_json = build_metrics_json(item)
        row.retrieved = int(item.get("retrieved") or 0)
        row.kb_fingerprint = item.get("kb_fingerprint")
        row.api_version = item.get("api_version")
        row.eval_kind = item.get("eval_kind")
        row.likert_utilidad = likert.get("utilidad") if isinstance(likert, dict) else None
        row.likert_claridad = likert.get("claridad") if isinstance(likert, dict) else None
        row.likert_completitud = likert.get("completitud") if isinstance(likert, dict) else None
        row.likert_confianza = likert.get("confianza") if isinstance(likert, dict) else None
        row.likert_overall = likert.get("overall") if isinstance(likert, dict) else None
        row.compare_choice = item.get("compare_choice")
        row.compare_winner_id = item.get("compare_winner_id")
        row.justification = str(item.get("justification") or "")
        row.s4_fallback = bool(item.get("s4_fallback"))
        row.at = str(item.get("at") or "")

    _sync_simple(session, LabTrace, "trace_id", incoming, apply, previous=prev_map)


def _sync_feedback(
    session: Session,
    rows: list[dict[str, Any]],
    *,
    previous: Optional[list[dict[str, Any]]] = None,
) -> None:
    incoming = {str(item.get("id")): item for item in rows if item.get("id")}
    prev_map = None
    if previous is not None:
        prev_map = {str(item.get("id")): item for item in previous if item.get("id")}

    def apply(row: LabFeedback, item: dict[str, Any]) -> None:
        row.participant_id = str(item.get("participant_id") or "")
        row.overall = int(item.get("overall") or 0)
        row.failed = str(item.get("failed") or "")
        row.missing = str(item.get("missing") or "")
        row.comment = str(item.get("comment") or "")
        row.submitted_at = str(item.get("submitted_at") or "")

    _sync_simple(session, LabFeedback, "feedback_id", incoming, apply, previous=prev_map)


def _sync_snapshots(
    session: Session,
    snaps: list[dict[str, Any]],
    payloads: dict[str, Any],
    *,
    previous_snaps: Optional[list[dict[str, Any]]] = None,
    previous_payloads: Optional[dict[str, Any]] = None,
) -> None:
    incoming = {str(item.get("id") or item.get("snapshot_id")): item for item in snaps if item.get("id") or item.get("snapshot_id")}
    prev_map = None
    if previous_snaps is not None:
        prev_map = {
            str(item.get("id") or item.get("snapshot_id")): item
            for item in previous_snaps
            if item.get("id") or item.get("snapshot_id")
        }

    def apply(row: LabSnapshot, item: dict[str, Any]) -> None:
        row.meta = dict(item)
        row.created_at = str(item.get("created_at") or "")

    _sync_simple(session, LabSnapshot, "snapshot_id", incoming, apply, previous=prev_map)
    payload_in = {str(k): str(v) if not isinstance(v, str) else v for k, v in payloads.items()}
    prev_payloads = None
    if previous_payloads is not None:
        prev_payloads = {
            str(k): str(v) if not isinstance(v, str) else v
            for k, v in previous_payloads.items()
        }

    def apply_payload(row: LabSnapshotPayload, text: str) -> None:
        row.payload = text

    _sync_simple(
        session,
        LabSnapshotPayload,
        "snapshot_id",
        payload_in,
        apply_payload,
        previous=prev_payloads,
    )


def _apply_compare_arm(row: LabCompareArm, arm: dict[str, Any], *, position: int) -> None:
    metrics = pick_metrics(arm)
    metrics_json = build_metrics_json(arm)
    row.position = position
    row.label = str(arm.get("label") or chr(65 + position))
    row.technique_id = str(arm.get("technique_id") or "identity")
    row.answer = str(arm.get("answer") or "")
    row.tokens_in = arm.get("tokens_in")
    row.tokens_out = arm.get("tokens_out")
    row.latency_ms = int(arm.get("latency_ms") or 0)
    row.retrieve_ms = metrics.get("retrieve_ms")
    row.reduce_ms = metrics.get("reduce_ms")
    row.reduce_done_from_t0_ms = metrics.get("reduce_done_from_t0_ms")
    row.llm_send_from_t0_ms = metrics.get("llm_send_from_t0_ms")
    row.llm_ms = metrics.get("llm_ms")
    row.answer_from_t0_ms = metrics.get("answer_from_t0_ms")
    row.tokens_received = metrics.get("tokens_received")
    row.tokens_reduced_to = metrics.get("tokens_reduced_to")
    row.tokens_cut = metrics.get("tokens_cut")
    row.processing_speed_tok_s = metrics.get("processing_speed_tok_s")
    row.cost_claude_usd = metrics.get("cost_claude_usd")
    row.cost_groq_usd = metrics.get("cost_groq_usd")
    row.compression_ratio = metrics.get("compression_ratio")
    row.metrics_json = metrics_json


def _apply_compare_run_row(session: Session, row: LabCompareRun, item: dict[str, Any]) -> None:
    run_id = str(item.get("id") or row.run_id)
    row.conversation_id = str(item.get("conversation_id") or "")
    row.participant_id = item.get("participant_id")
    row.query = str(item.get("query") or "")
    row.query_hash = str(item.get("query_hash") or "")
    row.retrieved = int(item.get("retrieved") or 0)
    row.kb_fingerprint = item.get("kb_fingerprint")
    row.s4_fallback = bool(item.get("s4_fallback"))
    row.choice = item.get("choice")
    row.winner_id = item.get("winner_id")
    row.at = str(item.get("at") or "")
    # Upsert por posición: evita delete/reinsert O(arms) en cada mutate.
    by_pos = {int(arm.position): arm for arm in list(row.arms)}
    seen: set[int] = set()
    for position, arm in enumerate(item.get("arms") or []):
        seen.add(position)
        current = by_pos.get(position)
        if current is None:
            current = LabCompareArm(run_id=run_id, position=position)
            session.add(current)
        _apply_compare_arm(current, arm, position=position)
    for position, arm_row in by_pos.items():
        if position not in seen:
            session.delete(arm_row)


def _sync_compare_runs(
    session: Session,
    runs: list[dict[str, Any]],
    *,
    previous: Optional[list[dict[str, Any]]] = None,
) -> None:
    incoming = {str(item.get("id")): item for item in runs if item.get("id")}
    if previous is None:
        existing = {row.run_id: row for row in session.scalars(select(LabCompareRun)).all()}
        keep = set(incoming)
        for run_id, item in incoming.items():
            row = existing.get(run_id)
            if row is None:
                row = LabCompareRun(run_id=run_id)
                session.add(row)
            _apply_compare_run_row(session, row, item)
        for run_id, row in existing.items():
            if run_id not in keep:
                session.delete(row)
        return

    prev_map = {str(item.get("id")): item for item in previous if item.get("id")}
    deleted = [run_id for run_id in prev_map if run_id not in incoming]
    need = [
        run_id
        for run_id, item in incoming.items()
        if run_id not in prev_map or item != prev_map[run_id]
    ]
    if deleted:
        session.query(LabCompareRun).filter(LabCompareRun.run_id.in_(deleted)).delete(
            synchronize_session=False
        )
    if not need:
        return
    existing = {
        row.run_id: row
        for row in session.scalars(
            select(LabCompareRun)
            .where(LabCompareRun.run_id.in_(need))
            .options(selectinload(LabCompareRun.arms))
        ).all()
    }
    for run_id in need:
        item = incoming[run_id]
        row = existing.get(run_id)
        if row is None:
            row = LabCompareRun(run_id=run_id)
            session.add(row)
        _apply_compare_run_row(session, row, item)


def _sync_compare_choices(
    session: Session,
    rows: list[dict[str, Any]],
    *,
    previous: Optional[list[dict[str, Any]]] = None,
) -> None:
    incoming = {str(item.get("id")): item for item in rows if item.get("id")}
    prev_map = None
    if previous is not None:
        prev_map = {str(item.get("id")): item for item in previous if item.get("id")}

    def apply(row: LabCompareChoice, item: dict[str, Any]) -> None:
        row.conversation_id = str(item.get("conversation_id") or "")
        row.participant_id = item.get("participant_id")
        row.choice = str(item.get("choice") or "")
        row.winner_id = str(item.get("winner_id") or "")
        row.run_id = item.get("run_id")
        row.at = str(item.get("at") or "")

    _sync_simple(session, LabCompareChoice, "choice_id", incoming, apply, previous=prev_map)


def _sync_pending_blind(
    session: Session,
    pending: dict[str, Any],
    *,
    previous: Optional[dict[str, Any]] = None,
) -> None:
    incoming = {str(k): v for k, v in pending.items() if isinstance(v, dict)}
    prev_map = None
    if previous is not None:
        prev_map = {str(k): v for k, v in previous.items() if isinstance(v, dict)}

    def apply(row: LabPendingBlind, item: dict[str, Any]) -> None:
        row.participant_id = item.get("participant_id")
        row.question = str(item.get("question") or "")
        row.retrieved = int(item.get("retrieved") or 0)
        row.blind = item.get("blind") or {}
        row.answers = item.get("answers") or {}
        row.at = str(item.get("at") or "")

    _sync_simple(
        session, LabPendingBlind, "conversation_id", incoming, apply, previous=prev_map
    )


def _sync_quotas(
    session: Session,
    quotas: dict[str, Any],
    *,
    previous: Optional[dict[str, Any]] = None,
) -> None:
    incoming = {str(k): v for k, v in quotas.items() if isinstance(v, dict)}
    prev_map = None
    if previous is not None:
        prev_map = {str(k): v for k, v in previous.items() if isinstance(v, dict)}

    def apply(row: LabClientQuota, item: dict[str, Any]) -> None:
        row.n_responses = int(item.get("n_responses") or 0)
        row.n_compare_runs = int(item.get("n_compare_runs") or 0)
        row.n_choices = int(item.get("n_choices") or 0)
        row.n_likert = int(item.get("n_likert") or 0)
        row.gold_done = int(item.get("gold_done") or 0)
        row.gold_total = int(item.get("gold_total") or 0)
        row.quota_compare = int(item.get("quota_compare") or 0)
        row.remaining_gold = int(item.get("remaining_gold") or 0)
        row.remaining_compare = int(item.get("remaining_compare") or 0)
        row.updated_at = str(item.get("updated_at") or "")

    _sync_simple(
        session, LabClientQuota, "participant_id", incoming, apply, previous=prev_map
    )


def _sync_technique_stats(
    session: Session,
    ledger: dict[str, Any],
    *,
    previous: Optional[dict[str, Any]] = None,
) -> None:
    incoming = {str(k): v for k, v in ledger.items() if isinstance(v, dict)}
    prev_map = None
    if previous is not None:
        prev_map = {str(k): v for k, v in previous.items() if isinstance(v, dict)}

    def apply(row: LabTechniqueStat, item: dict[str, Any]) -> None:
        row.n_assigned = int(item.get("n_assigned") or 0)
        row.n_shown = int(item.get("n_shown") or 0)
        row.n_selected = int(item.get("n_selected") or 0)
        row.n_responses = int(item.get("n_responses") or 0)

    _sync_simple(
        session, LabTechniqueStat, "method_id", incoming, apply, previous=prev_map
    )


def _sync_query_index(
    session: Session,
    index: dict[str, Any],
    *,
    previous: Optional[dict[str, Any]] = None,
) -> None:
    incoming = {str(k): v for k, v in index.items() if isinstance(v, dict)}
    prev_map = None
    if previous is not None:
        prev_map = {str(k): v for k, v in previous.items() if isinstance(v, dict)}

    def apply(row: LabQueryIndex, item: dict[str, Any]) -> None:
        row.text = str(item.get("text") or "")
        row.n_hits = int(item.get("n_hits") or 0)
        row.n_compare = int(item.get("n_compare") or 0)
        row.by_technique = item.get("by_technique") or {}
        row.last_at = str(item.get("last_at") or "")

    _sync_simple(
        session, LabQueryIndex, "query_hash", incoming, apply, previous=prev_map
    )


def _write_mutation_audit(session: Session, previous: dict[str, Any], current: dict[str, Any]) -> None:
    prev_ledger = previous.get("data_ledger") or {}
    curr_ledger = current.get("data_ledger") or {}
    write_audit(
        session,
        action="mutate",
        entity="lab",
        entity_id=str(curr_ledger.get("revision") or ""),
        summary=(
            f"revisión {curr_ledger.get('revision')} · "
            f"{len(current.get('participants') or [])} testers · "
            f"{len(current.get('traces') or [])} trazas · "
            f"{len(curr_ledger.get('compare_runs') or [])} compares"
        ),
        extra={
            "revision": curr_ledger.get("revision"),
            "n_participants": len(current.get("participants") or []),
            "n_traces": len(current.get("traces") or []),
            "n_compare_runs": len(curr_ledger.get("compare_runs") or []),
            "n_choices": len(curr_ledger.get("compare_choices") or []),
        },
    )
    audit_collection(
        session,
        entity="lab_participants",
        key="id",
        previous=previous.get("participants") or [],
        current=current.get("participants") or [],
        summary_fields=("status", "email", "dni"),
    )
    audit_collection(
        session,
        entity="lab_traces",
        key="id",
        previous=previous.get("traces") or [],
        current=current.get("traces") or [],
        summary_fields=("method_id", "eval_kind", "query_id"),
    )
    audit_collection(
        session,
        entity="lab_compare_runs",
        key="id",
        previous=prev_ledger.get("compare_runs") or [],
        current=curr_ledger.get("compare_runs") or [],
        summary_fields=("conversation_id", "winner_id"),
    )
    audit_collection(
        session,
        entity="lab_compare_choices",
        key="id",
        previous=prev_ledger.get("compare_choices") or [],
        current=curr_ledger.get("compare_choices") or [],
        summary_fields=("choice", "winner_id"),
    )
    audit_collection(
        session,
        entity="lab_feedback",
        key="id",
        previous=previous.get("feedback") or [],
        current=current.get("feedback") or [],
        summary_fields=("overall",),
    )
