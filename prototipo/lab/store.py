"""Persistencia relacional del laboratorio (PostgreSQL en VPS, SQLite en tests)."""

from __future__ import annotations

import json
import os
import threading
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from prototipo.data.db.engine import database_url, dialect_name, make_engine, make_session_factory, ping_engine
from prototipo.data.db.mapper import dump_lab_table, lab_table_names, load_state, persist_state, table_counts
from prototipo.data.db.migrate import ensure_columns
from prototipo.data.db.models import Base, LabAuditLog, LabProtocol
from prototipo.data.db.ragas_repo import (
    aggregate_by_technique as ragas_aggregate_by_technique,
    apply_ragas_update,
    count_rescore_candidates,
    list_rescore_candidates,
    list_scores as list_ragas_scores,
    upsert_scores as upsert_ragas_rows,
)
from prototipo.data.ledger import bump_revision, ensure_ledger
from prototipo.lab.seed import apply_canonical_campaign, demo_state, empty_state

_lock = threading.RLock()
_store: Optional["LabStore"] = None


class LabStore:
    def __init__(self, path: Optional[Path] = None, url: Optional[str] = None) -> None:
        self.url = url or database_url(path)
        self.dialect = dialect_name(self.url)
        self.engine = make_engine(self.url)
        self._factory = make_session_factory(self.engine)
        # Cache en proceso: evita load_state completo en cada compare bajo carga VPS.
        self._cache: Optional[dict[str, Any]] = None
        Base.metadata.create_all(self.engine)
        ensure_columns(self.engine)
        self._bootstrap()

    def close(self) -> None:
        self._cache = None
        self.engine.dispose()

    def ping(self) -> bool:
        return ping_engine(self.engine)

    def _cached_state(self, session: Session) -> dict[str, Any]:
        if self._cache is None:
            self._cache = load_state(session)
        return self._cache

    def snapshot(self, *, copy: bool = True) -> dict[str, Any]:
        with _lock:
            with self._factory() as session:
                state = self._cached_state(session)
                return deepcopy(state) if copy else state

    def participant_by_id(self, participant_id: str) -> Optional[dict[str, Any]]:
        """Carga un participante sin snapshot completo del lab."""
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload

        from prototipo.data.db.mapper import _participant_out
        from prototipo.data.db.models import LabAssignment, LabParticipant

        pid = str(participant_id or "").strip()
        if not pid:
            return None
        with self._factory() as session:
            row = session.scalar(
                select(LabParticipant)
                .where(LabParticipant.participant_id == pid)
                .options(
                    selectinload(LabParticipant.assignment).selectinload(
                        LabAssignment.methods
                    ),
                    selectinload(LabParticipant.assignment).selectinload(
                        LabAssignment.gold_items
                    ),
                )
            )
            if row is None:
                return None
            return _participant_out(row)

    def traces_for_participant(
        self, participant_id: str, *, limit: int = 500
    ) -> list[dict[str, Any]]:
        from sqlalchemy import select

        from prototipo.data.db.mapper import _trace_out
        from prototipo.data.db.models import LabTrace

        pid = str(participant_id or "").strip()
        if not pid:
            return []
        with self._factory() as session:
            rows = session.scalars(
                select(LabTrace)
                .where(LabTrace.participant_id == pid)
                .order_by(LabTrace.at.desc())
                .limit(max(1, min(int(limit), 5000)))
            ).all()
            return [_trace_out(row) for row in rows]

    def technique_use_counts(self, methods: list[str]) -> dict[str, int]:
        from sqlalchemy import select

        from prototipo.data.db.models import LabTechniqueStat

        wanted = [str(m).strip() for m in methods if str(m).strip()]
        if not wanted:
            return {}
        with self._factory() as session:
            rows = session.scalars(
                select(LabTechniqueStat).where(LabTechniqueStat.method_id.in_(wanted))
            ).all()
            out = {m: 0 for m in wanted}
            for row in rows:
                out[str(row.method_id)] = int(getattr(row, "n_shown", 0) or 0)
            return out

    def mutate(self, fn, *, light: bool = False) -> dict[str, Any]:
        """Aplica `fn` sobre el estado del lab.

        light=True (identify/profile/consent/assign): evita deepcopy del ledger de
        compares y el audit profundo; solo clona participantes + mapas chicos de técnicas.
        """
        with _lock:
            with self._factory() as session:
                current = self._cached_state(session)
                if light:
                    working = dict(current)
                    working["protocol"] = deepcopy(current.get("protocol") or {})
                    working["participants"] = deepcopy(current.get("participants") or [])
                    ledger_in = current.get("data_ledger") or {}
                    ledger = dict(ledger_in)
                    ledger["technique_assignments"] = deepcopy(
                        ledger_in.get("technique_assignments") or {}
                    )
                    ledger["technique_ledger"] = deepcopy(ledger_in.get("technique_ledger") or {})
                    ledger["client_quotas"] = deepcopy(ledger_in.get("client_quotas") or {})
                    working["data_ledger"] = ledger
                    next_state = fn(working)
                    if next_state is None:
                        next_state = working
                else:
                    next_state = fn(deepcopy(current))
                    if next_state is None:
                        next_state = current
                ensure_ledger(next_state)
                bump_revision(next_state)
                persist_state(
                    session,
                    next_state,
                    previous=current,
                    light_audit=light,
                )
                session.commit()
                self._cache = next_state
                self._notify(next_state)
                return next_state if light else deepcopy(next_state)

    def replace(self, state: dict[str, Any]) -> dict[str, Any]:
        with _lock:
            copied = deepcopy(state)
            ensure_ledger(copied)
            with self._factory() as session:
                previous = self._cached_state(session)
                persist_state(session, copied, previous=previous)
                session.commit()
            self._cache = copied
            self._notify(copied)
            return deepcopy(copied)

    def audit_rows(
        self,
        limit: int = 100,
        entity: Optional[str] = None,
        ip: Optional[str] = None,
        actor: Optional[str] = None,
        action: Optional[str] = None,
        since: Optional[datetime] = None,
        *,
        max_limit: int = 1000,
    ) -> list[dict[str, Any]]:
        with self._factory() as session:
            query = session.query(LabAuditLog).order_by(LabAuditLog.id.desc())
            if entity:
                query = query.filter(LabAuditLog.entity == entity)
            if ip:
                query = query.filter(LabAuditLog.ip == ip)
            if actor:
                query = query.filter(LabAuditLog.actor == actor)
            if action:
                query = query.filter(LabAuditLog.action == action)
            if since is not None:
                query = query.filter(LabAuditLog.at >= since)
            cap = max(1, int(max_limit or 1000))
            rows = query.limit(max(1, min(int(limit), cap))).all()
            return [_audit_out(row) for row in rows]

    def append_audit(self, **kwargs: Any) -> dict[str, Any]:
        from prototipo.data.db.audit import write_audit

        with _lock:
            with self._factory() as session:
                row = write_audit(session, **kwargs)
                session.commit()
                return _audit_out(row)

    def blocked_ips(self) -> list[dict[str, Any]]:
        from prototipo.data.db.security import list_blocked

        with self._factory() as session:
            return list_blocked(session)

    def ip_is_blocked(self, ip: str) -> bool:
        from prototipo.data.db.security import is_blocked

        with self._factory() as session:
            return is_blocked(session, ip)

    def block_ip(self, ip: str, *, reason: str = "", actor: str = "") -> dict[str, Any]:
        from prototipo.data.db.security import block_ip

        with _lock:
            with self._factory() as session:
                row = block_ip(session, ip, reason=reason, actor=actor)
                session.commit()
                return row

    def unblock_ip(self, ip: str) -> Optional[dict[str, Any]]:
        from prototipo.data.db.security import unblock_ip

        with _lock:
            with self._factory() as session:
                row = unblock_ip(session, ip)
                session.commit()
                return row

    def counts(self) -> dict[str, int]:
        with self._factory() as session:
            return table_counts(session)

    def table_names(self) -> list[str]:
        return lab_table_names()

    def dump_table(self, table_name: str) -> tuple[list[str], list[list[Any]]]:
        with self._factory() as session:
            return dump_lab_table(session, table_name)

    def upsert_ragas_scores(self, rows: list[dict[str, Any]]) -> int:
        """Persiste análisis no humano en lab_ragas_scores (canónico)."""
        if not rows:
            return 0
        with _lock:
            with self._factory() as session:
                n = upsert_ragas_rows(session, rows)
                session.commit()
                return n

    def ragas_aggregate(self) -> dict[str, Any]:
        with self._factory() as session:
            return ragas_aggregate_by_technique(session)

    def list_ragas(
        self,
        *,
        technique_id: Optional[str] = None,
        run_id: Optional[str] = None,
        status: Optional[str] = None,
        conversation_id: Optional[str | int] = None,
        limit: int = 500,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        with self._factory() as session:
            return list_ragas_scores(
                session,
                technique_id=technique_id,
                run_id=run_id,
                status=status,
                conversation_id=str(conversation_id) if conversation_id is not None else None,
                limit=limit,
                offset=offset,
            )

    def ragas_rescore_candidates(
        self, *, run_id: Optional[str] = None, limit: int = 500
    ) -> list[dict[str, Any]]:
        with self._factory() as session:
            return list_rescore_candidates(session, run_id=run_id, limit=limit)

    def count_ragas_rescore_candidates(self) -> int:
        with self._factory() as session:
            return count_rescore_candidates(session)

    def update_ragas_score(self, score_id: str, ragas: dict[str, Any]) -> Optional[dict[str, Any]]:
        with _lock:
            with self._factory() as session:
                row = apply_ragas_update(session, score_id, ragas)
                session.commit()
                return row

    def max_conversation_id(self) -> int:
        """Máximo conversation_id durable (runs, pending, ragas, choices)."""
        from sqlalchemy import func, select

        from prototipo.data.db.models import (
            LabCompareChoice,
            LabCompareRun,
            LabPendingBlind,
            LabRagasScore,
        )

        def _max_int(raw: Any) -> int:
            try:
                return int(str(raw).strip())
            except (TypeError, ValueError):
                return 0

        with self._factory() as session:
            candidates = [
                session.scalar(select(func.max(LabCompareRun.conversation_id))),
                session.scalar(select(func.max(LabPendingBlind.conversation_id))),
                session.scalar(select(func.max(LabRagasScore.conversation_id))),
                session.scalar(select(func.max(LabCompareChoice.conversation_id))),
            ]
            proto = session.get(LabProtocol, 1)
            if proto is not None:
                candidates.append(proto.conversation_seq)
            return max((_max_int(v) for v in candidates), default=0)

    def set_conversation_seq(self, value: int) -> None:
        """Persiste conversation_seq en lab_protocol (monótono)."""
        with _lock:
            with self._factory() as session:
                proto = session.get(LabProtocol, 1)
                if proto is None:
                    return
                current = int(proto.conversation_seq or 0)
                if int(value) > current:
                    proto.conversation_seq = int(value)
                    session.commit()

    def ip_is_blocked_cached(self, ip: str, *, ttl_s: float = 8.0) -> bool:
        """Cache corto para no pegarle a la DB en cada request del middleware."""
        import time

        key = str(ip or "").strip()
        if not key:
            return False
        now = time.monotonic()
        cache = getattr(self, "_blocked_ip_cache", None)
        if not isinstance(cache, dict):
            cache = {}
            self._blocked_ip_cache = cache
        hit = cache.get(key)
        if isinstance(hit, tuple) and len(hit) == 2 and (now - float(hit[1])) < ttl_s:
            return bool(hit[0])
        blocked = self.ip_is_blocked(key)
        cache[key] = (blocked, now)
        if len(cache) > 512:
            # Evict oldest half.
            ordered = sorted(cache.items(), key=lambda kv: float(kv[1][1]))
            for stale, _ in ordered[: len(ordered) // 2]:
                cache.pop(stale, None)
        return blocked

    def research_p1(self, **kw: Any) -> dict[str, Any]:
        from prototipo.evaluation.research.queries import p1_faithfulness_vs_compression

        return p1_faithfulness_vs_compression(**kw)

    def research_p2(self, **kw: Any) -> dict[str, Any]:
        from prototipo.evaluation.research.queries import p2_latency_cost_table

        return p2_latency_cost_table(**kw)

    def research_p3(self, **kw: Any) -> dict[str, Any]:
        from prototipo.evaluation.research.queries import p3_human_vs_ragas

        return p3_human_vs_ragas(**kw)

    def research_instances(self, **kw: Any) -> dict[str, Any]:
        from prototipo.evaluation.research.queries import list_instances

        return list_instances(**kw)

    def research_audit(self, compare_run_id: str, **kw: Any) -> Optional[dict[str, Any]]:
        from prototipo.evaluation.research.queries import audit_card

        return audit_card(compare_run_id, **kw)

    def _bootstrap(self) -> None:
        with self._factory() as session:
            proto = session.get(LabProtocol, 1)
            if proto is None:
                persist_state(session, empty_state(), previous=None)
                session.commit()
            imported = False
            if os.environ.get("TESIS_LAB_IMPORT_JSON", "").strip():
                imported = self._import_legacy_json(session)
            if imported:
                session.commit()
            if os.environ.get("TESIS_LAB_SEED", "").strip().lower() == "demo":
                state = load_state(session)
                if not state.get("participants"):
                    persist_state(session, demo_state(), previous=state)
                    session.commit()
            self._ensure_canonical_campaign(session)
            self._cache = load_state(session)
            self._hydrate_cache(session)

    def _ensure_canonical_campaign(self, session: Session) -> None:
        state = load_state(session)
        next_state, changed = apply_canonical_campaign(state)
        if not changed:
            return
        persist_state(session, next_state, previous=state)
        session.commit()

    def _hydrate_cache(self, session: Session) -> None:
        try:
            from prototipo.data.agent import bootstrap_cache_from_store

            bootstrap_cache_from_store(load_state(session))
        except Exception:
            return

    def _import_legacy_json(self, session: Session) -> bool:
        raw_path = os.environ.get("TESIS_LAB_IMPORT_JSON", "").strip()
        if not raw_path:
            return False
        path = Path(raw_path)
        if not path.is_file():
            return False
        state = load_state(session)
        if state.get("traces") or any(
            p.get("status") not in {None, "invited"} for p in (state.get("participants") or [])
        ):
            return False
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if not isinstance(payload, dict):
            return False
        merged = empty_state()
        merged.update(payload)
        persist_state(session, merged, previous=state)
        bak = path.with_suffix(path.suffix + ".imported")
        try:
            path.replace(bak)
        except OSError:
            pass
        return True

    def _notify(self, state: dict[str, Any]) -> None:
        try:
            from prototipo.data.agent import notify_durable_write

            notify_durable_write(state)
        except Exception:
            return


def _audit_out(row: LabAuditLog) -> dict[str, Any]:
    at = row.at.isoformat().replace("+00:00", "Z") if row.at else ""
    return {
        "id": row.id,
        "at": at,
        "action": row.action,
        "entity": row.entity,
        "entity_id": row.entity_id,
        "participant_id": row.participant_id,
        "actor": getattr(row, "actor", "") or "",
        "actor_kind": getattr(row, "actor_kind", "") or "",
        "ip": getattr(row, "ip", "") or "",
        "user_agent": getattr(row, "user_agent", "") or "",
        "request_path": getattr(row, "request_path", "") or "",
        "request_method": getattr(row, "request_method", "") or "",
        "summary": row.summary,
        "before": row.before_json,
        "after": row.after_json,
        "extra": row.extra,
    }


def get_store() -> LabStore:
    global _store
    with _lock:
        if _store is None:
            _store = LabStore()
        return _store


def reset_store(path: Optional[Path] = None, url: Optional[str] = None) -> LabStore:
    """Tests: motor nuevo (SQLite memoria/archivo o URL) y cache del gestor en blanco."""
    global _store
    with _lock:
        try:
            from prototipo.data.agent import reset_data_agent

            reset_data_agent()
        except Exception:
            pass
        if _store is not None:
            _store.close()
            _store = None
        _store = LabStore(path=path, url=url)
        return _store
