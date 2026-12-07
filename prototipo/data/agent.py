"""Agente gestor de datos: rutea, cachea y deriva información del laboratorio.

Capas:
- durable: `data_ledger` dentro del JSON del lab (sobrevive reinicios)
- caliente: Redis (o memoria) para stats, mapas ciegos, cupos y respuestas repetidas
"""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any, Callable, Optional

from prototipo.data import keys
from prototipo.data.analytics import build_insights
from prototipo.data.cache.factory import get_cache, reset_cache
from prototipo.data.cache.port import CachePort
from prototipo.data.ledger import (
    ensure_ledger,
    get_pending_blind,
    query_hash,
    revision_of,
)

_LOG = logging.getLogger(__name__)
_HOT_TTL = 120
_ANSWER_TTL = 3600
_S4_TTL = 86400
_S5_TTL = 86400
_ARM_TTL = 86400
_BLIND_TTL = 86400
_FREQ_TTL = 86400
_COMPARE_RUN_TTL = 86400
_FREQ_TOP_N = 40
_COMPARE_RUN_WARM_N = 20
_agent: Optional["DataManagerAgent"] = None
_CONV_SEQ_LOCK = threading.Lock()

Compute = Callable[[], dict[str, Any]]


def _answer_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_ANSWER_CACHE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _s4_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_S4_CACHE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _s5_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_S5_CACHE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _arm_compute_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_ARM_COMPUTE_CACHE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _freq_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_FREQ_CACHE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


class DataManagerAgent:
    """Único punto de acceso rápido a datos partidos del prototipo."""

    def __init__(self, cache: Optional[CachePort] = None) -> None:
        self.cache = cache or get_cache()

    def backend_name(self) -> str:
        return self.cache.backend_name()

    def ping(self) -> bool:
        try:
            return bool(self.cache.ping())
        except Exception:
            return False

    def cache_status(self) -> dict[str, Any]:
        backend = self.backend_name()
        alive = self.ping()
        hits, misses = self._cache_counters()
        total = hits + misses
        return {
            "backend": backend,
            "alive": alive,
            "redis_ok": backend == "redis" and alive,
            "answer_cache": _answer_cache_enabled(),
            "s4_cache": _s4_cache_enabled(),
            "s5_cache": _s5_cache_enabled(),
            "arm_compute_cache": _arm_compute_cache_enabled(),
            "freq_cache": _freq_cache_enabled(),
            "cache_hits": hits,
            "cache_misses": misses,
            "cache_hit_rate": round(hits / total, 4) if total else None,
            "ttl": {
                "hot_s": _HOT_TTL,
                "answer_s": _ANSWER_TTL,
                "s4_s": _S4_TTL,
                "s5_s": _S5_TTL,
                "arm_s": _ARM_TTL,
                "frequent_s": _FREQ_TTL,
                "blind_s": _BLIND_TTL,
            },
        }

    def alloc_conversation_id(self) -> int:
        """INCR atómico; si falta la clave, seed desde durable (nunca reinicia a 1000)."""
        with _CONV_SEQ_LOCK:
            current = self.cache.get(keys.CONV_SEQ)
            if current is None:
                seed = self._max_conversation_id_durable()
                # base=max(seed,999) → primer incr = base+1 (≥1000 si DB vacía).
                base = max(int(seed or 0), 999)
                self.cache.set(keys.CONV_SEQ, str(base))
            nxt = int(self.cache.incr(keys.CONV_SEQ))
        self._persist_conversation_seq(nxt)
        return nxt

    def _max_conversation_id_durable(self) -> int:
        try:
            from prototipo.lab.store import get_store

            return int(get_store().max_conversation_id() or 0)
        except Exception:
            _LOG.debug("alloc_conversation_id: seed durable falló", exc_info=True)
            return 0

    def _persist_conversation_seq(self, value: int) -> None:
        try:
            from prototipo.lab.store import get_store

            get_store().set_conversation_seq(int(value))
        except Exception:
            _LOG.debug(
                "alloc_conversation_id: no se pudo persistir conversation_seq=%s",
                value,
                exc_info=True,
            )

    def put_blind(
        self,
        conversation_id: Any,
        blind: dict[str, str],
        meta: dict[str, Any],
    ) -> None:
        cid = str(conversation_id or "anon")
        self._set_json(keys.compare_blind(cid), blind, _BLIND_TTL)
        self._set_json(keys.compare_meta(cid), meta, _BLIND_TTL)

    def forget_blind(self, conversation_id: Any) -> None:
        """Invalida mapa ciego en cache tras el choice (durable ya lo sacó de pending)."""
        cid = str(conversation_id or "anon")
        self.cache.delete(keys.compare_blind(cid))
        self.cache.delete(keys.compare_meta(cid))

    def get_blind(self, conversation_id: Any, state: Optional[dict[str, Any]] = None) -> dict[str, str]:
        cid = str(conversation_id or "anon")
        cached = self._get_json(keys.compare_blind(cid))
        if isinstance(cached, dict) and cached:
            self._hit()
            return {str(k): str(v) for k, v in cached.items()}
        self._miss()
        if state is not None:
            pending = get_pending_blind(state, cid)
            if pending and isinstance(pending.get("blind"), dict):
                blind = {str(k): str(v) for k, v in pending["blind"].items()}
                self.put_blind(cid, blind, pending)
                return blind
        return {}

    def get_compare_meta(self, conversation_id: Any, state: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        cid = str(conversation_id or "anon")
        cached = self._get_json(keys.compare_meta(cid))
        if isinstance(cached, dict):
            self._hit()
            return cached
        self._miss()
        if state is not None:
            pending = get_pending_blind(state, cid)
            return dict(pending) if pending else {}
        return {}

    def remember_rating(self, conversation_id: Any, rating: float, comment: str = "") -> int:
        key = keys.rating(str(conversation_id or "anon"))
        rows = self._get_json(key)
        if not isinstance(rows, list):
            rows = []
        rows.append({"rating": rating, "comment": comment})
        self._set_json(key, rows, _BLIND_TTL)
        return len(rows)

    def remember_answer(
        self,
        question: str,
        technique_id: str,
        kb_fingerprint: Optional[str],
        payload: dict[str, Any],
    ) -> None:
        if not _answer_cache_enabled() or not question:
            return
        if not str((payload or {}).get("answer") or "").strip():
            return
        digest = query_hash(question)
        self._set_json(
            keys.answer(digest, technique_id, kb_fingerprint or "-"),
            payload,
            _ANSWER_TTL,
        )

    def recall_answer(
        self,
        question: str,
        technique_id: str,
        kb_fingerprint: Optional[str],
    ) -> Optional[dict[str, Any]]:
        if not _answer_cache_enabled() or not question:
            return None
        digest = query_hash(question)
        payload = self._get_json(keys.answer(digest, technique_id, kb_fingerprint or "-"))
        if isinstance(payload, dict) and payload.get("answer"):
            self._hit()
            return payload
        self._miss()
        return None

    def remember_s4(
        self,
        question: str,
        kb_fingerprint: Optional[str],
        payload: dict[str, Any],
    ) -> None:
        if not _s4_cache_enabled() or not question:
            return
        self._set_json(
            keys.s4_candidates(query_hash(question), kb_fingerprint or "-"),
            payload,
            _S4_TTL,
        )

    def recall_s4(self, question: str, kb_fingerprint: Optional[str]) -> Optional[dict[str, Any]]:
        if not _s4_cache_enabled() or not question:
            return None
        payload = self._get_json(keys.s4_candidates(query_hash(question), kb_fingerprint or "-"))
        if isinstance(payload, dict) and payload.get("candidates") is not None:
            self._hit()
            return payload
        self._miss()
        return None

    def remember_s5(self, digest: str, payload: dict[str, Any]) -> None:
        if not _s5_cache_enabled() or not digest:
            return
        if not isinstance(payload, dict) or not payload:
            return
        self._set_json(keys.s5_reduced(digest), payload, _S5_TTL)

    def recall_s5(self, digest: str) -> Optional[dict[str, Any]]:
        if not _s5_cache_enabled() or not digest:
            return None
        payload = self._get_json(keys.s5_reduced(digest))
        if isinstance(payload, dict) and payload.get("method_id"):
            self._hit()
            return payload
        self._miss()
        return None

    def remember_arm_compute(self, arm_key: str, record: dict[str, Any]) -> None:
        """Persiste snapshot S4/S5 (Redis + PG defer). Sin Likert."""
        if not _arm_compute_cache_enabled() or not arm_key:
            return
        if not isinstance(record, dict) or not record:
            return
        try:
            from prototipo.data.arm_compute import strip_non_server_fields

            cleaned = strip_non_server_fields(record)
        except Exception:
            cleaned = dict(record)
        self._set_json(keys.arm_compute(arm_key), cleaned, _ARM_TTL)
        try:
            from prototipo.data.arm_compute import persist_arm_compute_pg
            from prototipo.lab.write_queue import enqueue_lab_write, lab_defer_compare_persist

            if lab_defer_compare_persist():
                enqueue_lab_write(
                    key=f"arm:{arm_key}",
                    fn=lambda: persist_arm_compute_pg(cleaned),
                )
            else:
                persist_arm_compute_pg(cleaned)
        except Exception:
            try:
                from prototipo.data.arm_compute import persist_arm_compute_pg

                persist_arm_compute_pg(cleaned)
            except Exception:
                pass

    def recall_arm_compute(self, arm_key: str) -> Optional[dict[str, Any]]:
        if not _arm_compute_cache_enabled() or not arm_key:
            return None
        payload = self._get_json(keys.arm_compute(arm_key))
        if isinstance(payload, dict) and payload.get("schema") == "tesis.arm_compute.v1":
            self._hit()
            return payload
        try:
            from prototipo.data.arm_compute import recall_arm_compute_pg

            pg_row = recall_arm_compute_pg(arm_key)
        except Exception:
            pg_row = None
        if isinstance(pg_row, dict) and pg_row.get("schema") == "tesis.arm_compute.v1":
            self._hit()
            try:
                self._set_json(keys.arm_compute(arm_key), pg_row, _ARM_TTL)
            except Exception:
                pass
            return pg_row
        self._miss()
        return None

    def remember_frequent(self, row: dict[str, Any]) -> None:
        if not _freq_cache_enabled():
            return
        digest = str(row.get("hash") or "").strip()
        if not digest:
            return
        self._set_json(keys.frequent(digest), row, _FREQ_TTL)

    def recall_frequent(self, question: str) -> Optional[dict[str, Any]]:
        if not _freq_cache_enabled() or not question:
            return None
        payload = self._get_json(keys.frequent(query_hash(question)))
        if isinstance(payload, dict) and payload.get("hash"):
            self._hit()
            return payload
        self._miss()
        return None

    def remember_compare_run(self, row: dict[str, Any]) -> None:
        run_id = str(row.get("id") or "").strip()
        if not run_id:
            return
        self._set_json(keys.compare_run(run_id), row, _COMPARE_RUN_TTL)

    def recall_compare_run(self, run_id: str) -> Optional[dict[str, Any]]:
        rid = str(run_id or "").strip()
        if not rid:
            return None
        payload = self._get_json(keys.compare_run(rid))
        if isinstance(payload, dict) and payload.get("id"):
            self._hit()
            return payload
        self._miss()
        return None

    def hot_frequent(self, state: dict[str, Any], *, limit: int = 20) -> list[dict[str, Any]]:
        if _freq_cache_enabled():
            cached = self._get_json(keys.FREQ_TOP)
            if isinstance(cached, list) and cached:
                self._hit()
                return list(cached)[:limit]
            self._miss()
        ledger = ensure_ledger(state)
        rows = sorted(
            (ledger.get("query_index") or {}).values(),
            key=lambda row: int(row.get("n_hits") or 0),
            reverse=True,
        )[:limit]
        if _freq_cache_enabled() and rows:
            self._set_json(keys.FREQ_TOP, rows, _HOT_TTL)
        return rows

    def hot_payload(self, state: dict[str, Any], compute: Compute, *, kind: str = "bundle") -> dict[str, Any]:
        rev = revision_of(state)
        key = keys.hot_bundle(rev) if kind == "bundle" else keys.hot_stats(rev)
        cached = self._get_json(key)
        if isinstance(cached, dict) and cached:
            self._hit()
            return cached
        self._miss()
        payload = compute()
        self._set_json(key, payload, _HOT_TTL)
        return payload

    def hot_session(
        self,
        state: dict[str, Any],
        participant_id: str,
        compute: Compute,
    ) -> dict[str, Any]:
        rev = revision_of(state)
        key = keys.hot_session(participant_id or "-", rev)
        cached = self._get_json(key)
        if isinstance(cached, dict) and cached:
            self._hit()
            return cached
        self._miss()
        payload = compute()
        self._set_json(key, payload, _HOT_TTL)
        return payload

    def invalidate_stale_hot(self, keep_revision: int) -> int:
        """Borra hot keys de revisiones != keep. Prefijos acotados; nunca FLUSHDB.

        Tras bump_revision las claves `…:{rev}` anteriores dejan de leerse; este
        clear evita que acumulen memoria hasta el TTL (_HOT_TTL).
        """
        keep = str(int(keep_revision))
        deleted = 0
        for prefix in keys.HOT_REVISION_PREFIXES:
            for key in self.cache.keys(f"{prefix}*"):
                if key.rsplit(":", 1)[-1] == keep:
                    continue
                self.cache.delete(key)
                deleted += 1
        return deleted

    def hydrate_from_state(self, state: dict[str, Any]) -> None:
        ledger = ensure_ledger(state)
        rev = revision_of(state)
        self.invalidate_stale_hot(rev)

        batch: list[tuple[str, Any, Optional[int]]] = []
        for cid, row in (ledger.get("pending_blind") or {}).items():
            if not isinstance(row, dict):
                continue
            blind = row.get("blind") or {}
            if isinstance(blind, dict) and blind:
                batch.append(
                    (
                        keys.compare_blind(str(cid)),
                        {str(k): str(v) for k, v in blind.items()},
                        _BLIND_TTL,
                    )
                )
                batch.append((keys.compare_meta(str(cid)), row, _BLIND_TTL))
        for pid, quota in (ledger.get("client_quotas") or {}).items():
            if isinstance(quota, dict):
                batch.append((keys.quota(str(pid)), quota, _BLIND_TTL))
        for pid, assigned in (ledger.get("technique_assignments") or {}).items():
            if isinstance(assigned, dict):
                batch.append((keys.tech_assign(str(pid)), assigned, _BLIND_TTL))
        for row in list(ledger.get("compare_runs") or [])[-_COMPARE_RUN_WARM_N:]:
            if isinstance(row, dict) and row.get("id"):
                batch.append((keys.compare_run(str(row["id"])), row, _COMPARE_RUN_TTL))
        self._set_json_many(batch)

        seq = int(ledger.get("conversation_seq") or 1000)
        current_raw = self.cache.get(keys.CONV_SEQ)
        current = int(current_raw) if current_raw is not None else None
        target = seq if current is None else max(seq, current)
        self.cache.set(keys.CONV_SEQ, str(target))
        self._hydrate_frequent(ledger)
        # insights revision-scoped; hot_session/hot_bundle se llenan en el 1er hit real
        # (no stub: session_bundle exige payload completo con state/totals).
        try:
            self.insights(state)
        except Exception:
            _LOG.debug("data-gestor: warm insights falló", exc_info=True)

    def _hydrate_frequent(self, ledger: dict[str, Any]) -> None:
        if not _freq_cache_enabled():
            return
        rows = sorted(
            (ledger.get("query_index") or {}).values(),
            key=lambda row: int(row.get("n_hits") or 0),
            reverse=True,
        )[:_FREQ_TOP_N]
        batch: list[tuple[str, Any, Optional[int]]] = []
        for row in rows:
            if isinstance(row, dict):
                digest = str(row.get("hash") or "").strip()
                if digest:
                    batch.append((keys.frequent(digest), row, _FREQ_TTL))
        if rows:
            batch.append((keys.FREQ_TOP, rows, _HOT_TTL))
        self._set_json_many(batch)

    def observe_run(self, record: Any) -> None:
        method_id = getattr(record, "method_id", None) or "identity"
        metrics = getattr(record, "metrics", None)
        payload = {
            "method_id": method_id,
            "metrics": metrics.as_dict() if metrics is not None and hasattr(metrics, "as_dict") else {},
        }
        self._set_json(keys.tech_last(method_id), payload, _HOT_TTL)

    def overview(self, state: dict[str, Any]) -> dict[str, Any]:
        ledger = ensure_ledger(state)
        insights = self.insights(state)
        return {
            "backend": self.backend_name(),
            "alive": self.ping(),
            "revision": int(ledger.get("revision") or 0),
            "cache": self.cache_status(),
            "compare": {
                "n_runs": len(ledger.get("compare_runs") or []),
                "n_choices": len(ledger.get("compare_choices") or []),
                "n_pending_blind": len(ledger.get("pending_blind") or {}),
                "runs": list(ledger.get("compare_runs") or [])[-20:],
                "choices": list(ledger.get("compare_choices") or [])[-20:],
            },
            "techniques": {
                "assignments": ledger.get("technique_assignments") or {},
                "ledger": ledger.get("technique_ledger") or {},
            },
            "quotas": list((ledger.get("client_quotas") or {}).values()),
            "frequent": self.hot_frequent(state, limit=20),
            "insights": insights,
        }

    def insights(self, state: dict[str, Any]) -> dict[str, Any]:
        rev = revision_of(state)
        key = keys.insights(rev)
        cached = self._get_json(key)
        if isinstance(cached, dict) and cached:
            self._hit()
            return self._with_cache_stats(cached)
        self._miss()
        payload = self._with_cache_stats(build_insights(state))
        payload["backend"] = self.backend_name()
        self._set_json(key, payload, _HOT_TTL)
        return payload

    def quota_of(self, state: dict[str, Any], participant_id: str) -> dict[str, Any]:
        cached = self._get_json(keys.quota(participant_id))
        if isinstance(cached, dict) and cached:
            self._hit()
            return cached
        self._miss()
        from prototipo.data.ledger import client_quota

        return client_quota(state, participant_id)

    def _hit(self) -> None:
        self.cache.incr(keys.CACHE_HITS)

    def _miss(self) -> None:
        self.cache.incr(keys.CACHE_MISSES)

    def _cache_counters(self) -> tuple[int, int]:
        hits = int(self.cache.get(keys.CACHE_HITS) or 0)
        misses = int(self.cache.get(keys.CACHE_MISSES) or 0)
        return hits, misses

    def _with_cache_stats(self, payload: dict[str, Any]) -> dict[str, Any]:
        hits, misses = self._cache_counters()
        total = hits + misses
        out = dict(payload)
        out["cache_hits"] = hits
        out["cache_misses"] = misses
        out["cache_hit_rate"] = round(hits / total, 4) if total else None
        out["backend"] = self.backend_name()
        return out

    def _get_json(self, key: str) -> Any:
        raw = self.cache.get(key)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    def _set_json(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        self.cache.set(key, json.dumps(value, ensure_ascii=False, separators=(",", ":")), ttl)

    def _set_json_many(self, items: list[tuple[str, Any, Optional[int]]]) -> None:
        if not items:
            return
        encoded = [
            (key, json.dumps(value, ensure_ascii=False, separators=(",", ":")), ttl)
            for key, value, ttl in items
        ]
        setter = getattr(self.cache, "set_many", None)
        if callable(setter):
            setter(encoded)
            return
        for key, raw, ttl in encoded:
            self.cache.set(key, raw, ttl)


def data_agent() -> DataManagerAgent:
    global _agent
    if _agent is None:
        _agent = DataManagerAgent()
    return _agent


def reset_data_agent(cache: Optional[CachePort] = None) -> DataManagerAgent:
    global _agent
    if cache is None:
        reset_cache("")
        _agent = DataManagerAgent()
    else:
        _agent = DataManagerAgent(cache)
    return _agent


def notify_durable_write(state: dict[str, Any]) -> None:
    try:
        data_agent().hydrate_from_state(state)
    except Exception:
        _LOG.exception("data-gestor: no se pudo hidratar el cache tras un write")


def bootstrap_cache_from_store(state: dict[str, Any]) -> None:
    """Hidrata Redis/memoria al arrancar el LabStore (no solo tras mutate)."""
    notify_durable_write(state)
