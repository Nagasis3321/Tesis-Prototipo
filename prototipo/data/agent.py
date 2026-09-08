"""Agente gestor de datos: rutea, cachea y deriva información del laboratorio.

Capas:
- durable: `data_ledger` dentro del JSON del lab (sobrevive reinicios)
- caliente: Redis (o memoria) para stats, mapas ciegos, cupos y respuestas repetidas
"""

from __future__ import annotations

import json
import logging
import os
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
_S4_TTL = 1800
_BLIND_TTL = 86400
_agent: Optional["DataManagerAgent"] = None

Compute = Callable[[], dict[str, Any]]


def _answer_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_ANSWER_CACHE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _s4_cache_enabled() -> bool:
    raw = os.environ.get("TESIS_S4_CACHE", "1").strip().lower()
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

    def alloc_conversation_id(self) -> int:
        current = self.cache.get(keys.CONV_SEQ)
        if current is None:
            self.cache.set(keys.CONV_SEQ, "1000")
            return 1000
        return int(self.cache.incr(keys.CONV_SEQ))

    def put_blind(
        self,
        conversation_id: Any,
        blind: dict[str, str],
        meta: dict[str, Any],
    ) -> None:
        cid = str(conversation_id or "anon")
        self._set_json(keys.compare_blind(cid), blind, _BLIND_TTL)
        self._set_json(keys.compare_meta(cid), meta, _BLIND_TTL)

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
            return cached
        if state is not None:
            pending = get_pending_blind(state, cid)
            return dict(pending) if pending else {}
        return {}

    def remember_rating(self, conversation_id: Any, rating: float, comment: str = "") -> int:
        key = f"tesis:rating:{conversation_id or 'anon'}"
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

    def hydrate_from_state(self, state: dict[str, Any]) -> None:
        ledger = ensure_ledger(state)
        for cid, row in (ledger.get("pending_blind") or {}).items():
            if not isinstance(row, dict):
                continue
            blind = row.get("blind") or {}
            if isinstance(blind, dict) and blind:
                self.put_blind(cid, {str(k): str(v) for k, v in blind.items()}, row)
        for pid, quota in (ledger.get("client_quotas") or {}).items():
            if isinstance(quota, dict):
                self._set_json(keys.quota(str(pid)), quota, _BLIND_TTL)
        for pid, assigned in (ledger.get("technique_assignments") or {}).items():
            if isinstance(assigned, dict):
                self._set_json(keys.tech_assign(str(pid)), assigned, _BLIND_TTL)
        seq = int(ledger.get("conversation_seq") or 1000)
        current = self.cache.get(keys.CONV_SEQ)
        if current is None:
            self.cache.set(keys.CONV_SEQ, str(seq))

    def observe_run(self, record: Any) -> None:
        method_id = getattr(record, "method_id", None) or "identity"
        metrics = getattr(record, "metrics", None)
        payload = {
            "method_id": method_id,
            "metrics": metrics.as_dict() if metrics is not None and hasattr(metrics, "as_dict") else {},
        }
        self._set_json(f"{keys.TECH_LEDGER}:last:{method_id}", payload, _HOT_TTL)

    def overview(self, state: dict[str, Any]) -> dict[str, Any]:
        ledger = ensure_ledger(state)
        insights = self.insights(state)
        return {
            "backend": self.backend_name(),
            "alive": self.ping(),
            "revision": int(ledger.get("revision") or 0),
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
            "frequent": sorted(
                (ledger.get("query_index") or {}).values(),
                key=lambda row: int(row.get("n_hits") or 0),
                reverse=True,
            )[:20],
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
            return cached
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
