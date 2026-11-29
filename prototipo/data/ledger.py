"""Ledger en memoria durante un mutate: el durable son las tablas SQL.

El LabStore carga/guarda este dict desde PostgreSQL (VPS) o SQLite (tests).
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any, Optional

from prototipo.data.ids import durable_id
from prototipo.data.ragas_metrics import build_metrics_json, pick_ragas
from prototipo.data.s5_metrics import pick_metrics

_WS = re.compile(r"\s+")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def empty_ledger() -> dict[str, Any]:
    return {
        "revision": 0,
        "compare_runs": [],
        "compare_choices": [],
        "technique_assignments": {},
        "technique_ledger": {},
        "client_quotas": {},
        "query_index": {},
        "pending_blind": {},
        "conversation_seq": 1000,
        "cache_stats": {"hits": 0, "misses": 0},
    }


def ensure_ledger(state: dict[str, Any]) -> dict[str, Any]:
    ledger = state.get("data_ledger")
    if not isinstance(ledger, dict):
        ledger = empty_ledger()
        state["data_ledger"] = ledger
        return ledger
    base = empty_ledger()
    for key, default in base.items():
        if key not in ledger or ledger[key] is None:
            ledger[key] = default
    return ledger


def bump_revision(state: dict[str, Any]) -> int:
    ledger = ensure_ledger(state)
    ledger["revision"] = int(ledger.get("revision") or 0) + 1
    return int(ledger["revision"])


def revision_of(state: dict[str, Any]) -> int:
    ledger = state.get("data_ledger") or {}
    return int(ledger.get("revision") or 0)


def normalize_query(text: str) -> str:
    return _WS.sub(" ", (text or "").strip().lower())


def query_hash(text: str) -> str:
    norm = normalize_query(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def _blank_quota(participant_id: str) -> dict[str, Any]:
    return {
        "participant_id": participant_id,
        "n_responses": 0,
        "n_compare_runs": 0,
        "n_choices": 0,
        "n_likert": 0,
        "gold_done": 0,
        "gold_total": 0,
        "quota_compare": 0,
        "remaining_gold": 0,
        "remaining_compare": 0,
        "updated_at": now_iso(),
    }


def _tech_row(method_id: str) -> dict[str, Any]:
    return {
        "method_id": method_id,
        "n_assigned": 0,
        "n_shown": 0,
        "n_selected": 0,
        "n_responses": 0,
    }


def client_quota(state: dict[str, Any], participant_id: str) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    quotas = ledger.setdefault("client_quotas", {})
    row = quotas.get(participant_id)
    if not isinstance(row, dict):
        row = _blank_quota(participant_id)
        quotas[participant_id] = row
    proto = state.get("protocol") or {}
    person = _person(state, participant_id)
    assigned = (person or {}).get("assigned") or {}
    gold_ids = assigned.get("gold_query_ids") or []
    gold_done = int(assigned.get("current_query_index") or 0)
    gold_total = len(gold_ids) or int(proto.get("gold_per_session") or 0)
    quota_compare = int(proto.get("quota_compare") or 0)
    row["gold_done"] = gold_done
    row["gold_total"] = gold_total
    row["quota_compare"] = quota_compare
    row["remaining_gold"] = max(0, gold_total - gold_done)
    row["remaining_compare"] = max(0, quota_compare - int(row.get("n_choices") or 0))
    return row


def _person(state: dict[str, Any], participant_id: str) -> Optional[dict[str, Any]]:
    for person in state.get("participants") or []:
        if person.get("id") == participant_id:
            return person
    return None


def bump_quota(
    state: dict[str, Any],
    participant_id: str,
    *,
    responses: int = 0,
    compare_runs: int = 0,
    choices: int = 0,
    likert: int = 0,
) -> dict[str, Any]:
    row = client_quota(state, participant_id)
    row["n_responses"] = int(row.get("n_responses") or 0) + responses
    row["n_compare_runs"] = int(row.get("n_compare_runs") or 0) + compare_runs
    row["n_choices"] = int(row.get("n_choices") or 0) + choices
    row["n_likert"] = int(row.get("n_likert") or 0) + likert
    row["updated_at"] = now_iso()
    return client_quota(state, participant_id)


def hit_query(
    state: dict[str, Any],
    text: str,
    *,
    technique_id: Optional[str] = None,
    compare: bool = False,
    count_hit: bool = True,
) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    digest = query_hash(text)
    index = ledger.setdefault("query_index", {})
    row = index.get(digest)
    if not isinstance(row, dict):
        row = {
            "hash": digest,
            "text": normalize_query(text)[:240],
            "n_hits": 0,
            "n_compare": 0,
            "by_technique": {},
            "last_at": now_iso(),
        }
        index[digest] = row
    if count_hit:
        row["n_hits"] = int(row.get("n_hits") or 0) + 1
    if compare:
        row["n_compare"] = int(row.get("n_compare") or 0) + 1
    if technique_id:
        by_tech = row.setdefault("by_technique", {})
        by_tech[technique_id] = int(by_tech.get(technique_id) or 0) + 1
    row["last_at"] = now_iso()
    if text and not row.get("text"):
        row["text"] = normalize_query(text)[:240]
    return row


def touch_technique(state: dict[str, Any], method_id: str, **delta: int) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    table = ledger.setdefault("technique_ledger", {})
    row = table.get(method_id)
    if not isinstance(row, dict):
        row = _tech_row(method_id)
        table[method_id] = row
    for field, amount in delta.items():
        if field in row:
            row[field] = max(0, int(row.get(field) or 0) + int(amount))
    return row


def assign_techniques(
    state: dict[str, Any],
    participant_id: str,
    method_ids: list[str],
    *,
    seed: str = "",
) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    previous = (ledger.get("technique_assignments") or {}).get(participant_id) or {}
    for method_id in previous.get("method_ids") or []:
        touch_technique(state, str(method_id), n_assigned=-1)
    payload = {
        "participant_id": participant_id,
        "method_ids": list(method_ids),
        "seed": seed,
        "at": now_iso(),
    }
    ledger.setdefault("technique_assignments", {})[participant_id] = payload
    for method_id in method_ids:
        touch_technique(state, method_id, n_assigned=1)
    client_quota(state, participant_id)
    return payload


def put_pending_blind(
    state: dict[str, Any],
    conversation_id: str,
    *,
    blind: dict[str, str],
    question: str,
    retrieved: int,
    answers: dict[str, Any],
    participant_id: Optional[str] = None,
) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    payload = {
        "conversation_id": conversation_id,
        "blind": dict(blind),
        "question": question,
        "retrieved": retrieved,
        "answers": answers,
        "participant_id": participant_id,
        "at": now_iso(),
    }
    ledger.setdefault("pending_blind", {})[str(conversation_id)] = payload
    return payload


def get_pending_blind(state: dict[str, Any], conversation_id: str) -> Optional[dict[str, Any]]:
    ledger = ensure_ledger(state)
    row = (ledger.get("pending_blind") or {}).get(str(conversation_id))
    return dict(row) if isinstance(row, dict) else None


def record_compare_run(
    state: dict[str, Any],
    *,
    conversation_id: Optional[int],
    participant_id: Optional[str],
    question: str,
    retrieved: int,
    runs: list[dict[str, Any]],
    kb_fingerprint: Optional[str] = None,
    s4_fallback: bool = False,
    labels: Optional[list[str]] = None,
) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    stamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    cid = str(conversation_id or f"anon-{stamp}")
    tags = labels or []
    arms: list[dict[str, Any]] = []
    if question:
        hit_query(state, question, compare=True)
    for index, run in enumerate(runs):
        method_id = str(run.get("technique_id") or run.get("method_id") or "identity")
        label = tags[index] if index < len(tags) else chr(65 + index)
        arm = {
            "label": label,
            "technique_id": method_id,
            "answer": str(run.get("answer") or ""),
            "tokens_in": run.get("tokens_in"),
            "tokens_out": run.get("tokens_out"),
            "latency_ms": int(run.get("latency_ms") or 0),
            **pick_metrics(run),
        }
        if run.get("compressed_context"):
            arm["compressed_context"] = str(run.get("compressed_context") or "")
        ragas = pick_ragas(run)
        if ragas is not None:
            arm["ragas"] = ragas
        metrics_json = build_metrics_json(run)
        if metrics_json:
            arm["metrics_json"] = metrics_json
        arms.append(arm)
        touch_technique(state, method_id, n_shown=1, n_responses=1)
        if question:
            hit_query(state, question, technique_id=method_id, count_hit=False)
    row = {
        "id": durable_id("CR", participant_id or "anon"),
        "conversation_id": cid,
        "participant_id": participant_id,
        "query": question,
        "query_hash": query_hash(question) if question else "",
        "retrieved": retrieved,
        "kb_fingerprint": kb_fingerprint,
        "s4_fallback": bool(s4_fallback),
        "arms": arms,
        "choice": None,
        "winner_id": None,
        "at": now_iso(),
    }
    ledger.setdefault("compare_runs", []).append(row)
    if participant_id:
        bump_quota(state, participant_id, responses=len(arms), compare_runs=1)
    return row


def record_compare_choice(
    state: dict[str, Any],
    *,
    conversation_id: Optional[int],
    choice: str,
    winner_id: str,
    participant_id: Optional[str] = None,
    replace_existing: bool = False,
) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    cid = str(conversation_id or "anon")
    stamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    run_id = None
    old_winner = None
    runs = ledger.get("compare_runs") or []
    for index in range(len(runs) - 1, -1, -1):
        row = runs[index]
        if str(row.get("conversation_id")) != cid:
            continue
        if participant_id and row.get("participant_id") and row.get("participant_id") != participant_id:
            continue
        old_winner = row.get("winner_id")
        row["choice"] = choice
        row["winner_id"] = winner_id
        run_id = row.get("id")
        break
    payload = {
        "id": f"CC-{stamp}",
        "conversation_id": cid,
        "participant_id": participant_id,
        "choice": choice,
        "winner_id": winner_id,
        "run_id": run_id,
        "at": now_iso(),
    }
    ledger.setdefault("compare_choices", []).append(payload)
    # Keep pending_blind so the tester can reopen A/B/C and change the pick.
    if replace_existing:
        if old_winner and str(old_winner) != str(winner_id or ""):
            touch_technique(state, str(old_winner), n_selected=-1)
            if winner_id:
                touch_technique(state, winner_id, n_selected=1)
        return payload
    if winner_id:
        touch_technique(state, winner_id, n_selected=1)
    if participant_id:
        bump_quota(state, participant_id, choices=1)
    return payload


def record_chat_hit(
    state: dict[str, Any],
    *,
    participant_id: Optional[str],
    question: str,
    method_id: str,
) -> None:
    if question:
        hit_query(state, question, technique_id=method_id)
    if method_id:
        touch_technique(state, method_id, n_responses=1)
    if participant_id:
        bump_quota(state, participant_id, responses=1)


def record_likert_hit(state: dict[str, Any], participant_id: str) -> None:
    bump_quota(state, participant_id, likert=1)
