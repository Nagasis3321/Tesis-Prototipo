"""IPs bloqueadas del laboratorio. Alta/baja auditable."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from datetime import datetime, timezone

from prototipo.data.db.audit import write_audit
from prototipo.data.db.models import LabBlockedIp, utcnow


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def list_blocked(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(select(LabBlockedIp).order_by(LabBlockedIp.created_at.desc())).all()
    return [_out(row) for row in rows]


def is_blocked(session: Session, ip: str) -> bool:
    ip = (ip or "").strip()
    if not ip:
        return False
    return session.get(LabBlockedIp, ip) is not None


def block_ip(session: Session, ip: str, *, reason: str = "", actor: str = "") -> dict[str, Any]:
    ip = (ip or "").strip()
    if not ip:
        raise ValueError("Hace falta una IP.")
    row = session.get(LabBlockedIp, ip)
    before = _out(row) if row else None
    if row is None:
        row = LabBlockedIp(ip=ip)
        session.add(row)
    row.reason = (reason or "").strip()
    row.created_by = (actor or row.created_by or "")[:120]
    if not row.created_at:
        row.created_at = _now()
    write_audit(
        session,
        action="insert" if before is None else "update",
        entity="lab_blocked_ips",
        entity_id=ip,
        summary=f"bloqueo IP {ip}" + (f": {row.reason}" if row.reason else ""),
        before=before,
        after=_out(row),
    )
    return _out(row)


def unblock_ip(session: Session, ip: str) -> Optional[dict[str, Any]]:
    ip = (ip or "").strip()
    row = session.get(LabBlockedIp, ip)
    if row is None:
        return None
    payload = _out(row)
    write_audit(
        session,
        action="delete",
        entity="lab_blocked_ips",
        entity_id=ip,
        summary=f"desbloqueo IP {ip}",
        before=payload,
    )
    session.delete(row)
    return payload


def touch_hit(session: Session, ip: str) -> None:
    row = session.get(LabBlockedIp, ip)
    if row is None:
        return
    row.last_hit_at = utcnow()


def _out(row: LabBlockedIp) -> dict[str, Any]:
    last = row.last_hit_at.isoformat().replace("+00:00", "Z") if row.last_hit_at else None
    return {
        "ip": row.ip,
        "reason": row.reason,
        "created_by": row.created_by,
        "created_at": row.created_at,
        "last_hit_at": last,
    }
