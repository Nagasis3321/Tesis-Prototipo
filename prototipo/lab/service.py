"""Reglas de negocio del laboratorio de campo.

El chat es el instrumento. Acá vive el log: consentimiento, muestra, trazas, corte.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Optional

from prototipo.data.agent import data_agent
from prototipo.data.ids import durable_id
from prototipo.data.ledger import (
    assign_techniques,
    put_pending_blind,
    record_chat_hit,
    record_compare_choice,
    record_compare_run,
    record_likert_hit,
)
from prototipo.lab.export import (
    codebook_csv,
    csv_methods,
    csv_traces,
    dataset_json,
    latex_table,
    manifest,
    sha256_hex,
)
from prototipo.lab.seed import CANONICAL_COMPARE, GOLD, demo_state
from prototipo.lab.stats import alerts, method_stats, totals, user_stats, valid_traces
from prototipo.lab.store import LabStore, get_store


class LabError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _hash(text: str) -> int:
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _pick_gold(gold: list[dict[str, Any]], n: int, seed: str) -> list[str]:
    copy = list(gold)
    h = _hash(seed)
    for i in range(len(copy) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        copy[i], copy[j] = copy[j], copy[i]
    return [item["id"] for item in copy[:n]]


def _shuffle(items: list[str], seed: str) -> list[str]:
    copy = list(items)
    h = _hash(seed)
    for i in range(len(copy) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        copy[i], copy[j] = copy[j], copy[i]
    return copy


def _canonical_methods(seed: str) -> list[str]:
    return _shuffle(list(CANONICAL_COMPARE), seed)


def _normalize_likert(scores: dict[str, Any]) -> dict[str, int]:
    utilidad = int(scores.get("utilidad") or 0)
    completitud = int(scores.get("completitud") or 0)
    if not 1 <= utilidad <= 5 or not 1 <= completitud <= 5:
        raise LabError("Utilidad y completitud van de 1 a 5.")
    overall = int(scores.get("overall") or 0)
    if not 1 <= overall <= 5:
        overall = int(round((utilidad + completitud) / 2))
        overall = min(5, max(1, overall))
    claridad = int(scores.get("claridad") or 0)
    confianza = int(scores.get("confianza") or 0)
    if not 1 <= claridad <= 5:
        claridad = overall
    if not 1 <= confianza <= 5:
        confianza = overall
    return {
        "utilidad": utilidad,
        "claridad": claridad,
        "completitud": completitud,
        "confianza": confianza,
        "overall": overall,
    }


def normalize_email(raw: str) -> str:
    return (raw or "").strip().lower()


def normalize_dni(raw: str) -> str:
    return "".join(ch for ch in (raw or "") if ch.isdigit())


def _blank_person(pid: str, code: str) -> dict[str, Any]:
    return {
        "id": pid,
        "code": code,
        "status": "invited",
        "exclude_reason": None,
        "consent_at": None,
        "protocol_version": None,
        "first_name": "",
        "last_name": "",
        "email": "",
        "dni": "",
        "profile": None,
        "assigned": None,
        "created_at": now_iso(),
    }


def _find_by_email(people: list[dict[str, Any]], email: str) -> Optional[dict[str, Any]]:
    if not email:
        return None
    for person in people:
        if normalize_email(str(person.get("email") or "")) == email:
            return person
    return None


def _profile_value(
    incoming: dict[str, Any],
    snake: str,
    camel: str,
    previous: dict[str, Any],
    default: str,
) -> str:
    if snake in incoming or camel in incoming:
        raw = incoming.get(snake)
        if raw is None:
            raw = incoming.get(camel)
        text = str(raw or "").strip()
        if text:
            return text
    prior = str((previous or {}).get(snake) or "").strip()
    return prior or default


def _find_by_dni(people: list[dict[str, Any]], dni: str) -> Optional[dict[str, Any]]:
    if not dni:
        return None
    for person in people:
        if normalize_dni(str(person.get("dni") or "")) == dni:
            return person
    return None


class LabService:
    def __init__(self, store: Optional[LabStore] = None) -> None:
        self.store = store or get_store()

    def bundle(self) -> dict[str, Any]:
        snap = self.store.snapshot()
        return data_agent().hot_payload(
            snap, lambda: self._payload(snap, include_alerts=True)
        )

    def session_bundle(self, participant_id: Optional[str] = None) -> dict[str, Any]:
        full = self.store.snapshot()
        pid = participant_id if participant_id is not None else (full.get("current_id") or "")
        pid = str(pid or "")

        def compute() -> dict[str, Any]:
            scoped = self._scope_state(full, pid)
            payload = self._payload(full, include_alerts=False)
            payload["state"] = scoped
            payload["users"] = []
            payload["quota"] = data_agent().quota_of(full, pid) if pid else None
            return payload

        return data_agent().hot_session(full, pid, compute)

    def _payload(self, state: dict[str, Any], *, include_alerts: bool) -> dict[str, Any]:
        return {
            "state": state,
            "totals": totals(state),
            "methods": method_stats(state),
            "users": user_stats(state),
            "alerts": alerts(state) if include_alerts else [],
        }

    def _scope_state(self, state: dict[str, Any], pid: str) -> dict[str, Any]:
        people = [p for p in (state.get("participants") or []) if pid and p.get("id") == pid]
        traces = [t for t in (state.get("traces") or []) if pid and t.get("participant_id") == pid]
        feedback = [f for f in (state.get("feedback") or []) if pid and f.get("participant_id") == pid]
        out = dict(state)
        out["participants"] = people
        out["traces"] = traces
        out["feedback"] = feedback
        out["snapshots"] = []
        out.pop("snapshot_payloads", None)
        out["current_id"] = pid if people else ""
        if not people:
            out["last_turn"] = None
        return out

    def current(self, state: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
        snap = state or self.store.snapshot()
        cid = snap.get("current_id")
        people = snap.get("participants") or []
        for person in people:
            if person.get("id") == cid:
                return person
        return people[0] if people else None

    def accept_consent(self, participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            person["consent_at"] = now_iso()
            person["protocol_version"] = state["protocol"]["version"]
            if person.get("status") == "invited":
                person["status"] = "in_progress"
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def save_profile(self, profile: dict[str, Any], participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            given = (
                profile.get("first_name")
                or profile.get("firstName")
                or person.get("first_name")
                or ""
            ).strip()
            family = (
                profile.get("last_name")
                or profile.get("lastName")
                or person.get("last_name")
                or ""
            ).strip()
            raw_dni = profile.get("dni")
            if not str(raw_dni or "").strip():
                raw_dni = person.get("dni")
            dni_n = normalize_dni(str(raw_dni or ""))
            if not given or not dni_n:
                raise LabError("Hacen falta nombre y DNI.", 400)
            other = _find_by_dni(state.get("participants") or [], dni_n)
            if other is not None and other.get("id") != person.get("id"):
                raise LabError("Ese DNI ya está asociado a otro registro.", 409)
            person["first_name"] = given
            if family:
                person["last_name"] = family
            person["dni"] = dni_n
            previous = person.get("profile") or {}
            person["profile"] = {
                "age_range": _profile_value(
                    profile, "age_range", "ageRange", previous, "18-24"
                ),
                "role": _profile_value(profile, "role", "role", previous, "Estudiante"),
                "scope": _profile_value(profile, "scope", "scope", previous, ""),
                "study_link": _profile_value(
                    profile, "study_link", "studyLink", previous, ""
                ),
                "tramite_experience": _profile_value(
                    profile,
                    "tramite_experience",
                    "tramiteExperience",
                    previous,
                    "Media",
                ),
                "chatbot_experience": _profile_value(
                    profile,
                    "chatbot_experience",
                    "chatbotExperience",
                    previous,
                    "Media",
                ),
                "device": _profile_value(profile, "device", "device", previous, "Notebook"),
            }
            if person.get("status") == "invited":
                person["status"] = "in_progress"
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def assign_block(self, participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            protocol_cfg = state["protocol"]
            n_gold = int(protocol_cfg.get("gold_per_session") or 3)
            gold_ids = _pick_gold(
                state["gold"] or GOLD,
                n_gold,
                f"{protocol_cfg.get('seed')}-{person['id']}",
            )
            methods = _canonical_methods(f"{protocol_cfg.get('seed')}-{person['id']}")
            person["assigned"] = {
                "seed": f"{protocol_cfg.get('seed')}-{person['id']}",
                "protocol": "compare",
                "gold_query_ids": gold_ids,
                "method_ids": methods,
                "current_query_index": 0,
            }
            assign_techniques(
                state,
                person["id"],
                methods,
                seed=str(person["assigned"]["seed"]),
            )
            person["status"] = "in_progress"
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def set_current(self, participant_id: str) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            self._require(state, participant_id)
            state["current_id"] = participant_id
            return state

        self.store.mutate(mut)
        return self.bundle()

    def exclude(self, participant_id: str, reason: str) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            person["status"] = "excluded"
            person["exclude_reason"] = (reason or "").strip() or "Sin motivo"
            return state

        self.store.mutate(mut)
        return self.bundle()

    def invite(self) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            n = len(state["participants"]) + 1
            pid = f"P-{1000 + n}"
            code = f"T-{(1000 + n):X}"
            state["participants"].append(_blank_person(pid, code))
            state["current_id"] = pid
            return state

        self.store.mutate(mut)
        return self.bundle()

    def identify(
        self,
        *,
        email: str,
        dni: str,
        first_name: str = "",
        last_name: str = "",
        create: bool = False,
    ) -> dict[str, Any]:
        email_n = normalize_email(email)
        dni_n = normalize_dni(dni)
        if not email_n or not dni_n:
            raise LabError("Hacen falta correo y DNI.", 400)
        given = (first_name or "").strip()
        family = (last_name or "").strip()
        if create and (not given or not family):
            raise LabError("Para registrarte hacen falta nombre y apellido.", 400)

        found = False
        created = False

        def mut(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal found, created
            people = state.setdefault("participants", [])
            by_email = _find_by_email(people, email_n)
            by_dni = _find_by_dni(people, dni_n)
            person: Optional[dict[str, Any]] = None

            if create:
                if by_email and by_dni and by_email.get("id") != by_dni.get("id"):
                    raise LabError(
                        "El correo y el DNI ya están asociados a registros distintos.",
                        409,
                    )
                person = by_email or by_dni
                if person is not None:
                    found = True
                else:
                    n = len(people) + 1
                    pid = f"P-{1000 + n}"
                    person = _blank_person(pid, f"T-{(1000 + n):X}")
                    person["first_name"] = given
                    person["last_name"] = family
                    person["email"] = email_n
                    person["dni"] = dni_n
                    people.append(person)
                    created = True
            elif (
                by_email is not None
                and by_dni is not None
                and by_email.get("id") == by_dni.get("id")
            ):
                person = by_email
                found = True
            else:
                return state

            if person.get("status") == "excluded":
                raise LabError("Ese registro está excluido del corte.", 403)
            if given and not (person.get("first_name") or "").strip():
                person["first_name"] = given
            if family and not (person.get("last_name") or "").strip():
                person["last_name"] = family
            if email_n and not normalize_email(str(person.get("email") or "")):
                person["email"] = email_n
            if dni_n and not normalize_dni(str(person.get("dni") or "")):
                person["dni"] = dni_n
            person["consent_at"] = person.get("consent_at") or now_iso()
            person["protocol_version"] = state["protocol"]["version"]
            if person.get("status") == "invited":
                person["status"] = "in_progress"
            state["current_id"] = person["id"]
            return state

        self.store.mutate(mut)
        pid = ""
        if found or created:
            pid = str((self.store.snapshot().get("current_id") or ""))
        payload = self.session_bundle(pid)
        payload["found"] = found
        payload["created"] = created
        return payload

    def save_protocol(self, patch: dict[str, Any]) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            if state["protocol"].get("frozen"):
                raise LabError("El protocolo está congelado.", 409)
            proto = state["protocol"]
            mapping = {
                "version": "version",
                "n_target": "n_target",
                "nTarget": "n_target",
                "quota_likert": "quota_likert",
                "quotaLikert": "quota_likert",
                "quota_compare": "quota_compare",
                "quotaCompare": "quota_compare",
                "gold_per_session": "gold_per_session",
                "goldPerSession": "gold_per_session",
                "inclusion": "inclusion",
                "exclusion": "exclusion",
                "seed": "seed",
            }
            for src, dest in mapping.items():
                if src in patch and patch[src] is not None:
                    proto[dest] = patch[src]
            return state

        try:
            self.store.mutate(mut)
        except LabError:
            raise
        return self.bundle()

    def freeze_protocol(self) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            state["protocol"]["frozen"] = True
            return state

        self.store.mutate(mut)
        return self.bundle()

    def add_gold(self, body: dict[str, Any]) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            n = len(state["gold"]) + 1
            prompt = (body.get("prompt") or "").strip()
            if not prompt:
                raise LabError("Hace falta la consulta gold.")
            state["gold"].append(
                {
                    "id": f"G{n:02d}",
                    "category": (body.get("category") or "General").strip(),
                    "difficulty": body.get("difficulty") or "media",
                    "prompt": prompt,
                    "expected_hint": (body.get("expected_hint") or body.get("expectedHint") or "").strip(),
                }
            )
            return state

        self.store.mutate(mut)
        return self.bundle()

    def record_from_chat(
        self,
        *,
        participant_id: Optional[str],
        question: str,
        answer: str,
        method_id: str,
        conversation_id: Optional[int],
        retrieved: int,
        tokens_in: Optional[int],
        tokens_out: Optional[int],
        latency_ms: int,
        kb_fingerprint: Optional[str] = None,
        s4_fallback: bool = False,
        metrics: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        if not participant_id:
            return self.session_bundle("")

        def mut(state: dict[str, Any]) -> dict[str, Any]:
            try:
                person = self._require(state, participant_id)
            except LabError:
                return state
            if not person.get("consent_at"):
                return state
            proto = state["protocol"]
            gold_id, gold_prompt = self._current_gold(person, state)
            from prototipo.http.request_context import set_participant
            from prototipo.data.s5_metrics import apply_to_mapping

            set_participant(person["id"])
            row = {
                "id": durable_id("TR", person["id"]),
                "session_id": f"S-{person['id']}",
                "participant_id": person["id"],
                "query_id": gold_id,
                "query": question or gold_prompt or "",
                "answer": answer,
                "method_id": method_id or "identity",
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "latency_ms": latency_ms,
                "retrieved": retrieved,
                "kb_fingerprint": kb_fingerprint or proto.get("kb_fingerprint"),
                "api_version": proto.get("api_version") or "v1",
                "eval_kind": None,
                "likert": None,
                "compare_choice": None,
                "compare_winner_id": None,
                "justification": "",
                "s4_fallback": bool(s4_fallback),
                "at": now_iso(),
            }
            apply_to_mapping(row, metrics)
            state["traces"].append(row)
            record_chat_hit(
                state,
                participant_id=person["id"],
                question=row["query"],
                method_id=row["method_id"],
            )
            state["last_turn"] = {
                "question": row["query"],
                "answer": answer,
                "method_id": row["method_id"],
                "conversation_id": conversation_id,
                "retrieved": retrieved,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "latency_ms": latency_ms,
            }
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def record_compare_runs(
        self,
        *,
        participant_id: Optional[str],
        question: str,
        conversation_id: Optional[int],
        retrieved: int,
        runs: list[dict[str, Any]],
        kb_fingerprint: Optional[str] = None,
        s4_fallback: bool = False,
        labels: Optional[list[str]] = None,
        blind: Optional[dict[str, str]] = None,
    ) -> dict[str, Any]:
        if not participant_id or not runs:
            return self.session_bundle(participant_id or "")

        def mut(state: dict[str, Any]) -> dict[str, Any]:
            try:
                person = self._require(state, participant_id)
            except LabError:
                return state
            if not person.get("consent_at"):
                return state
            proto = state["protocol"]
            gold_id, gold_prompt = self._current_gold(person, state)
            from prototipo.http.request_context import set_participant

            set_participant(person["id"])
            stamp = int(datetime.now(timezone.utc).timestamp() * 1000)
            last_turn = None
            for index, run in enumerate(runs):
                method_id = str(run.get("technique_id") or run.get("method_id") or "identity")
                latency_ms = int(run.get("latency_ms") or 0)
                row = {
                    "id": durable_id("TR", person["id"], index),
                    "session_id": f"S-{person['id']}",
                    "participant_id": person["id"],
                    "query_id": gold_id,
                    "query": question or gold_prompt or "",
                    "answer": str(run.get("answer") or ""),
                    "method_id": method_id,
                    "tokens_in": run.get("tokens_in"),
                    "tokens_out": run.get("tokens_out"),
                    "latency_ms": latency_ms,
                    "retrieve_ms": run.get("retrieve_ms"),
                    "reduce_ms": run.get("reduce_ms"),
                    "reduce_done_from_t0_ms": run.get("reduce_done_from_t0_ms"),
                    "llm_send_from_t0_ms": run.get("llm_send_from_t0_ms"),
                    "llm_ms": run.get("llm_ms"),
                    "answer_from_t0_ms": run.get("answer_from_t0_ms") or latency_ms,
                    "tokens_received": run.get("tokens_received"),
                    "tokens_reduced_to": run.get("tokens_reduced_to"),
                    "tokens_cut": run.get("tokens_cut"),
                    "processing_speed_tok_s": run.get("processing_speed_tok_s"),
                    "cost_claude_usd": run.get("cost_claude_usd"),
                    "cost_groq_usd": run.get("cost_groq_usd"),
                    "retrieved": retrieved,
                    "kb_fingerprint": kb_fingerprint or proto.get("kb_fingerprint"),
                    "api_version": proto.get("api_version") or "v1",
                    "eval_kind": None,
                    "likert": None,
                    "compare_choice": None,
                    "compare_winner_id": None,
                    "justification": "",
                    "s4_fallback": bool(s4_fallback),
                    "at": now_iso(),
                }
                state["traces"].append(row)
                last_turn = {
                    "question": row["query"],
                    "answer": row["answer"],
                    "method_id": method_id,
                    "conversation_id": conversation_id,
                    "retrieved": retrieved,
                    "tokens_in": row["tokens_in"],
                    "tokens_out": row["tokens_out"],
                    "latency_ms": latency_ms,
                }
            if last_turn:
                state["last_turn"] = last_turn
            record_compare_run(
                state,
                conversation_id=conversation_id,
                participant_id=person["id"],
                question=question or gold_prompt or "",
                retrieved=retrieved,
                runs=runs,
                kb_fingerprint=kb_fingerprint or proto.get("kb_fingerprint"),
                s4_fallback=bool(s4_fallback),
                labels=labels,
            )
            if blind:
                answers_meta = {
                    (labels or ["A", "B", "C"])[index] if labels and index < len(labels) else chr(65 + index): run
                    for index, run in enumerate(runs)
                }
                put_pending_blind(
                    state,
                    str(conversation_id or ""),
                    blind=blind,
                    question=question or gold_prompt or "",
                    retrieved=retrieved,
                    answers=answers_meta,
                    participant_id=person["id"],
                )
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def save_likert(self, scores: dict[str, Any], participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            likert = _normalize_likert(scores)

            def attach(row: dict[str, Any]) -> dict[str, Any]:
                kind = "compare" if row.get("compare_choice") or row.get("eval_kind") == "compare" else "likert"
                return {**row, "eval_kind": kind, "likert": likert}

            patched = self._patch_unrated_trace(state, person["id"], attach)
            if not patched:
                turn = state.get("last_turn") or {}
                gold_id, gold_prompt = self._current_gold(person, state)
                proto = state["protocol"]
                state["traces"].append(
                    {
                        "id": durable_id("TR", person["id"]),
                        "session_id": f"S-{person['id']}",
                        "participant_id": person["id"],
                        "query_id": gold_id,
                        "query": turn.get("question") or gold_prompt or "",
                        "answer": turn.get("answer") or "",
                        "method_id": turn.get("method_id") or (person.get("assigned") or {}).get("method_ids", ["identity"])[0],
                        "tokens_in": turn.get("tokens_in"),
                        "tokens_out": turn.get("tokens_out"),
                        "latency_ms": turn.get("latency_ms") or 0,
                        "retrieved": turn.get("retrieved") or 0,
                        "kb_fingerprint": proto.get("kb_fingerprint"),
                        "api_version": proto.get("api_version"),
                        "eval_kind": "likert",
                        "likert": likert,
                        "compare_choice": None,
                        "compare_winner_id": None,
                        "justification": "",
                        "s4_fallback": False,
                        "at": now_iso(),
                    }
                )
            self._bump_gold(person)
            record_likert_hit(state, person["id"])
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def save_compare(
        self,
        choice: str,
        winner_id: str,
        method_id: str,
        participant_id: Optional[str] = None,
        justification: str = "",
        conversation_id: Optional[int] = None,
    ) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)

            def patch(row: dict[str, Any]) -> dict[str, Any]:
                return {
                    **row,
                    "eval_kind": "compare",
                    "method_id": method_id or row.get("method_id"),
                    "compare_choice": choice,
                    "compare_winner_id": winner_id,
                    "justification": justification,
                }

            patched = self._patch_open_trace(
                state, person["id"], patch, method_id=method_id
            )
            if not patched:
                turn = state.get("last_turn") or {}
                gold_id, gold_prompt = self._current_gold(person, state)
                proto = state["protocol"]
                state["traces"].append(
                    {
                        "id": durable_id("TR", person["id"]),
                        "session_id": f"S-{person['id']}",
                        "participant_id": person["id"],
                        "query_id": gold_id,
                        "query": turn.get("question") or gold_prompt or "",
                        "answer": turn.get("answer") or "",
                        "method_id": method_id,
                        "tokens_in": turn.get("tokens_in"),
                        "tokens_out": turn.get("tokens_out"),
                        "latency_ms": turn.get("latency_ms") or 0,
                        "retrieved": turn.get("retrieved") or 0,
                        "kb_fingerprint": proto.get("kb_fingerprint"),
                        "api_version": proto.get("api_version"),
                        "eval_kind": "compare",
                        "likert": None,
                        "compare_choice": choice,
                        "compare_winner_id": winner_id,
                        "justification": justification,
                        "s4_fallback": False,
                        "at": now_iso(),
                    }
                )
            record_compare_choice(
                state,
                conversation_id=conversation_id
                or (state.get("last_turn") or {}).get("conversation_id"),
                choice=choice,
                winner_id=winner_id,
                participant_id=person["id"],
            )
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def save_feedback(self, body: dict[str, Any], participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            overall = int(body.get("overall") or 0)
            if not 1 <= overall <= 5:
                raise LabError("El puntaje global va de 1 a 5.")
            state["feedback"].append(
                {
                    "id": f"F-{int(datetime.now(timezone.utc).timestamp() * 1000)}",
                    "participant_id": person["id"],
                    "overall": overall,
                    "failed": (body.get("failed") or "").strip(),
                    "missing": (body.get("missing") or "").strip(),
                    "comment": (body.get("comment") or "").strip(),
                    "submitted_at": now_iso(),
                }
            )
            person["status"] = "complete"
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)

    def freeze_snapshot(self) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            payload = dataset_json(state)
            digest = sha256_hex(payload)
            snap_id = f"SNAP-{len(state.get('snapshots') or []) + 1}"
            meta = manifest(state, snapshot_id=snap_id, sha256=digest)
            meta["created_at"] = now_iso()
            meta["id"] = snap_id
            state.setdefault("snapshots", []).append(meta)
            state.setdefault("snapshot_payloads", {})[snap_id] = payload
            return state

        self.store.mutate(mut)
        return self.bundle()

    def export_dataset(self) -> str:
        return dataset_json(self.store.snapshot())

    def export_traces_csv(self) -> str:
        return csv_traces(self.store.snapshot())

    def export_methods_csv(self) -> str:
        return csv_methods(self.store.snapshot())

    def export_codebook(self) -> str:
        return codebook_csv()

    def export_latex(self) -> str:
        return latex_table(self.store.snapshot())

    def _require(self, state: dict[str, Any], participant_id: Optional[str]) -> dict[str, Any]:
        pid = participant_id or state.get("current_id")
        people = state.get("participants") or []
        if not pid and not people:
            n = 1
            pid = f"P-{1000 + n}"
            newbie = _blank_person(pid, f"T-{(1000 + n):X}")
            people.append(newbie)
            state["participants"] = people
            state["current_id"] = pid
            return newbie
        for person in people:
            if person.get("id") == pid:
                state["current_id"] = person["id"]
                return person
        raise LabError("No hay un usuario con ese id.", 404)

    def _current_gold(self, person: dict[str, Any], state: dict[str, Any]) -> tuple[Optional[str], str]:
        assigned = person.get("assigned") or {}
        ids = assigned.get("gold_query_ids") or []
        idx = int(assigned.get("current_query_index") or 0)
        if not ids:
            return None, ""
        gold_id = ids[min(idx, len(ids) - 1)]
        for item in state.get("gold") or []:
            if item.get("id") == gold_id:
                return gold_id, item.get("prompt") or ""
        return gold_id, ""

    def _patch_open_trace(
        self,
        state: dict[str, Any],
        participant_id: str,
        fn,
        method_id: Optional[str] = None,
    ) -> bool:
        traces = state.get("traces") or []
        for index in range(len(traces) - 1, -1, -1):
            row = traces[index]
            if row.get("participant_id") != participant_id:
                continue
            if row.get("likert") or row.get("compare_choice"):
                continue
            if method_id and row.get("method_id") != method_id:
                continue
            traces[index] = fn(row)
            return True
        return False

    def _patch_unrated_trace(self, state: dict[str, Any], participant_id: str, fn) -> bool:
        traces = state.get("traces") or []
        chosen: Optional[int] = None
        fallback: Optional[int] = None
        for index in range(len(traces) - 1, -1, -1):
            row = traces[index]
            if row.get("participant_id") != participant_id:
                continue
            if row.get("likert"):
                continue
            if chosen is None and row.get("compare_choice"):
                chosen = index
            if fallback is None:
                fallback = index
        target = chosen if chosen is not None else fallback
        if target is None:
            return False
        traces[target] = fn(traces[target])
        return True

    def _bump_gold(self, person: dict[str, Any]) -> None:
        assigned = person.get("assigned")
        if not assigned:
            return
        ids = assigned.get("gold_query_ids") or []
        idx = int(assigned.get("current_query_index") or 0)
        assigned["current_query_index"] = min(idx + 1, len(ids))

    def metrics_overview(self) -> dict[str, Any]:
        state = self.store.snapshot()
        return {
            "totals": totals(state),
            "techniques": method_stats(state),
            "participants": user_stats(state),
        }

    def metrics_for_technique(self, method_id: str) -> dict[str, Any]:
        state = self.store.snapshot()
        method_id = (method_id or "").strip()
        techniques = [row for row in method_stats(state) if row.get("method_id") == method_id]
        traces = [
            row
            for row in valid_traces(state)
            if (row.get("method_id") or "identity") == method_id
        ]
        if not techniques and not traces:
            raise LabError(f"No hay métricas para la técnica {method_id}.", 404)
        return {
            "method_id": method_id,
            "stats": techniques[0] if techniques else None,
            "traces": traces,
            "n_traces": len(traces),
        }

    def metrics_for_participant(self, participant_id: str) -> dict[str, Any]:
        state = self.store.snapshot()
        pid = (participant_id or "").strip()
        people = [p for p in (state.get("participants") or []) if p.get("id") == pid]
        if not people:
            raise LabError("No hay un usuario con ese id.", 404)
        scoped = self._scope_state(state, pid)
        users = [u for u in user_stats(state) if u.get("id") == pid]
        return {
            "participant": people[0],
            "user": users[0] if users else None,
            "techniques": method_stats(scoped),
            "traces": scoped.get("traces") or [],
        }

    def traces_query(
        self,
        *,
        participant_id: Optional[str] = None,
        method_id: Optional[str] = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        state = self.store.snapshot()
        rows = list(valid_traces(state))
        if participant_id:
            rows = [row for row in rows if row.get("participant_id") == participant_id]
        if method_id:
            rows = [row for row in rows if row.get("method_id") == method_id]
        cap = max(1, min(int(limit or 200), 1000))
        return {"traces": rows[-cap:], "n": len(rows)}

    def session_metrics(self, participant_id: Optional[str] = None) -> dict[str, Any]:
        state = self.store.snapshot()
        pid = str(participant_id or state.get("current_id") or "")
        scoped = self._scope_state(state, pid) if pid else self._scope_state(state, "")
        users = [u for u in user_stats(state) if u.get("id") == pid] if pid else []
        return {
            "participant_id": pid,
            "general": {
                "totals": totals(state),
                "techniques": method_stats(state),
            },
            "particular": {
                "user": users[0] if users else None,
                "techniques": method_stats(scoped),
                "traces": scoped.get("traces") or [],
            },
        }


def lab_service() -> LabService:
    return LabService()


def seed_if_requested(store: LabStore) -> None:
    if os.environ.get("TESIS_LAB_SEED", "").strip().lower() != "demo":
        return
    snap = store.snapshot()
    if snap.get("participants"):
        return
    store.replace(demo_state())
