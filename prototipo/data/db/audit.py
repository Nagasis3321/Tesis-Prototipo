"""Diff + filas de auditoría por cada escritura durable."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from prototipo.data.db.models import LabAuditLog, utcnow


def _clip(value: Any, limit: int = 4000) -> Any:
    if isinstance(value, str) and len(value) > limit:
        return value[: limit - 1] + "…"
    if isinstance(value, dict):
        return {k: _clip(v, limit) for k, v in value.items()}
    if isinstance(value, list):
        return [_clip(item, limit) for item in value[:40]]
    return value


def write_audit(
    session: Session,
    *,
    action: str,
    entity: str,
    entity_id: str = "",
    participant_id: Optional[str] = None,
    summary: str = "",
    before: Any = None,
    after: Any = None,
    extra: Optional[dict[str, Any]] = None,
) -> LabAuditLog:
    ctx: dict[str, Any] = {}
    extra_ctx: dict[str, Any] = {}
    try:
        from prototipo.http.request_context import current_context

        bound = current_context()
        ctx = bound.as_columns()
        extra_ctx = bound.as_extra()
        if not participant_id and bound.participant_id:
            participant_id = bound.participant_id
    except Exception:
        ctx = {}
        extra_ctx = {}
    merged_extra = {**extra_ctx, **(extra or {})} or None
    row = LabAuditLog(
        at=utcnow(),
        action=action,
        entity=entity,
        entity_id=str(entity_id or ""),
        participant_id=participant_id,
        actor=str(ctx.get("actor") or ""),
        actor_kind=str(ctx.get("actor_kind") or "system"),
        ip=str(ctx.get("ip") or ""),
        user_agent=str(ctx.get("user_agent") or ""),
        request_path=str(ctx.get("request_path") or ""),
        request_method=str(ctx.get("request_method") or ""),
        summary=summary,
        before_json=_clip(before) if before is not None else None,
        after_json=_clip(after) if after is not None else None,
        extra=merged_extra,
    )
    session.add(row)
    return row


def _index(rows: Iterable[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        ident = str(row.get(key) or "")
        if ident:
            out[ident] = row
    return out


def audit_collection(
    session: Session,
    *,
    entity: str,
    key: str,
    previous: list[dict[str, Any]],
    current: list[dict[str, Any]],
    participant_field: str = "participant_id",
    summary_fields: tuple[str, ...] = (),
) -> None:
    before = _index(previous, key)
    after = _index(current, key)
    for ident in sorted(set(after) - set(before)):
        row = after[ident]
        write_audit(
            session,
            action="insert",
            entity=entity,
            entity_id=ident,
            participant_id=str(row.get(participant_field) or "") or None,
            summary=_summarize(row, summary_fields) or f"alta {entity} {ident}",
            after=row,
        )
    for ident in sorted(set(before) - set(after)):
        row = before[ident]
        write_audit(
            session,
            action="delete",
            entity=entity,
            entity_id=ident,
            participant_id=str(row.get(participant_field) or "") or None,
            summary=f"baja {entity} {ident}",
            before=row,
        )
    for ident in sorted(set(before) & set(after)):
        if before[ident] == after[ident]:
            continue
        row = after[ident]
        write_audit(
            session,
            action="update",
            entity=entity,
            entity_id=ident,
            participant_id=str(row.get(participant_field) or "") or None,
            summary=_summarize(row, summary_fields) or f"cambio {entity} {ident}",
            before=before[ident],
            after=row,
        )


def _summarize(row: dict[str, Any], fields: tuple[str, ...]) -> str:
    if not fields:
        return ""
    parts = [f"{field}={row.get(field)}" for field in fields if row.get(field) not in (None, "")]
    return ", ".join(parts)
