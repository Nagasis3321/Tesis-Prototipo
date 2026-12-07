"""Reglas de negocio del laboratorio de campo.

El chat es el instrumento. Acá vive el log: consentimiento, muestra, trazas, corte.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from prototipo.data.agent import data_agent
from prototipo.data.ids import durable_id
from prototipo.data.ledger import (
    assign_techniques,
    empty_ledger,
    put_pending_blind,
    record_chat_hit,
    record_compare_choice,
    record_compare_run,
    record_likert_hit,
    revision_of,
)
from prototipo.lab.export import (
    codebook_csv,
    csv_answers,
    csv_answers_completo,
    csv_answers_detail,
    csv_answers_metricas,
    csv_answers_metricas_usuario,
    csv_answers_usuarios,
    csv_logs,
    csv_methods,
    csv_technique_results,
    csv_traces,
    csv_users,
    dataset_json,
    latex_table,
    manifest,
    rows_to_csv,
    sha256_hex,
    text_answers_detail,
)
from prototipo.lab.seed import (
    CANONICAL_COMPARE,
    GOLD,
    GOLD_PER_SESSION,
    SUGGESTED_EXTRA,
    campaign_methods_for_turn,
    demo_state,
    next_gold_id,
)
from prototipo.lab.stats import alerts, method_stats, totals, user_stats, valid_traces
from prototipo.lab.store import LabStore, get_store


class LabError(Exception):
    def __init__(
        self,
        message: str = "",
        status_code: int | None = None,
        *,
        code: str | None = None,
        hint: str | None = None,
        where: str | None = None,
    ) -> None:
        if code:
            from prototipo.core.error_catalog import ERRORS

            edef = ERRORS.get(code)
            if edef is not None:
                message = message or edef.message
                if status_code is None:
                    status_code = edef.status
                if hint is None:
                    hint = edef.hint
                if where is None:
                    where = edef.where
        if status_code is None:
            status_code = 400
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.hint = hint or ""
        self.where = where or ""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _hash(text: str) -> int:
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _unique_gold_items(gold: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplica por id y por texto de prompt (casefold)."""
    unique: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_prompts: set[str] = set()
    for item in gold:
        gid = str(item.get("id") or "").strip()
        if not gid or gid in seen_ids:
            continue
        prompt_key = " ".join(str(item.get("prompt") or "").split()).casefold()
        if prompt_key and prompt_key in seen_prompts:
            continue
        seen_ids.add(gid)
        if prompt_key:
            seen_prompts.add(prompt_key)
        unique.append(item)
    return unique


def _gold_exposure_counts(state: dict[str, Any]) -> dict[str, int]:
    """Cuántas veces cada gold ya fue asignada a testers activos."""
    counts: dict[str, int] = {}
    for person in state.get("participants") or []:
        status = str(person.get("status") or "")
        if status in {"excluded", "deleted"}:
            continue
        assigned = person.get("assigned") or {}
        for gid in assigned.get("gold_query_ids") or []:
            key = str(gid or "").strip()
            if not key:
                continue
            counts[key] = int(counts.get(key) or 0) + 1
    return counts


def _pick_gold(
    gold: list[dict[str, Any]],
    n: int,
    seed: str,
    *,
    exposure: dict[str, int] | None = None,
) -> list[str]:
    """Elige hasta `n` gold distintas y rota el bloque entre testers.

    Sin ``exposure``: baraja por seed y toma las primeras n (sorteo puro).
    Con ``exposure``: prioriza las menos asignadas en la campaña (rotación
    equilibrada del banco obligatorio) y luego baraja el orden de presentación.
    """
    unique = _unique_gold_items(gold)
    take = max(0, int(n))
    if take <= 0:
        return []
    if take >= len(unique):
        return _shuffle([str(item["id"]) for item in unique], f"{seed}|order")

    if exposure is not None:
        ranked = sorted(
            unique,
            key=lambda item: (
                int(exposure.get(str(item.get("id") or ""), 0)),
                _hash(f"{seed}|{item.get('id')}"),
            ),
        )
        chosen = [str(item["id"]) for item in ranked[:take]]
        return _shuffle(chosen, f"{seed}|order")

    shuffled = list(unique)
    h = _hash(seed)
    for i in range(len(shuffled) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
    return [str(item["id"]) for item in shuffled[:take]]


def _shuffle(items: list[str], seed: str) -> list[str]:
    copy = list(items)
    h = _hash(seed)
    for i in range(len(copy) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        copy[i], copy[j] = copy[j], copy[i]
    return copy


def _canonical_methods(seed: str) -> list[str]:
    from prototipo.lab.seed import freeze_six_methods

    return freeze_six_methods(seed)


def _normalize_likert(scores: dict[str, Any]) -> dict[str, int]:
    utilidad = int(scores.get("utilidad") or 0)
    completitud = int(scores.get("completitud") or 0)
    if not 1 <= utilidad <= 5 or not 1 <= completitud <= 5:
        raise LabError(code="LAB_LIKERT_OUT_OF_RANGE")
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
    # Contrapartes humanas 1:1 de RAGAS (misma escala Likert 1–5).
    # Si el front manda human_*; si no, se mapean dimensiones existentes.
    human_faithfulness = int(scores.get("human_faithfulness") or 0)
    human_answer_relevancy = int(scores.get("human_answer_relevancy") or 0)
    human_context_precision = int(scores.get("human_context_precision") or 0)
    if not 1 <= human_faithfulness <= 5:
        human_faithfulness = confianza
    if not 1 <= human_answer_relevancy <= 5:
        human_answer_relevancy = utilidad
    if not 1 <= human_context_precision <= 5:
        human_context_precision = completitud
    return {
        "utilidad": utilidad,
        "claridad": claridad,
        "completitud": completitud,
        "confianza": confianza,
        "overall": overall,
        "human_faithfulness": human_faithfulness,
        "human_answer_relevancy": human_answer_relevancy,
        "human_context_precision": human_context_precision,
    }


def normalize_email(raw: str) -> str:
    return (raw or "").strip().lower()


def normalize_dni(raw: str) -> str:
    return "".join(ch for ch in (raw or "") if ch.isdigit())


def _agent_dbg(*_args: Any, **_kwargs: Any) -> None:
    return


def _next_participant_slot(people: list[dict[str, Any]]) -> tuple[str, str]:
    """Siguiente P-NNNN sin chocar con huecos (len+1 colisionaba)."""
    used: list[int] = []
    for person in people:
        raw = str(person.get("id") or "")
        if not raw.startswith("P-"):
            continue
        try:
            used.append(int(raw[2:]))
        except ValueError:
            continue
    n = max(used, default=1000) + 1
    return f"P-{n}", f"T-{n:X}"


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

    def stats_payload(self) -> dict[str, Any]:
        """Resumen liviano del Panel: Redis puntero → archivo; no llama a bundle()."""
        panel = self.admin_view("panel")
        return {
            "totals": panel.get("totals") or {},
            "methods": panel.get("methods") or [],
            "users": panel.get("users") or [],
            "alerts": panel.get("alerts") or [],
            "revision": panel.get("revision"),
            "view": "panel",
        }

    def admin_view(self, view_id: str) -> dict[str, Any]:
        from prototipo.data.admin_views.index import admin_view_index
        from prototipo.data.admin_views.materialize import ADMIN_VIEW_IDS, build_view_payload

        key = str(view_id or "").strip().lower()
        if key not in ADMIN_VIEW_IDS:
            raise LabError(f"Vista admin desconocida: {view_id}", status_code=404)
        snap = self.store.snapshot(copy=False)
        payload, _pointer = admin_view_index().get_or_rebuild(
            key,
            snap,
            lambda: build_view_payload(key, snap, lab_service=self),
        )
        return payload

    def admin_view_meta(self, view_id: str) -> dict[str, Any]:
        from prototipo.data.admin_views.index import admin_view_index
        from prototipo.data.admin_views.materialize import ADMIN_VIEW_IDS, build_view_payload

        key = str(view_id or "").strip().lower()
        if key not in ADMIN_VIEW_IDS:
            raise LabError(f"Vista admin desconocida: {view_id}", status_code=404)
        snap = self.store.snapshot(copy=False)
        return admin_view_index().meta_or_rebuild(
            key,
            snap,
            lambda: build_view_payload(key, snap, lab_service=self),
        )

    def admin_views_index(self) -> dict[str, Any]:
        """Índice liviano: ids + punteros ya calientes. No materializa las 8 vistas."""
        from prototipo.data.admin_views.index import admin_view_index
        from prototipo.data.admin_views.materialize import ADMIN_VIEW_IDS

        snap = self.store.snapshot(copy=False)
        rev = revision_of(snap)
        cached = admin_view_index().get_index(rev)
        if isinstance(cached, dict) and cached.get("views"):
            return cached
        views: dict[str, Any] = {}
        idx = admin_view_index()
        for view_id in ADMIN_VIEW_IDS:
            ptr = idx.get_pointer(view_id, rev)
            if ptr:
                views[view_id] = ptr
            else:
                views[view_id] = {
                    "view": view_id,
                    "revision": rev,
                    "ready": False,
                }
        return idx.put_index(rev, views)

    def session_bundle(self, participant_id: Optional[str] = None) -> dict[str, Any]:
        # copy=False: el wire state se arma sin mutar el cache; evita deepcopy del ledger.
        full = self.store.snapshot(copy=False)
        pid = participant_id if participant_id is not None else (full.get("current_id") or "")
        pid = str(pid or "")

        def compute() -> dict[str, Any]:
            # Lean: identify/profile/consent/assign no deben serializar el ledger global
            # ni stats admin. Las trazas las baja el chat vía /session/metrics.
            return {
                "state": self._participant_wire_state(full, pid),
                "totals": {},
                "methods": [],
                "users": [],
                "alerts": [],
                "suggested_queries": [dict(item) for item in SUGGESTED_EXTRA],
                "quota": data_agent().quota_of(full, pid) if pid else None,
            }

        return data_agent().hot_session(full, pid, compute)

    def _payload(self, state: dict[str, Any], *, include_alerts: bool) -> dict[str, Any]:
        return {
            "state": self._slim_state_for_wire(state),
            "totals": totals(state),
            "methods": method_stats(state),
            "users": user_stats(state),
            "alerts": alerts(state) if include_alerts else [],
            "suggested_queries": [dict(item) for item in SUGGESTED_EXTRA],
        }

    def _slim_state_for_wire(
        self,
        state: dict[str, Any],
        *,
        strip_trace_context: bool | None = None,
    ) -> dict[str, Any]:
        """Copia el snapshot para HTTP sin payloads enormes (pending_blind / contextos).

        El SPA admin no consume textos de `pending_blind.answers` ni contextos
        comprimidos masivos: con ~1k compares el bundle llegaba a cientos de MB y
        el panel quedaba en cero porque el navegador no terminaba `/lab/bundle`.
        """
        out = dict(state)
        out.pop("snapshot_payloads", None)
        traces_in = out.get("traces") or []
        if strip_trace_context is None:
            strip_trace_context = len(traces_in) > 40

        ledger_in = out.get("data_ledger")
        if isinstance(ledger_in, dict):
            ledger = dict(ledger_in)
            pending = ledger.get("pending_blind") or {}
            slim_pending: dict[str, Any] = {}
            if isinstance(pending, dict):
                for key, row in pending.items():
                    if not isinstance(row, dict):
                        continue
                    slim_pending[str(key)] = {
                        "conversation_id": row.get("conversation_id"),
                        "participant_id": row.get("participant_id"),
                        "question": row.get("question"),
                        "retrieved": row.get("retrieved"),
                        "at": row.get("at"),
                        "blind": row.get("blind"),
                        # answers omite textos de brazos (eran ~100 KB c/u).
                        "answers": {
                            label: {
                                "method_id": (arm or {}).get("method_id")
                                if isinstance(arm, dict)
                                else None
                            }
                            for label, arm in (row.get("answers") or {}).items()
                        },
                    }
            ledger["pending_blind"] = slim_pending

            slim_runs: list[dict[str, Any]] = []
            for run in ledger.get("compare_runs") or []:
                if not isinstance(run, dict):
                    continue
                row = dict(run)
                arms_out: list[Any] = []
                for arm in row.get("arms") or []:
                    if not isinstance(arm, dict):
                        arms_out.append(arm)
                        continue
                    slim_arm = dict(arm)
                    slim_arm.pop("answer", None)
                    slim_arm.pop("compressed_context", None)
                    slim_arm.pop("retrieved_context", None)
                    arms_out.append(slim_arm)
                row["arms"] = arms_out
                slim_runs.append(row)
            ledger["compare_runs"] = slim_runs
            out["data_ledger"] = ledger

        if strip_trace_context:
            traces_out: list[dict[str, Any]] = []
            for trace in traces_in:
                if not isinstance(trace, dict):
                    continue
                row = dict(trace)
                # El admin lista métricas; el texto comprimido se consulta vía export/BI.
                row.pop("compressed_context", None)
                traces_out.append(row)
            out["traces"] = traces_out
        return out

    def _participant_wire_state(self, state: dict[str, Any], pid: str) -> dict[str, Any]:
        """Estado mínimo para SPA participante (login/registro/ficha/chat bootstrap)."""
        people = [p for p in (state.get("participants") or []) if pid and p.get("id") == pid]
        feedback = [f for f in (state.get("feedback") or []) if pid and f.get("participant_id") == pid]
        return {
            "protocol": state.get("protocol") or {},
            "gold": state.get("gold") or [],
            "participants": people,
            "traces": [],
            "feedback": feedback,
            "snapshots": [],
            "current_id": pid if people else "",
            "last_turn": (state.get("last_turn") if people else None),
            "data_ledger": empty_ledger(),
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
        # Métricas/session: sin ledger global; conserva trazas del participante.
        out["data_ledger"] = empty_ledger()
        return self._slim_state_for_wire(out, strip_trace_context=True)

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

        self.store.mutate(mut, light=True)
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
                raise LabError(code="LAB_PROFILE_MISSING_NAME_DNI")
            other = _find_by_dni(state.get("participants") or [], dni_n)
            if other is not None and other.get("id") != person.get("id"):
                raise LabError(code="LAB_PROFILE_DNI_DUPLICATE")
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
            self._ensure_assignment(person, state)
            return state

        self.store.mutate(mut, light=True)
        return self.session_bundle(participant_id)

    def assign_block(self, participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            self._ensure_assignment(person, state)
            return state

        self.store.mutate(mut, light=True)
        return self.session_bundle(participant_id)

    def _ensure_assignment(self, person: dict[str, Any], state: dict[str, Any]) -> None:
        """Sortea el bloque gold una sola vez. No reinicia un cupo ya asignado."""
        assigned = person.get("assigned") or {}
        ids = [str(item).strip() for item in (assigned.get("gold_query_ids") or []) if item]
        methods = [str(item).strip() for item in (assigned.get("method_ids") or []) if item]
        if ids and methods:
            return
        protocol_cfg = state["protocol"]
        n_gold = int(protocol_cfg.get("gold_per_session") or GOLD_PER_SESSION)
        seed = str(assigned.get("seed") or f"{protocol_cfg.get('seed')}-{person['id']}")
        if not ids:
            ids = _pick_gold(
                state["gold"] or GOLD,
                n_gold,
                seed,
                exposure=_gold_exposure_counts(state),
            )
        if not methods:
            methods = _canonical_methods(seed)
        person["assigned"] = {
            "seed": seed,
            "protocol": "compare",
            "gold_query_ids": ids,
            "method_ids": methods,
            "current_query_index": int(assigned.get("current_query_index") or 0),
        }
        assign_techniques(state, person["id"], methods, seed=seed)
        person["status"] = "in_progress"

    def campaign_techniques_for_compare(
        self, participant_id: Optional[str]
    ) -> Optional[list[str]]:
        """Terna rotativa del turno gold. None si no hay bloque compare de campaña."""
        if not participant_id:
            return None
        person = self.store.participant_by_id(str(participant_id))
        if not person:
            return None
        assigned = person.get("assigned") or {}
        if str(assigned.get("protocol") or "") != "compare":
            return None
        methods = [str(m).strip() for m in (assigned.get("method_ids") or []) if m]
        if not methods:
            return None
        seed = str(assigned.get("seed") or person.get("id") or "elm")
        from prototipo.lab.seed import (
            compare_triples_from_traces,
            method_exposure_counts,
        )

        pid = str(person.get("id") or "")
        traces = self.store.traces_for_participant(pid, limit=2000)
        user_counts = method_exposure_counts(traces, pool=methods, participant_id=pid)
        global_counts = self.store.technique_use_counts(methods)
        if not any(global_counts.values()):
            global_counts = method_exposure_counts(traces, pool=methods)
        used_triples = compare_triples_from_traces(traces, participant_id=pid)
        # Tras los 10 gold, current_query_index se congela: el progreso real
        # de la comparativa general es len(used_triples).
        gold_turn = int(assigned.get("current_query_index") or 0)
        turn = max(gold_turn, len(used_triples))
        return campaign_methods_for_turn(
            methods,
            turn,
            seed,
            user_counts=user_counts,
            global_counts=global_counts,
            used_triples=used_triples,
        )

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
            if person.get("status") == "deleted":
                return state
            person["status"] = "excluded"
            person["exclude_reason"] = (reason or "").strip() or None
            return state

        self.store.mutate(mut)
        return self.bundle()

    def include(self, participant_id: str) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            if person.get("status") != "excluded":
                return state
            gold_n = int((state.get("protocol") or {}).get("gold_per_session") or 10)
            assigned = person.get("assigned") or {}
            idx = int(assigned.get("current_query_index") or 0)
            if idx >= gold_n:
                person["status"] = "complete"
            elif person.get("consent_at"):
                person["status"] = "in_progress"
            else:
                person["status"] = "invited"
            person["exclude_reason"] = None
            return state

        self.store.mutate(mut)
        return self.bundle()

    def delete_participant(self, participant_id: str) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            person["status"] = "deleted"
            if state.get("current_id") == participant_id:
                other = next(
                    (
                        p.get("id")
                        for p in state.get("participants") or []
                        if p.get("id") != participant_id and p.get("status") not in {"deleted"}
                    ),
                    "",
                )
                state["current_id"] = other or ""
            return state

        self.store.mutate(mut)
        return self.bundle()

    def invite(self) -> dict[str, Any]:
        created_pid = ""

        def mut(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal created_pid
            pid, code = _next_participant_slot(state.setdefault("participants", []))
            state["participants"].append(_blank_person(pid, code))
            state["current_id"] = pid
            created_pid = pid
            return state

        self.store.mutate(mut)
        # No releer current_id del snapshot: bajo identify/invite concurrente
        # otro request puede pisarlo entre mutate y snapshot.
        payload = self.session_bundle(created_pid)
        payload["participant_id"] = created_pid
        return payload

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
        given = (first_name or "").strip()
        family = (last_name or "").strip()
        if create:
            if not email_n or not dni_n:
                raise LabError(code="LAB_IDENTIFY_MISSING_EMAIL_DNI")
            if not given or not family:
                raise LabError(code="LAB_IDENTIFY_MISSING_NAME")
        elif not dni_n and not email_n:
            raise LabError(code="LAB_IDENTIFY_MISSING_EMAIL_DNI")

        found = False
        created = False
        resolved_pid = ""

        def mut(state: dict[str, Any]) -> dict[str, Any]:
            nonlocal found, created, resolved_pid
            people = state.setdefault("participants", [])
            by_email = _find_by_email(people, email_n)
            by_dni = _find_by_dni(people, dni_n)
            person: Optional[dict[str, Any]] = None

            if create:
                if by_email and by_dni and by_email.get("id") != by_dni.get("id"):
                    raise LabError(code="LAB_IDENTIFY_EMAIL_DNI_CONFLICT")
                person = by_email or by_dni
                if person is not None:
                    found = True
                else:
                    pid, code = _next_participant_slot(people)
                    person = _blank_person(pid, code)
                    person["first_name"] = given
                    person["last_name"] = family
                    person["email"] = email_n
                    person["dni"] = dni_n
                    people.append(person)
                    created = True
            elif email_n and dni_n:
                if (
                    by_email is not None
                    and by_dni is not None
                    and by_email.get("id") == by_dni.get("id")
                ):
                    person = by_email
                    found = True
                else:
                    return state
            elif dni_n:
                if by_dni is None:
                    return state
                person = by_dni
                found = True
            elif email_n:
                if by_email is None:
                    return state
                person = by_email
                found = True
            else:
                return state

            if person.get("status") in {"excluded", "deleted"}:
                raise LabError(code="LAB_IDENTIFY_EXCLUDED")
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
            self._ensure_assignment(person, state)
            state["current_id"] = person["id"]
            resolved_pid = str(person["id"])
            return state

        # Login miss: no escribir estado (evita deepcopy/persist del ledger).
        if not create:
            snap = self.store.snapshot(copy=False)
            people = snap.get("participants") or []
            probe = None
            if email_n and dni_n:
                by_email = _find_by_email(people, email_n)
                by_dni = _find_by_dni(people, dni_n)
                if by_email is not None and by_dni is not None and by_email.get("id") == by_dni.get("id"):
                    probe = by_email
            elif dni_n:
                probe = _find_by_dni(people, dni_n)
            elif email_n:
                probe = _find_by_email(people, email_n)
            if probe is None:
                payload = self.session_bundle("")
                payload["found"] = False
                payload["created"] = False
                payload["participant_id"] = ""
                return payload
            if probe.get("status") in {"excluded", "deleted"}:
                raise LabError(code="LAB_IDENTIFY_EXCLUDED")

        self.store.mutate(mut, light=True)
        pid = resolved_pid if (found or created) else ""
        payload = self.session_bundle(pid)
        payload["found"] = found
        payload["created"] = created
        payload["participant_id"] = pid
        return payload

    def save_protocol(self, patch: dict[str, Any]) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            if state["protocol"].get("frozen"):
                raise LabError(code="LAB_PROTOCOL_FROZEN")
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
            prompt = (body.get("prompt") or "").strip()
            if not prompt:
                raise LabError(code="LAB_GOLD_PROMPT_MISSING")
            state["gold"].append(
                {
                    "id": next_gold_id(state["gold"]),
                    "category": (body.get("category") or "General").strip(),
                    "difficulty": body.get("difficulty") or "media",
                    "prompt": prompt,
                    "expected_hint": (body.get("expected_hint") or body.get("expectedHint") or "").strip(),
                    "gold_answer": (body.get("gold_answer") or body.get("goldAnswer") or "").strip(),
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
            gold_id, gold_prompt = self._resolve_query_id(person, state, question)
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
            gold_id, gold_prompt = self._resolve_query_id(person, state, question)
            from prototipo.http.request_context import set_participant

            set_participant(person["id"])
            stamp = int(datetime.now(timezone.utc).timestamp() * 1000)
            last_turn = None
            for index, run in enumerate(runs):
                method_id = str(run.get("technique_id") or run.get("method_id") or "identity")
                latency_ms = int(run.get("latency_ms") or 0)
                compare_label = (
                    (labels or ["A", "B", "C"])[index]
                    if labels and index < len(labels)
                    else chr(65 + index)
                )
                row = {
                    "id": durable_id("TR", person["id"], index),
                    "session_id": f"S-{person['id']}",
                    "participant_id": person["id"],
                    "query_id": gold_id,
                    "query": question or gold_prompt or "",
                    "answer": str(run.get("answer") or ""),
                    "method_id": method_id,
                    "compare_label": compare_label,
                    "conversation_id": conversation_id,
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
                if run.get("ragas") is not None:
                    row["ragas"] = run.get("ragas")
                if run.get("compressed_context"):
                    row["compressed_context"] = run.get("compressed_context")
                from prototipo.data.ragas_metrics import build_metrics_json

                metrics_json = build_metrics_json(row)
                if metrics_json:
                    row["metrics_json"] = metrics_json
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
            query = str(scores.get("query") or scores.get("question") or "").strip()
            conversation_id = scores.get("conversation_id")
            n_before = len(state.get("traces") or [])
            path = "noop"
            if query or conversation_id not in (None, ""):
                if self._revise_likert(
                    state,
                    person,
                    likert,
                    query,
                    conversation_id,
                ):
                    path = "revise"
                    _agent_dbg(
                        "B",
                        "lab/service.py:save_likert",
                        "likert_revise",
                        {
                            "participant_id": person["id"],
                            "path": path,
                            "query": query[:80],
                            "n_traces": len(state.get("traces") or []),
                        },
                    )
                    return state
            rated_question = ""

            def attach(row: dict[str, Any]) -> dict[str, Any]:
                nonlocal rated_question
                rated_question = str(row.get("query") or "")
                kind = "compare" if row.get("compare_choice") or row.get("eval_kind") == "compare" else "likert"
                metrics = dict(row.get("metrics_json") or {})
                metrics["human_ragas"] = {
                    "human_faithfulness": likert.get("human_faithfulness"),
                    "human_answer_relevancy": likert.get("human_answer_relevancy"),
                    "human_context_precision": likert.get("human_context_precision"),
                    "scale": "likert_1_5",
                }
                return {
                    **row,
                    "eval_kind": kind,
                    "likert": likert,
                    "metrics_json": metrics,
                }

            patched = self._patch_unrated_trace(state, person["id"], attach, query=query)
            if patched:
                path = "patch"
                self._bump_gold(person, state, rated_question)
                record_likert_hit(state, person["id"])
            _agent_dbg(
                "A",
                "lab/service.py:save_likert",
                "likert_save",
                {
                    "participant_id": person["id"],
                    "path": path,
                    "query": query[:80],
                    "n_before": n_before,
                    "n_after": len(state.get("traces") or []),
                    "cloned": False,
                },
            )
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
        dwell_ms: Optional[int] = None,
        client_rtt_ms: Optional[int] = None,
        abandoned: Optional[bool] = None,
    ) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            cid = conversation_id or (state.get("last_turn") or {}).get("conversation_id")

            def _attach_client_ops(row: dict[str, Any]) -> dict[str, Any]:
                if dwell_ms is None and client_rtt_ms is None and abandoned is None:
                    return row
                metrics = dict(row.get("metrics_json") or {})
                if dwell_ms is not None:
                    metrics["dwell_ms"] = int(dwell_ms)
                if client_rtt_ms is not None:
                    metrics["client_rtt_ms"] = int(client_rtt_ms)
                if abandoned is not None:
                    metrics["abandoned"] = bool(abandoned)
                ops = dict(metrics.get("ops") or {})
                ops.update({k: metrics[k] for k in ("dwell_ms", "client_rtt_ms", "abandoned") if k in metrics})
                metrics["ops"] = ops
                out = {**row, "metrics_json": metrics}
                if dwell_ms is not None:
                    out["dwell_ms"] = int(dwell_ms)
                if client_rtt_ms is not None:
                    out["client_rtt_ms"] = int(client_rtt_ms)
                if abandoned is not None:
                    out["abandoned"] = bool(abandoned)
                return out

            if self._revise_compare_traces(
                state, person, choice, winner_id, method_id, cid, justification
            ):
                for row in state.get("traces") or []:
                    if row.get("participant_id") == person["id"] and (
                        row.get("compare_choice") == choice
                        or str(row.get("conversation_id") or "") == str(cid or "")
                    ):
                        row.update(_attach_client_ops(row))
                record_compare_choice(
                    state,
                    conversation_id=cid,
                    choice=choice,
                    winner_id=winner_id,
                    participant_id=person["id"],
                    replace_existing=True,
                )
                return state

            def patch(row: dict[str, Any]) -> dict[str, Any]:
                return _attach_client_ops(
                    {
                        **row,
                        "eval_kind": "compare",
                        "method_id": method_id or row.get("method_id"),
                        "compare_choice": choice,
                        "compare_winner_id": winner_id,
                        "justification": justification,
                    }
                )

            patched = self._patch_open_trace(
                state, person["id"], patch, method_id=method_id
            )
            if not patched:
                turn = state.get("last_turn") or {}
                gold_id, gold_prompt = self._resolve_query_id(
                    person, state, str(turn.get("question") or "")
                )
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
                conversation_id=cid,
                choice=choice,
                winner_id=winner_id,
                participant_id=person["id"],
            )
            try:
                from prototipo.data.agent import data_agent

                data_agent().forget_blind(cid)
            except Exception:
                pass
            return state

        self.store.mutate(mut)
        return self.session_bundle(participant_id)


    def save_feedback(self, body: dict[str, Any], participant_id: Optional[str] = None) -> dict[str, Any]:
        def mut(state: dict[str, Any]) -> dict[str, Any]:
            person = self._require(state, participant_id)
            overall = int(body.get("overall") or 0)
            if not 1 <= overall <= 5:
                raise LabError(code="LAB_FEEDBACK_OVERALL_OUT_OF_RANGE")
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

    def export_technique_results_csv(self) -> str:
        return csv_technique_results(self.store.snapshot())

    def export_users_csv(self) -> str:
        return csv_users(self.store.snapshot())

    def export_logs_csv(self, *, hours: float | None = None, minutes: float | None = None) -> str:
        since = None
        total_hours = 0.0
        if hours is not None:
            total_hours += float(hours)
        if minutes is not None:
            total_hours += float(minutes) / 60.0
        if total_hours > 0:
            from datetime import datetime, timedelta, timezone

            since = datetime.now(timezone.utc) - timedelta(hours=total_hours)
        limit = 50_000 if since is not None else 1000
        return csv_logs(self.store.audit_rows(limit=limit, since=since, max_limit=limit))

    def export_answers_csv(self) -> str:
        return csv_answers(self.store.snapshot())

    def export_answers_metricas_csv(self) -> str:
        return csv_answers_metricas(self.store.snapshot())

    def export_answers_usuarios_csv(self) -> str:
        return csv_answers_usuarios(self.store.snapshot())

    def export_answers_metricas_usuario_csv(self) -> str:
        return csv_answers_metricas_usuario(self.store.snapshot())

    def export_answers_completo_csv(self) -> str:
        return csv_answers_completo(self.store.snapshot())

    def export_answers_detail_text(self) -> str:
        return text_answers_detail(self.store.snapshot())

    def export_answers_detail_csv(self) -> str:
        return csv_answers_detail(self.store.snapshot())

    def export_table_names(self) -> list[str]:
        return self.store.table_names()

    def export_table_csv(self, table_name: str) -> str:
        headers, rows = self.store.dump_table(table_name)
        return rows_to_csv(headers, rows)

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
        raise LabError(code="LAB_PARTICIPANT_NOT_FOUND")

    def _current_gold(self, person: dict[str, Any], state: dict[str, Any]) -> tuple[Optional[str], str]:
        assigned = person.get("assigned") or {}
        ids = assigned.get("gold_query_ids") or []
        idx = int(assigned.get("current_query_index") or 0)
        if not ids or idx >= len(ids):
            return None, ""
        gold_id = ids[idx]
        for item in state.get("gold") or []:
            if item.get("id") == gold_id:
                return gold_id, item.get("prompt") or ""
        return gold_id, ""

    def _match_gold_prompt(self, state: dict[str, Any], question: str) -> tuple[Optional[str], str]:
        q = (question or "").strip()
        if not q:
            return None, ""
        for item in state.get("gold") or []:
            if str(item.get("prompt") or "").strip() == q:
                return str(item.get("id") or ""), str(item.get("prompt") or "")
        for item in SUGGESTED_EXTRA:
            if str(item.get("prompt") or "").strip() == q:
                return str(item.get("id") or ""), str(item.get("prompt") or "")
        return None, ""

    def _libre_query_id(self, person: dict[str, Any], state: dict[str, Any], question: str) -> str:
        q = (question or "").strip()
        pid = person.get("id")
        for row in state.get("traces") or []:
            if row.get("participant_id") != pid:
                continue
            if str(row.get("query") or "").strip() != q:
                continue
            existing = str(row.get("query_id") or "").strip()
            if existing:
                return existing
        used = {
            str(row.get("query_id") or "")
            for row in (state.get("traces") or [])
            if row.get("participant_id") == pid
        }
        n = 1
        while f"L{n:02d}" in used:
            n += 1
        return f"L{n:02d}"

    def _resolve_query_id(
        self, person: dict[str, Any], state: dict[str, Any], question: str
    ) -> tuple[Optional[str], str]:
        matched_id, matched_prompt = self._match_gold_prompt(state, question)
        if matched_id:
            return matched_id, matched_prompt
        q = (question or "").strip()
        if not q:
            gold_id, gold_prompt = self._current_gold(person, state)
            if gold_id:
                return gold_id, gold_prompt
            return None, ""
        return self._libre_query_id(person, state, q), q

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

    def _patch_unrated_trace(
        self,
        state: dict[str, Any],
        participant_id: str,
        fn,
        query: str = "",
    ) -> bool:
        traces = state.get("traces") or []
        wanted = (query or "").strip()
        chosen: Optional[int] = None
        fallback: Optional[int] = None
        for index in range(len(traces) - 1, -1, -1):
            row = traces[index]
            if row.get("participant_id") != participant_id:
                continue
            if row.get("likert"):
                continue
            if wanted and str(row.get("query") or "").strip() != wanted:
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

    def _compare_run_for(
        self,
        state: dict[str, Any],
        conversation_id: Any,
        participant_id: str,
    ) -> Optional[dict[str, Any]]:
        if conversation_id in (None, ""):
            return None
        cid = str(conversation_id)
        from prototipo.data.ledger import ensure_ledger

        ledger = ensure_ledger(state)
        for row in reversed(ledger.get("compare_runs") or []):
            if str(row.get("conversation_id")) != cid:
                continue
            if participant_id and row.get("participant_id") and row.get("participant_id") != participant_id:
                continue
            return row
        return None

    def _traces_for_compare(
        self,
        state: dict[str, Any],
        participant_id: str,
        conversation_id: Any,
        question: str,
    ) -> list[dict[str, Any]]:
        run = self._compare_run_for(state, conversation_id, participant_id)
        q = (question or str((run or {}).get("question") or "")).strip()
        methods = {
            str(arm.get("technique_id") or arm.get("method_id") or "")
            for arm in ((run or {}).get("arms") or [])
        }
        methods.discard("")
        matched: list[dict[str, Any]] = []
        for row in state.get("traces") or []:
            if row.get("participant_id") != participant_id:
                continue
            if q and str(row.get("query") or "").strip() != q:
                continue
            if methods and str(row.get("method_id") or "") not in methods:
                continue
            matched.append(row)
        return matched

    def _revise_compare_traces(
        self,
        state: dict[str, Any],
        person: dict[str, Any],
        choice: str,
        winner_id: str,
        method_id: str,
        conversation_id: Any,
        justification: str = "",
    ) -> bool:
        matched = self._traces_for_compare(state, person["id"], conversation_id, "")
        # Primera elección o revisión: si ya están los brazos A/B/C, marcar ganador
        # sin inventar una traza suelta (eso dejaba el resumen con 1 sola opción).
        if not matched:
            return False
        winner = str(method_id or winner_id or "")
        for row in matched:
            if str(row.get("method_id") or "") == winner:
                row["eval_kind"] = "compare"
                row["compare_choice"] = choice
                row["compare_winner_id"] = winner_id
                row["justification"] = justification
            else:
                row["compare_choice"] = None
                row["compare_winner_id"] = None
                if row.get("eval_kind") == "compare":
                    row["eval_kind"] = None
        return True

    def _revise_likert(
        self,
        state: dict[str, Any],
        person: dict[str, Any],
        likert: dict[str, int],
        query: str,
        conversation_id: Any,
    ) -> bool:
        matched = self._traces_for_compare(state, person["id"], conversation_id, query)
        if not matched:
            return False
        if not any(row.get("compare_choice") or row.get("likert") for row in matched):
            return False
        already = any(isinstance(row.get("likert"), dict) for row in matched)
        for row in matched:
            if row.get("compare_choice"):
                row["likert"] = likert
                row["eval_kind"] = "compare"
                metrics = dict(row.get("metrics_json") or {})
                metrics["human_ragas"] = {
                    "human_faithfulness": likert.get("human_faithfulness"),
                    "human_answer_relevancy": likert.get("human_answer_relevancy"),
                    "human_context_precision": likert.get("human_context_precision"),
                    "scale": "likert_1_5",
                }
                row["metrics_json"] = metrics
            else:
                row["likert"] = None
        if not already:
            q = query or str(matched[0].get("query") or "")
            self._bump_gold(person, state, q)
            record_likert_hit(state, person["id"])
        return True

    def _bump_gold(
        self,
        person: dict[str, Any],
        state: Optional[dict[str, Any]] = None,
        question: str = "",
    ) -> None:
        assigned = person.get("assigned")
        if not assigned:
            return
        ids = assigned.get("gold_query_ids") or []
        idx = int(assigned.get("current_query_index") or 0)
        if idx >= len(ids):
            return
        q = (question or "").strip()
        if q and state is not None:
            current_id = str(ids[idx])
            current_prompt = ""
            for item in state.get("gold") or []:
                if str(item.get("id") or "") == current_id:
                    current_prompt = str(item.get("prompt") or "").strip()
                    break
            if current_prompt and q != current_prompt:
                return
        assigned["current_query_index"] = min(idx + 1, len(ids))

    def metrics_overview(self) -> dict[str, Any]:
        state = self.store.snapshot()
        return {
            "totals": totals(state),
            "techniques": method_stats(state),
            "participants": user_stats(state),
            "non_human": self.non_human_metrics()["table"],
        }

    def decision_dashboard(self) -> dict[str, Any]:
        """Criterio lexicográfico TFC: gate → humano → eficiencia → operabilidad → síntesis."""
        from prototipo.evaluation.decision import build_decision_dashboard

        state = self.store.snapshot()
        return build_decision_dashboard(method_stats=method_stats(state))

    def non_human_metrics(self) -> dict[str, Any]:
        store = self.store
        aggregate = store.ragas_aggregate()
        from prototipo.evaluation.non_human import resolve_engine
        from prototipo.evaluation.non_human.contract import METRIC_KEYS

        engine = resolve_engine()
        sample = store.list_ragas(limit=50)
        return {
            "table": {
                "schema": "tesis.non_human.ui_table.v1",
                "source": "lab_ragas_scores",
                "n_records": aggregate.get("n_records") or 0,
                "techniques": aggregate.get("techniques") or [],
                "columns": [
                    "technique_id",
                    "n_ready",
                    *[f"mean_{k}" for k in METRIC_KEYS],
                    "tokens_pre",
                    "tokens_post",
                    "compression_ratio",
                    "t_comp_ms",
                    "t_inf_ms",
                ],
                "metrics": list(METRIC_KEYS),
                "meaning": {
                    "faithfulness": "Acierto de la respuesta vs contexto inyectado (alucinación)",
                    "answer_relevancy": "Acierto de la respuesta vs la pregunta",
                    "context_precision": "Valor del contexto comprimido respecto a la pregunta",
                },
            },
            "store": aggregate,
            "engine": type(engine).__name__,
            "sample": sample,
        }

    def sweep_missing_ragas(self, *, batch_limit: int = 24) -> dict[str, Any]:
        """Un ciclo del barrido: huecos en lab_ragas_scores y trazas sin métricas.

        1) Filas pending/skipped/error (o ready sin notas), de más viejas a más nuevas.
        2) Puntúa por run_id (terna A/B/C junta) con el motor activo + ContentJudge.
        3) Copia a trazas y genera scores para preguntas viejas que nunca tuvieron fila.
        """
        from prototipo.evaluation.non_human import NonHumanAnalysisService

        cap = max(1, min(int(batch_limit or 24), 120))
        store = self.store
        raw = store.ragas_rescore_candidates(limit=cap)
        candidates = [
            row
            for row in raw
            if str(row.get("question") or "").strip()
            and str(row.get("answer") or "").strip()
        ]
        run_ids: list[str] = []
        seen: set[str] = set()
        for row in candidates:
            rid = str(row.get("run_id") or "").strip()
            if rid and rid not in seen:
                seen.add(rid)
                run_ids.append(rid)

        service = NonHumanAnalysisService(persist_jsonl=False)
        updated: list[dict[str, Any]] = []
        if run_ids:
            for rid in run_ids:
                updated.extend(service.ensure_ready_scores(run_id=rid))
        elif candidates:
            updated = service.ensure_ready_scores()

        traces = self.backfill_ragas_onto_traces()
        remaining = store.count_ragas_rescore_candidates()
        return {
            "candidates": len(candidates),
            "runs": len(run_ids),
            "updated": len(updated),
            "remaining_pending": remaining,
            "traces": traces,
        }

    def rescore_non_human(
        self,
        run_id: Optional[str] = None,
        *,
        requeue_lexical: bool = False,
        sync_traces: bool = True,
    ) -> dict[str, Any]:
        """Re-puntúa pending/skipped/error y, por defecto, backfill retroactivo en trazas.

        `requeue_lexical=True` vuelve a encolar stub/content para pasarlos por el motor
        activo (Claude). Por defecto no toca filas ya `ready`.
        """
        from prototipo.evaluation.non_human import NonHumanAnalysisService

        store = self.store
        requeue_rows: list[dict[str, Any]] = []
        if requeue_lexical:
            requeue_rows = [
                row
                for row in store.list_ragas(limit=5000)
                if (row.get("source") or "").startswith("stub")
                or row.get("judge_model") == "stub"
                or (row.get("source") or "") in ("content_reference_free", "content_judge")
                or str(row.get("judge_model") or "").startswith("content")
            ]
            for row in requeue_rows:
                store.update_ragas_score(
                    str(row["score_id"]),
                    {
                        "status": "pending",
                        "source": row.get("source") or "queued_rescore",
                        "faithfulness": None,
                        "answer_relevancy": None,
                        "context_precision": None,
                        "judge_model": None,
                        "reason": "queued_rescore_for_active_engine",
                    },
                )
        service = NonHumanAnalysisService()
        updated = service.ensure_ready_scores(run_id=run_id)
        sync_stats: dict[str, Any] = {}
        if sync_traces and run_id is None:
            sync_stats = self.backfill_ragas_onto_traces()
        return {
            "updated": len(updated),
            "stub_queued": len(requeue_rows),
            "requeued": len(requeue_rows),
            "engine": type(service.engine).__name__,
            "records": updated[:50],
            "traces": sync_stats,
        }

    def backfill_ragas_onto_traces(self) -> dict[str, Any]:
        """Copia scores ready/ready_fallback a trazas del MISMO participante.

        No cruza scores entre participantes ni inventa ContentJudge aquí:
        el scoring vive en enqueue/sweeper/force.
        """
        from prototipo.data.ragas_metrics import build_metrics_json, pick_ragas

        def _norm(text: str) -> str:
            return " ".join((text or "").strip().lower().split())

        def _is_ready(ragas: Optional[dict[str, Any]]) -> bool:
            if not isinstance(ragas, dict):
                return False
            if ragas.get("status") not in {"ready", "ready_fallback"}:
                return False
            return any(
                ragas.get(k) is not None
                for k in ("faithfulness", "answer_relevancy", "context_precision")
            )

        store = self.store
        db_rows = store.list_ragas(limit=5000)
        by_key_participant: dict[tuple[str, str, str], dict[str, Any]] = {}
        for row in db_rows:
            if (row.get("status") or "") not in {"ready", "ready_fallback"}:
                continue
            q = _norm(str(row.get("question") or ""))
            tech = str(row.get("technique_id") or "")
            pid = str(row.get("participant_id") or "")
            if not q or not tech or not pid:
                continue
            by_key_participant[(q, tech, pid)] = {
                "status": row.get("status"),
                "source": row.get("source"),
                "faithfulness": row.get("faithfulness"),
                "answer_relevancy": row.get("answer_relevancy"),
                "context_precision": row.get("context_precision"),
                "judge_model": row.get("judge_model"),
                "extras": row.get("extras") if isinstance(row.get("extras"), dict) else {},
            }

        snapshot = store.snapshot()
        traces = list(snapshot.get("traces") or [])
        updates: dict[str, dict[str, Any]] = {}
        synced = 0
        skipped = 0
        missing = 0

        for trace in traces:
            trace_id = str(trace.get("id") or "")
            if not trace_id:
                continue
            current = pick_ragas(trace)
            if _is_ready(current):
                skipped += 1
                continue
            q_raw = str(trace.get("query") or trace.get("question") or "")
            q = _norm(q_raw)
            tech = str(trace.get("method_id") or trace.get("technique_id") or "")
            pid = str(trace.get("participant_id") or "")
            if not q or not tech or not pid:
                continue
            ragas = by_key_participant.get((q, tech, pid))
            if not _is_ready(ragas):
                missing += 1
                continue
            synced += 1
            updates[trace_id] = ragas

        def mut(state: dict[str, Any]) -> dict[str, Any]:
            for row in state.get("traces") or []:
                rid = str(row.get("id") or "")
                ragas = updates.get(rid)
                if not ragas:
                    continue
                row["ragas"] = ragas
                metrics = build_metrics_json(row)
                if metrics:
                    row["metrics_json"] = metrics
            return state

        if updates:
            store.mutate(mut)

        return {
            "traces_already_ready": skipped,
            "traces_synced_from_db": synced,
            "traces_scored": 0,
            "traces_missing_own_score": missing,
            "traces_updated": len(updates),
            "ragas_rows_saved": 0,
        }

    def save_ragas_scores(
        self,
        records: list[dict[str, Any]],
        *,
        participant_id: Optional[str] = None,
        conversation_id: Optional[int] = None,
        kb_fingerprint: Optional[str] = None,
        question: Optional[str] = None,
        compare_run_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Upsert canónico en lab_ragas_scores (escala miles de preguntas)."""
        if not records:
            return {"saved": 0}
        from prototipo.data.db.ragas_repo import row_from_record

        rows = [
            row_from_record(
                record,
                participant_id=participant_id,
                conversation_id=conversation_id,
                kb_fingerprint=kb_fingerprint,
                question=question,
                compare_run_id=compare_run_id,
            )
            for record in records
        ]
        saved = self.store.upsert_ragas_scores(rows)
        return {"saved": saved, "run_id": rows[0].get("run_id") if rows else None}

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
            # Aún puede haber solo scores RAGAS sin trazas humanas.
            db_rows = self.store.list_ragas(technique_id=method_id, limit=200)
            if not db_rows:
                raise LabError(
                    code="LAB_METRICS_TECHNIQUE_NOT_FOUND",
                    message=f"No hay métricas para la técnica {method_id}.",
                )
        else:
            db_rows = self.store.list_ragas(technique_id=method_id, limit=500)
        from prototipo.evaluation.non_human import aggregate_records

        return {
            "method_id": method_id,
            "stats": techniques[0] if techniques else None,
            "traces": traces,
            "n_traces": len(traces),
            "non_human": {
                "source": "lab_ragas_scores",
                "records": db_rows,
                "aggregate": (aggregate_records(db_rows) or [None])[0],
            },
        }

    def metrics_for_participant(self, participant_id: str) -> dict[str, Any]:
        state = self.store.snapshot()
        pid = (participant_id or "").strip()
        people = [p for p in (state.get("participants") or []) if p.get("id") == pid]
        if not people:
            raise LabError(code="LAB_METRICS_PARTICIPANT_NOT_FOUND")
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
        """Métricas públicas del cierre: corte global + particular del participante.

        No exige token admin. El front las pide en diferido desde Resumen/Cierre.
        """
        state = self.store.snapshot()
        pid = str(participant_id or state.get("current_id") or "").strip()
        scoped = self._scope_state(state, pid) if pid else {"traces": [], "participants": []}
        users = [u for u in user_stats(state) if u.get("id") == pid] if pid else []
        traces_out: list[dict[str, Any]] = []
        for trace in scoped.get("traces") or []:
            if not isinstance(trace, dict):
                continue
            row = dict(trace)
            row.pop("compressed_context", None)
            traces_out.append(row)
        return {
            "participant_id": pid,
            "general": {
                "totals": totals(state),
                "techniques": method_stats(state),
            },
            "particular": {
                "user": users[0] if users else None,
                "techniques": method_stats(scoped) if pid else [],
                "traces": traces_out,
            },
        }


    def research_p1(self, **kw):
        from prototipo.evaluation.research.queries import p1_faithfulness_vs_compression

        return p1_faithfulness_vs_compression(**kw)

    def research_p2(self, **kw):
        from prototipo.evaluation.research.queries import p2_latency_cost_table

        return p2_latency_cost_table(**kw)

    def research_p3(self, **kw):
        from prototipo.evaluation.research.queries import p3_human_vs_ragas

        return p3_human_vs_ragas(**kw)

    def list_instances(self, **kw):
        from prototipo.evaluation.research.queries import list_instances

        return list_instances(**kw)

    def audit_card(self, compare_run_id: str, **kw):
        from prototipo.evaluation.research.queries import audit_card

        return audit_card(compare_run_id, **kw)


def lab_service() -> LabService:
    return LabService()


def seed_if_requested(store: LabStore) -> None:
    if os.environ.get("TESIS_LAB_SEED", "").strip().lower() != "demo":
        return
    snap = store.snapshot()
    if snap.get("participants"):
        return
    store.replace(demo_state())
