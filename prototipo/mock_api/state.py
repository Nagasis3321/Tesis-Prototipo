"""Estado en memoria thread-safe y agregadores para el servidor mock."""

from __future__ import annotations

import copy
import hashlib
import threading
from typing import Any

from .seed import (
    GOLD_SEED,
    INITIAL_AUDIT,
    INITIAL_BLOCKED_IPS,
    INITIAL_FEEDBACK,
    INITIAL_SNAPSHOTS,
    KB_FINGERPRINT,
    METHOD_PROFILES,
    PROTOCOL_SEED,
    SAMPLE_CONTEXT_PARAGRAPHS,
    TRADING_METHODS,
    build_initial_participants,
    build_initial_traces,
    iso_ago,
    query_hash,
)

EXPORT_TABLES = [
    "traces",
    "participants",
    "methods",
    "ragas",
    "feedback",
    "gold",
]


def _mean(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 3) if vals else None


def _safe_mean(vals: list[float | None]) -> float | None:
    clean = [float(v) for v in vals if v is not None]
    return round(sum(clean) / len(clean), 2) if clean else None


class MockState:
    """Almacén en memoria del laboratorio para desarrollo visual de prototipo/web."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.protocol: dict[str, Any] = copy.deepcopy(PROTOCOL_SEED)
            self.gold: list[dict[str, Any]] = copy.deepcopy(GOLD_SEED)
            self.participants: list[dict[str, Any]] = build_initial_participants()
            self.traces: list[dict[str, Any]] = build_initial_traces()
            self.feedback: list[dict[str, Any]] = copy.deepcopy(INITIAL_FEEDBACK)
            self.snapshots: list[dict[str, Any]] = copy.deepcopy(INITIAL_SNAPSHOTS)
            self.audit: list[dict[str, Any]] = copy.deepcopy(INITIAL_AUDIT)
            self.blocked_ips: list[dict[str, Any]] = copy.deepcopy(INITIAL_BLOCKED_IPS)
            self.current_id: str = ""
            self.last_turn: dict[str, Any] | None = None
            self.pending_compares: dict[int, dict[str, Any]] = {}
            self.next_conv_id: int = 200
            self.next_trace_seq: int = len(self.traces) + 1
            self.revision: int = 1

    def _bump(self, action: str, entity: str, entity_id: str, summary: str, pid: str | None = None) -> None:
        self.revision += 1
        self.audit.insert(
            0,
            {
                "id": len(self.audit) + 1,
                "at": iso_ago(),
                "action": action,
                "entity": entity,
                "entity_id": entity_id,
                "participant_id": pid,
                "actor": pid or "admin",
                "actor_kind": "participant" if pid else "admin",
                "ip": "127.0.0.1",
                "user_agent": "mock-browser",
                "request_path": f"/v1/lab/{action}",
                "request_method": "POST",
                "summary": summary,
            },
        )

    def _find_participant(self, pid: str | None) -> dict[str, Any] | None:
        target = (pid or self.current_id or "").strip()
        if not target:
            return None
        for p in self.participants:
            if p["id"] == target:
                return p
        return None

    def _valid_traces(self) -> list[dict[str, Any]]:
        excluded = {
            p["id"] for p in self.participants if p["status"] in {"excluded", "deleted"}
        }
        return [t for t in self.traces if t.get("participant_id") not in excluded]

    def method_stats(self, traces: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
        rows = traces if traces is not None else self._valid_traces()
        by_method: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            mid = str(row.get("method_id") or "identity")
            by_method.setdefault(mid, []).append(row)

        total_wins = sum(1 for r in rows if r.get("compare_choice") is not None)
        out: list[dict[str, Any]] = []
        for mid, mrows in by_method.items():
            likerts = [r["likert"] for r in mrows if isinstance(r.get("likert"), dict)]
            compares = [r for r in mrows if r.get("eval_kind") == "compare" or r.get("compare_winner_id")]
            selected = [r for r in mrows if r.get("compare_winner_id") == mid]
            n_sel = len(selected)
            tok_in = [int(r["tokens_in"]) for r in mrows if r.get("tokens_in") is not None]
            tok_out = [int(r["tokens_out"]) for r in mrows if r.get("tokens_out") is not None]
            recv = [float(r["tokens_received"]) for r in mrows if r.get("tokens_received") is not None]
            red_to = [float(r["tokens_reduced_to"]) for r in mrows if r.get("tokens_reduced_to") is not None]
            cut = [float(r["tokens_cut"]) for r in mrows if r.get("tokens_cut") is not None]
            lat = [float(r["latency_ms"]) for r in mrows if r.get("latency_ms") is not None]
            ret_ms = [float(r["retrieve_ms"]) for r in mrows if r.get("retrieve_ms") is not None]
            red_ms = [float(r["reduce_ms"]) for r in mrows if r.get("reduce_ms") is not None]
            llm_ms = [float(r["llm_ms"]) for r in mrows if r.get("llm_ms") is not None]
            costs = [float(r["cost_claude_usd"]) for r in mrows if r.get("cost_claude_usd") is not None]
            faith = [
                float(r["ragas"]["faithfulness"])
                for r in mrows
                if isinstance(r.get("ragas"), dict) and r["ragas"].get("faithfulness") is not None
            ]
            relev = [
                float(r["ragas"]["answer_relevancy"])
                for r in mrows
                if isinstance(r.get("ragas"), dict) and r["ragas"].get("answer_relevancy") is not None
            ]
            out.append(
                {
                    "method_id": mid,
                    "n_responses": len(mrows),
                    "n_likert": len(likerts),
                    "n_compare": len(compares),
                    "n_selections": n_sel,
                    "likert_mean": _safe_mean([float(l.get("overall", 0)) for l in likerts]),
                    "likert_utilidad_mean": _safe_mean([float(l.get("utilidad", 0)) for l in likerts]),
                    "likert_completitud_mean": _safe_mean([float(l.get("completitud", 0)) for l in likerts]),
                    "win_rate": round(n_sel / max(1, len(compares)), 3) if compares else None,
                    "latency_mean": round(sum(lat) / len(lat), 1) if lat else 0.0,
                    "tokens_in_total": sum(tok_in),
                    "tokens_out_total": sum(tok_out),
                    "tokens_in_mean": _safe_mean([float(x) for x in tok_in]),
                    "tokens_out_mean": _safe_mean([float(x) for x in tok_out]),
                    "retrieve_ms_mean": _safe_mean(ret_ms),
                    "reduce_ms_mean": _safe_mean(red_ms),
                    "llm_ms_mean": _safe_mean(llm_ms),
                    "tokens_received_mean": _safe_mean(recv),
                    "tokens_reduced_to_mean": _safe_mean(red_to),
                    "tokens_cut_mean": _safe_mean(cut),
                    "tokens_cut_total": int(sum(cut)),
                    "processing_speed_tok_s_mean": _safe_mean(
                        [float(r["processing_speed_tok_s"]) for r in mrows if r.get("processing_speed_tok_s") is not None]
                    ),
                    "cost_claude_usd_mean": round(sum(costs) / len(costs), 6) if costs else None,
                    "cost_claude_usd_total": round(sum(costs), 6) if costs else 0.0,
                    "ragas_faithfulness_mean": _mean(faith),
                    "ragas_answer_relevancy_mean": _mean(relev),
                    "total_compare_wins_pool": total_wins,
                }
            )
        return sorted(out, key=lambda r: r["method_id"])

    def user_stats(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for p in self.participants:
            pid = p["id"]
            prows = [t for t in self.traces if t.get("participant_id") == pid]
            wins = [t for t in prows if t.get("compare_choice") is not None]
            profile = p.get("profile") or {}
            out.append(
                {
                    "id": pid,
                    "code": p["code"],
                    "status": p["status"],
                    "first_name": p.get("first_name", ""),
                    "last_name": p.get("last_name", ""),
                    "email": p.get("email", ""),
                    "dni": p.get("dni", ""),
                    "role": profile.get("role", "—") if isinstance(profile, dict) else "—",
                    "n_responses": len(prows),
                    "n_selections": len(wins),
                    "tokens_in_total": sum(int(t.get("tokens_in") or 0) for t in prows),
                    "tokens_out_total": sum(int(t.get("tokens_out") or 0) for t in prows),
                    "reduce_ms_mean": _safe_mean([t.get("reduce_ms") for t in prows]),
                    "tokens_cut_mean": _safe_mean([t.get("tokens_cut") for t in prows]),
                    "tokens_received_mean": _safe_mean([t.get("tokens_received") for t in prows]),
                    "cost_claude_usd_total": round(
                        sum(float(t.get("cost_claude_usd") or 0) for t in prows), 6
                    ),
                    "last_at": prows[-1]["at"] if prows else p.get("created_at"),
                }
            )
        return out

    def totals(self) -> dict[str, Any]:
        valid = self._valid_traces()
        n_complete = sum(1 for p in self.participants if p["status"] == "complete")
        n_reg = sum(1 for p in self.participants if p["status"] != "deleted")
        n_target = int(self.protocol.get("n_target") or 30)
        selected = [t for t in valid if t.get("compare_choice") is not None]
        return {
            "n_users": len(self.participants),
            "n_registered": n_reg,
            "n_complete": n_complete,
            "n_responses": len(valid),
            "n_selections": len(selected),
            "n_likert": sum(1 for t in valid if isinstance(t.get("likert"), dict)),
            "n_compare": len(selected),
            "n_target": n_target,
            "coverage_pct": round((n_complete / max(1, n_target)) * 100, 1),
            "tokens_in_total": sum(int(t.get("tokens_in") or 0) for t in valid),
            "tokens_out_total": sum(int(t.get("tokens_out") or 0) for t in valid),
            "tokens_received_selected_total": sum(int(t.get("tokens_received") or 0) for t in selected),
            "tokens_reduced_to_selected_total": sum(int(t.get("tokens_reduced_to") or 0) for t in selected),
            "tokens_cut_selected_total": sum(int(t.get("tokens_cut") or 0) for t in selected),
            "cost_claude_usd_selected_total": round(
                sum(float(t.get("cost_claude_usd") or 0) for t in selected), 6
            ),
        }

    def bundle(self) -> dict[str, Any]:
        with self._lock:
            return {
                "state": {
                    "protocol": copy.deepcopy(self.protocol),
                    "gold": copy.deepcopy(self.gold),
                    "participants": copy.deepcopy(self.participants),
                    "traces": copy.deepcopy(self.traces),
                    "feedback": copy.deepcopy(self.feedback),
                    "snapshots": copy.deepcopy(self.snapshots),
                    "current_id": self.current_id,
                    "last_turn": copy.deepcopy(self.last_turn),
                },
                "totals": self.totals(),
                "methods": self.method_stats(),
                "users": self.user_stats(),
                "alerts": [],
            }

    # -- Flujo participante -------------------------------------------------

    def identify(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            dni = str(payload.get("dni") or "").strip()
            email = str(payload.get("email") or "").strip().lower()
            first_name = str(payload.get("first_name") or "").strip()
            last_name = str(payload.get("last_name") or "").strip()
            create = bool(payload.get("create"))

            matched = None
            for p in self.participants:
                if dni and p.get("dni") == dni:
                    matched = p
                    break
                if email and p.get("email", "").lower() == email:
                    matched = p
                    break

            if matched is not None:
                self.current_id = matched["id"]
                out = self.bundle()
                out["found"] = True
                out["created"] = False
                return out

            if not create:
                out = self.bundle()
                out["found"] = False
                out["created"] = False
                return out

            new_num = len(self.participants) + 1
            pid = f"P-{new_num:03d}"
            person = {
                "id": pid,
                "code": f"ELM-{new_num:03d}",
                "status": "in_progress",
                "exclude_reason": None,
                "consent_at": None,
                "protocol_version": self.protocol["version"],
                "first_name": first_name or "Participante",
                "last_name": last_name or f"{new_num:03d}",
                "email": email or f"participante{new_num}@example.com",
                "dni": dni or f"99000{new_num:03d}",
                "profile": None,
                "assigned": None,
                "created_at": iso_ago(),
            }
            self.participants.append(person)
            self.current_id = pid
            self._bump("identify", "participant", pid, f"Nuevo participante {pid}", pid=pid)
            out = self.bundle()
            out["found"] = True
            out["created"] = True
            return out

    def accept_consent(self, pid: str | None) -> dict[str, Any]:
        with self._lock:
            p = self._find_participant(pid)
            if p is not None:
                p["consent_at"] = iso_ago()
                if p["status"] == "invited":
                    p["status"] = "in_progress"
                self._bump("consent", "participant", p["id"], f"Consentimiento aceptado por {p['id']}", pid=p["id"])
            return self.bundle()

    def save_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            p = self._find_participant(payload.get("participant_id"))
            if p is not None:
                for key in ("first_name", "last_name", "dni"):
                    val = str(payload.get(key) or "").strip()
                    if val:
                        p[key] = val
                p["profile"] = {
                    "age_range": str(payload.get("age_range") or "25-34"),
                    "role": str(payload.get("role") or "Ciudadano"),
                    "scope": str(payload.get("scope") or "Posadas"),
                    "study_link": str(payload.get("study_link") or "Externo"),
                    "tramite_experience": str(payload.get("tramite_experience") or "Ocasional"),
                    "chatbot_experience": str(payload.get("chatbot_experience") or "Media"),
                    "device": str(payload.get("device") or "Desktop"),
                }
                self._bump("profile", "participant", p["id"], f"Ficha guardada para {p['id']}", pid=p["id"])
            return self.bundle()

    def assign_block(self, pid: str | None) -> dict[str, Any]:
        with self._lock:
            p = self._find_participant(pid)
            if p is not None:
                if not p.get("assigned"):
                    p["assigned"] = {
                        "seed": self.protocol["seed"],
                        "protocol": "compare",
                        "gold_query_ids": [g["id"] for g in self.gold[: int(self.protocol.get("gold_per_session") or 10)]],
                        "method_ids": TRADING_METHODS[:3],
                        "current_query_index": 0,
                    }
                self._bump("assign", "participant", p["id"], f"Bloque asignado a {p['id']}", pid=p["id"])
            return self.bundle()

    def session_metrics(self, pid: str | None) -> dict[str, Any]:
        with self._lock:
            target = (pid or self.current_id or "").strip()
            p_traces = [t for t in self.traces if t.get("participant_id") == target] if target else []
            users = {u["id"]: u for u in self.user_stats()}
            return {
                "participant_id": target,
                "general": {
                    "totals": self.totals(),
                    "techniques": self.method_stats(),
                },
                "particular": {
                    "user": users.get(target),
                    "techniques": self.method_stats(p_traces),
                    "traces": copy.deepcopy(p_traces),
                },
            }

    def save_feedback(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            p = self._find_participant(payload.get("participant_id"))
            pid = p["id"] if p else (self.current_id or "P-001")
            if p is not None:
                p["status"] = "complete"
            self.feedback.append(
                {
                    "id": f"FB-{len(self.feedback) + 1:03d}",
                    "participant_id": pid,
                    "overall": int(payload.get("overall") or 5),
                    "failed": str(payload.get("failed") or ""),
                    "missing": str(payload.get("missing") or ""),
                    "comment": str(payload.get("comment") or ""),
                    "submitted_at": iso_ago(),
                }
            )
            self._bump("feedback", "feedback", pid, f"Feedback enviado por {pid}", pid=pid)
            return self.bundle()

    # -- Chat y Compare -----------------------------------------------------

    def build_compare_arms(
        self,
        question: str,
        techniques: list[str],
        participant_id: str | None = None,
    ) -> tuple[int, list[dict[str, Any]], list[dict[str, Any]]]:
        with self._lock:
            conv_id = self.next_conv_id
            self.next_conv_id += 1
            chosen = [t for t in techniques[:3] if t] or ["identity", "rerank_then_llmlingua2", "rerank_then_truncate"]
            labels = ("A", "B", "C")
            answers: list[dict[str, Any]] = []
            arms: list[dict[str, Any]] = []
            arm_map: dict[str, str] = {}

            for idx, tech in enumerate(chosen):
                label = labels[idx]
                prof = METHOD_PROFILES.get(tech, METHOD_PROFILES["rerank_then_llmlingua2"])
                recv = 960
                red_to = max(140, int(round(recv * prof["ratio"])))
                cut = max(0, recv - red_to)
                ret_ms = 82
                red_ms = int(prof["reduce_ms"])
                llm_ms = int(prof["llm_ms"])
                total_ms = ret_ms + red_ms + llm_ms
                ans_text = (
                    f"{prof['answer_tpl']}\n\n"
                    f"_Consulta simulada:_ «{question[:120]}»"
                )
                answers.append({"label": label, "order": idx + 1, "answer": ans_text})
                arms.append(
                    {
                        "label": label,
                        "technique_id": tech,
                        "tokens_in": red_to + 160,
                        "tokens_out": 148 + idx * 9,
                        "latency_ms": total_ms,
                        "retrieve_ms": ret_ms,
                        "reduce_ms": red_ms,
                        "reduce_done_from_t0_ms": ret_ms + red_ms,
                        "llm_send_from_t0_ms": ret_ms + red_ms + 5,
                        "llm_ms": llm_ms,
                        "answer_from_t0_ms": total_ms,
                        "tokens_received": recv,
                        "tokens_reduced_to": red_to,
                        "tokens_cut": cut,
                        "processing_speed_tok_s": round(recv / max(0.01, red_ms / 1000.0), 1),
                        "compression_ratio": round(1.0 - (red_to / recv), 4),
                        "cost_claude_usd": round(((red_to + 160) * 3 + 150 * 15) / 1_000_000, 6),
                        "cost_groq_usd": round(((red_to + 160) * 0.15 + 150 * 0.6) / 1_000_000, 6),
                        "ragas": {
                            "status": "ready",
                            "source": "mock-llm",
                            "faithfulness": prof["faithfulness"],
                            "answer_relevancy": prof["relevancy"],
                            "context_precision": prof["precision"],
                            "judge_model": "claude-haiku-mock",
                        },
                        "retrieved_context": list(SAMPLE_CONTEXT_PARAGRAPHS),
                        "compressed_context_raw": prof["compressed_snippet"],
                        "compressed_context": prof["compressed_snippet"],
                        "focus_warnings": [],
                    }
                )
                arm_map[label] = tech

            self.pending_compares[conv_id] = {
                "conversation_id": conv_id,
                "participant_id": participant_id or self.current_id or "P-001",
                "question": question,
                "answers": answers,
                "arms": arms,
                "reveal": arm_map,
            }
            return conv_id, answers, arms

    def choose_compare(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            conv_id = payload.get("conversation_id")
            choice = str(payload.get("choice") or "A").upper()
            pid = str(payload.get("participant_id") or self.current_id or "P-001")
            pending = self.pending_compares.get(int(conv_id)) if conv_id is not None else None
            if pending is None:
                return {
                    "ok": True,
                    "choice": choice,
                    "technique_id": "rerank_then_llmlingua2",
                    "reveal": {"A": "identity", "B": "rerank_then_llmlingua2", "C": "rerank_then_truncate"},
                    "arms": [],
                }

            reveal = pending["reveal"]
            winner_tech = reveal.get(choice, next(iter(reveal.values())))
            qh = query_hash(pending["question"])
            run_id = f"cmp-run-{conv_id}"
            for idx, arm in enumerate(pending["arms"]):
                tid = arm["technique_id"]
                is_win = arm["label"] == choice
                ans = pending["answers"][idx]["answer"]
                self.traces.append(
                    {
                        "id": f"TR-{self.next_trace_seq:04d}",
                        "session_id": f"SES-{pid}",
                        "participant_id": pid,
                        "query_id": None,
                        "query": pending["question"],
                        "question": pending["question"],
                        "query_hash": qh,
                        "organism": "BEEG",
                        "answer": ans,
                        "method_id": tid,
                        "conversation_id": conv_id,
                        "compare_run_id": run_id,
                        "ragas": arm["ragas"],
                        "tokens_in": arm["tokens_in"],
                        "tokens_out": arm["tokens_out"],
                        "latency_ms": arm["latency_ms"],
                        "retrieve_ms": arm["retrieve_ms"],
                        "reduce_ms": arm["reduce_ms"],
                        "reduce_done_from_t0_ms": arm["reduce_done_from_t0_ms"],
                        "llm_send_from_t0_ms": arm["llm_send_from_t0_ms"],
                        "llm_ms": arm["llm_ms"],
                        "answer_from_t0_ms": arm["answer_from_t0_ms"],
                        "tokens_received": arm["tokens_received"],
                        "tokens_reduced_to": arm["tokens_reduced_to"],
                        "tokens_cut": arm["tokens_cut"],
                        "processing_speed_tok_s": arm["processing_speed_tok_s"],
                        "cost_claude_usd": arm["cost_claude_usd"],
                        "cost_groq_usd": arm["cost_groq_usd"],
                        "compression_ratio": arm["compression_ratio"],
                        "retrieved": 4,
                        "retrieved_context": arm["retrieved_context"],
                        "compressed_context_raw": arm["compressed_context_raw"],
                        "compressed_context": arm["compressed_context"],
                        "kb_fingerprint": KB_FINGERPRINT,
                        "api_version": "v1",
                        "eval_kind": "compare",
                        "likert": None,
                        "compare_choice": choice if is_win else None,
                        "compare_label": arm["label"],
                        "compare_winner_id": winner_tech,
                        "at": iso_ago(),
                    }
                )
                self.next_trace_seq += 1

            p = self._find_participant(pid)
            if p and isinstance(p.get("assigned"), dict):
                p["assigned"]["current_query_index"] = min(
                    len(p["assigned"].get("gold_query_ids") or []),
                    int(p["assigned"].get("current_query_index") or 0) + 1,
                )
            self._bump("compare_choice", "trace", run_id, f"Eligió {choice} ({winner_tech})", pid=pid)
            return {
                "ok": True,
                "choice": choice,
                "technique_id": winner_tech,
                "reveal": reveal,
                "arms": pending["arms"],
            }

    # -- Mutaciones Admin ---------------------------------------------------

    def admin_participant_action(self, pid: str, action: str, reason: str = "") -> dict[str, Any]:
        with self._lock:
            p = self._find_participant(pid)
            if p is not None:
                if action == "use":
                    self.current_id = p["id"]
                elif action == "exclude":
                    p["status"] = "excluded"
                    p["exclude_reason"] = reason or "Excluido desde administración"
                elif action == "include":
                    p["status"] = "in_progress"
                    p["exclude_reason"] = None
                elif action == "delete":
                    p["status"] = "deleted"
                self._bump(f"participant_{action}", "participant", pid, f"Acción {action} sobre {pid}")
            return self.bundle()

    def invite_participant(self) -> dict[str, Any]:
        with self._lock:
            n = len(self.participants) + 1
            pid = f"P-{n:03d}"
            self.participants.append(
                {
                    "id": pid,
                    "code": f"ELM-{n:03d}",
                    "status": "invited",
                    "exclude_reason": None,
                    "consent_at": None,
                    "protocol_version": self.protocol["version"],
                    "first_name": "",
                    "last_name": "",
                    "email": "",
                    "dni": "",
                    "profile": None,
                    "assigned": None,
                    "created_at": iso_ago(),
                }
            )
            self._bump("invite", "participant", pid, f"Invitado {pid}")
            return self.bundle()

    def update_protocol(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for key in ("version", "n_target", "quota_likert", "quota_compare", "gold_per_session", "inclusion", "exclusion", "seed"):
                if payload.get(key) is not None:
                    self.protocol[key] = payload[key]
            self._bump("protocol_update", "protocol", self.protocol["version"], "Protocolo actualizado")
            return self.bundle()

    def freeze_protocol(self) -> dict[str, Any]:
        with self._lock:
            self.protocol["frozen"] = True
            self._bump("protocol_freeze", "protocol", self.protocol["version"], "Protocolo congelado")
            return self.bundle()

    def add_gold(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            gid = f"G{len(self.gold) + 1:02d}"
            self.gold.append(
                {
                    "id": gid,
                    "category": str(payload.get("category") or "General"),
                    "difficulty": str(payload.get("difficulty") or "media"),
                    "prompt": str(payload.get("prompt") or ""),
                    "expected_hint": str(payload.get("expected_hint") or ""),
                    "gold_answer": str(payload.get("gold_answer") or ""),
                }
            )
            self._bump("gold_add", "gold", gid, f"Pregunta gold {gid} agregada")
            return self.bundle()

    def create_snapshot(self) -> dict[str, Any]:
        with self._lock:
            sid = f"SNAP-2026-{len(self.snapshots) + 1:02d}"
            digest = hashlib.sha256(f"{sid}:{len(self.traces)}".encode("utf-8")).hexdigest()
            self.snapshots.append(
                {
                    "id": sid,
                    "at": iso_ago(),
                    "created_at": iso_ago(),
                    "label": f"Corte mock #{len(self.snapshots) + 1}",
                    "n_participants": len(self.participants),
                    "n_traces": len(self.traces),
                    "n_excluded": sum(1 for p in self.participants if p["status"] == "excluded"),
                    "protocol_version": self.protocol["version"],
                    "kb_fingerprint": KB_FINGERPRINT,
                    "seed": self.protocol["seed"],
                    "sha256": digest,
                }
            )
            self._bump("snapshot", "snapshot", sid, f"Snapshot {sid} creado")
            return self.bundle()

    # -- Vistas Admin y Research --------------------------------------------

    def decision_dashboard(self) -> dict[str, Any]:
        stats = {m["method_id"]: m for m in self.method_stats()}
        fidelity_rows = []
        human_rows = []
        efficiency_rows = []
        operability_rows = []
        for pid in TRADING_METHODS:
            prof = METHOD_PROFILES[pid]
            m = stats.get(pid, {})
            is_id = pid == "identity"
            keeps_facts = prof["fact_recall"] >= 0.85
            keeps_digits = prof["digit_recall"] >= 0.50
            saves = not is_id and prof["ratio"] < 0.9
            passes = (not is_id) and keeps_facts and keeps_digits
            red = round(1.0 - prof["ratio"], 3)
            fidelity_rows.append(
                {
                    "policy_id": pid,
                    "rol": "Control ancla" if is_id else "Candidata S5",
                    "surface": "campaign_s5",
                    "fact_recall": prof["fact_recall"],
                    "digit_recall": prof["digit_recall"],
                    "validity": prof["validity"],
                    "reduction": red,
                    "tokens_out": int(round(940 * prof["ratio"])),
                    "keeps_facts": keeps_facts,
                    "keeps_digits": keeps_digits,
                    "saves_vs_identity": saves,
                    "worth_compressing": passes and saves,
                    "passes_gate": passes,
                    "gate_anchor": is_id,
                    "missing_fields": [],
                }
            )
            human_rows.append(
                {
                    "policy_id": pid,
                    "rol": "Control ancla" if is_id else "Candidata S5",
                    "surface": "lab_live",
                    "n_responses": m.get("n_responses", 0),
                    "n_likert": m.get("n_likert", 0),
                    "n_compare": m.get("n_compare", 0),
                    "n_selections": m.get("n_selections", 0),
                    "win_rate": m.get("win_rate"),
                    "likert_mean": m.get("likert_mean"),
                    "likert_utilidad_mean": m.get("likert_utilidad_mean"),
                    "likert_completitud_mean": m.get("likert_completitud_mean"),
                    "ragas_faithfulness_mean": prof["faithfulness"],
                    "ragas_answer_relevancy_mean": prof["relevancy"],
                    "data_available": bool(m),
                }
            )
            efficiency_rows.append(
                {
                    "policy_id": pid,
                    "rol": "Control ancla" if is_id else "Candidata S5",
                    "surface": "mixed",
                    "reduction": red,
                    "tokens_out_campaign": int(round(940 * prof["ratio"])),
                    "tokens_received_mean": m.get("tokens_received_mean", 960),
                    "tokens_reduced_to_mean": m.get("tokens_reduced_to_mean", int(round(960 * prof["ratio"]))),
                    "tokens_cut_mean": m.get("tokens_cut_mean", int(round(960 * (1 - prof["ratio"])))),
                    "cost_claude_usd_mean": m.get("cost_claude_usd_mean", 0.0032),
                    "cost_saved_vs_identity_usd": 0.0 if is_id else round(0.0018 * red, 6),
                    "reduce_ms_mean": prof["reduce_ms"],
                    "llm_ms_mean": prof["llm_ms"],
                    "answer_from_t0_ms_mean": 85 + prof["reduce_ms"] + prof["llm_ms"],
                    "latency_mean": m.get("latency_mean", 85 + prof["reduce_ms"] + prof["llm_ms"]),
                }
            )
            operability_rows.append(
                {
                    "policy_id": pid,
                    "steps": 1 if "_" not in pid else 2,
                    "requires_aux_model": "llmlingua2" in pid or "rerank" in pid,
                    "reduce_ms_mean": prof["reduce_ms"],
                    "operability_score": 0.95 if prof["reduce_ms"] < 80 else 0.78,
                }
            )

        return {
            "schema": "tesis.decision.v1",
            "thresholds": {"fact_recall_min": 0.85, "digit_recall_min": 0.50},
            "criteria_order": [
                {"order": 1, "id": "fidelity", "label": "Hard gate fidelidad", "rule": "fact >= 0.85 y digit >= 0.50"},
                {"order": 2, "id": "human", "label": "Preferencia humana", "rule": "Mayor win_rate y Likert"},
                {"order": 3, "id": "efficiency", "label": "Eficiencia", "rule": "Mayor reducción y ahorro USD"},
                {"order": 4, "id": "operability", "label": "Operabilidad", "rule": "Menor latencia S5 y dependencias"},
            ],
            "sources": {
                "campaign": {"source": "mock-campaign", "n_questions": 41, "generated_at": iso_ago(hours=2)},
                "lab": {"surface": "method_stats", "n_techniques_with_data": len(stats), "n_method_stats": len(stats)},
                "freeze_policies": TRADING_METHODS,
            },
            "windows": {
                "fidelity": {"id": "fidelity", "order": 1, "title": "Hard gate de fidelidad", "surface": "campaign_s5", "description": "Fidelidad de hechos y dígitos.", "rows": fidelity_rows},
                "human": {"id": "human", "order": 2, "title": "Preferencia humana (ciega)", "surface": "lab_live", "description": "Win rate y Likert del compare A/B/C.", "rows": human_rows},
                "efficiency": {"id": "efficiency", "order": 3, "title": "Eficiencia", "surface": "mixed", "description": "Recorte de tokens, USD ahorrado y latencia.", "rows": efficiency_rows},
                "operability": {"id": "operability", "order": 4, "title": "Operabilidad", "surface": "catalog+lab", "description": "Complejidad y tiempo de compresión.", "rows": operability_rows},
                "synthesis": {
                    "id": "synthesis",
                    "order": 5,
                    "title": "Síntesis de escenario",
                    "surface": "derived",
                    "description": "Cruce lexicográfico sobre datos mock.",
                    "gate_survivors": ["rerank_then_llmlingua2", "rerank_then_pruning", "rerank_then_truncate", "rerank_then_summarization"],
                    "active_scenarios": [
                        {
                            "id": "S-COMP-WIN",
                            "title": "Compresión sin pérdida percibida",
                            "confidence": "Alta (mock)",
                            "evidence": "rerank_then_llmlingua2 conserva hechos (0.93) y recorta 58% del contexto.",
                            "why_plain": "Mantiene requisitos y números clave eliminando relleno.",
                            "implication": "Candidata principal para despliegue.",
                        }
                    ],
                    "lexicographic_ranking": [
                        {"rank": 1, "policy_id": "rerank_then_llmlingua2", "win_rate": 0.67, "likert_mean": 4.3, "reduction": 0.58, "operability_score": 0.78},
                        {"rank": 2, "policy_id": "rerank_then_pruning", "win_rate": 0.33, "likert_mean": 4.1, "reduction": 0.46, "operability_score": 0.78},
                        {"rank": 3, "policy_id": "rerank_then_truncate", "win_rate": 0.12, "likert_mean": 3.9, "reduction": 0.42, "operability_score": 0.85},
                    ],
                    "recommendation": {
                        "primary_policy_id": "rerank_then_llmlingua2",
                        "alternate_policy_ids": ["rerank_then_pruning"],
                        "lines": [
                            "Recomendación principal (mock): rerank_then_llmlingua2.",
                            "Alternativa liviana sin modelo de tokens: rerank_then_pruning.",
                        ],
                        "scenario_ids": ["S-COMP-WIN"],
                    },
                    "criteria_applied": [
                        {"order": 1, "id": "fidelity", "label": "Fidelidad", "rule": "fact_recall >= 0.85 & digit_recall >= 0.50"},
                        {"order": 2, "id": "human", "label": "Humanos", "rule": "win_rate + Likert"},
                    ],
                },
            },
        }

    def research_dashboard(self, monthly_volume: int = 50000) -> dict[str, Any]:
        stats = {m["method_id"]: m for m in self.method_stats()}
        rollups = []
        bubbles = []
        radar = []
        stacked = []
        trend = []
        profitability = []
        dual_axis = []
        likert_techs = []

        for tid in TRADING_METHODS:
            prof = METHOD_PROFILES[tid]
            m = stats.get(tid, {})
            cr_pct = round((1.0 - prof["ratio"]) * 100, 1)
            t_comp_s = round(prof["reduce_ms"] / 1000.0, 3)
            t_inf_s = round(prof["llm_ms"] / 1000.0, 3)
            t_total_s = round(t_comp_s + t_inf_s + 0.085, 3)
            cost_1k = round((960 * prof["ratio"] * 3 + 150 * 15) / 1000.0, 4)
            faith = prof["faithfulness"]
            rel = prof["relevancy"]
            prec = prof["precision"]
            combo = round((faith + rel + prec) / 3.0, 3)
            wr = m.get("win_rate") if m.get("win_rate") is not None else (0.55 if tid == "rerank_then_llmlingua2" else 0.25)
            likert_m = m.get("likert_mean") if m.get("likert_mean") is not None else prof["likert"]

            rollups.append(
                {
                    "technique_id": tid,
                    "pipeline": tid,
                    "tokens_pre_mean": 960,
                    "tokens_post_mean": int(round(960 * prof["ratio"])),
                    "tokens_in_mean": int(round(960 * prof["ratio"])) + 160,
                    "cr_pct": cr_pct,
                    "t_comp_s": t_comp_s,
                    "t_inf_s": t_inf_s,
                    "t_total_s": t_total_s,
                    "faithfulness": faith,
                    "answer_relevancy": rel,
                    "context_precision": prec,
                    "ragas_combo": combo,
                    "likert_mean": likert_m,
                    "n_likert": m.get("n_likert", 4),
                    "win_rate": wr,
                    "n_selected": m.get("n_selections", 2),
                    "cost_1k_usd": cost_1k,
                    "cost_claude_usd": round(cost_1k / 1000.0, 6),
                    "overhead_pct": round((t_comp_s / max(0.01, t_total_s)) * 100, 1),
                    "delta_t_neto_s": round(1.267 - t_total_s, 3),
                    "delta_c_usd": round(0.0051 - (cost_1k / 1000.0), 6),
                    "efficiency_usd_per_s": round(cr_pct / max(0.05, t_total_s), 2),
                    "n": m.get("n_responses", 4),
                }
            )
            bubbles.append({"technique_id": tid, "x_t_total_s": t_total_s, "y_faithfulness": faith, "size_cr_pct": cr_pct})
            radar.append({"technique_id": tid, "values": {"faithfulness": faith, "answer_relevancy": rel, "context_precision": prec, "cr": round(cr_pct / 100.0, 2), "win_rate": wr}})
            stacked.append({"technique_id": tid, "t_comp_s": t_comp_s, "t_inf_s": t_inf_s, "t_total_s": t_total_s})
            trend.append({"technique_id": tid, "tokens_pre": 960, "t_comp_s": t_comp_s})
            profitability.append({"technique_id": tid, "pipeline": tid, "overhead_pct": round((t_comp_s / max(0.01, t_total_s)) * 100, 1), "delta_t_neto_s": round(1.267 - t_total_s, 3), "delta_c_usd": round(0.0051 - (cost_1k / 1000.0), 6), "efficiency_usd_per_s": round(cr_pct / max(0.05, t_total_s), 2), "n": m.get("n_responses", 4)})
            dual_axis.append({"technique_id": tid, "likert_mean": likert_m, "ragas_combo": combo, "faithfulness": faith, "win_rate": wr})
            likert_techs.append({"technique_id": tid, "n": m.get("n_responses", 4), "n_likert": m.get("n_likert", 4), "likert_mean": likert_m, "likert_utilidad_mean": min(5.0, round(likert_m + 0.1, 2)), "likert_completitud_mean": max(1.0, round(likert_m - 0.1, 2)), "win_rate": wr})

        heatmap = [
            {"doc_typology": "requisitos_pasos", "label": "Requisitos y pasos", "values": {t: METHOD_PROFILES[t]["faithfulness"] for t in TRADING_METHODS}},
            {"doc_typology": "plazos_aranceles", "label": "Plazos y aranceles", "values": {t: round(max(0.4, METHOD_PROFILES[t]["digit_recall"]), 2) for t in TRADING_METHODS}},
            {"doc_typology": "guias_narrativas", "label": "Guías narrativas", "values": {t: METHOD_PROFILES[t]["relevancy"] for t in TRADING_METHODS}},
        ]
        queries = [
            {"query_hash": query_hash(g["prompt"]), "query_id": g["id"], "question": g["prompt"], "organismo": g["category"], "doc_typology": "requisitos_pasos", "doc_typology_label": "Requisitos y pasos", "n_techniques": len(TRADING_METHODS)}
            for g in self.gold[:6]
        ]

        vol = max(1, int(monthly_volume or 50000))
        cost_id = round(0.0051 * vol, 2)
        cost_opt = round(0.0031 * vol, 2)
        return {
            "schema": "tesis.research.dashboard.v1",
            "hardware": "Mock Local Host",
            "filters": {"organismo": [], "complexity": [], "techniques": [], "likert_min": None, "likert_max": None},
            "facets": {
                "organismos": ["RENAPER", "BEEG", "EMSA", "ATM", "Hospital Madariaga", "Municipalidad de Posadas"],
                "complexities": [{"id": "baja", "label": "Baja"}, {"id": "media", "label": "Media"}, {"id": "alta", "label": "Alta"}],
                "typologies": [{"id": "requisitos_pasos", "label": "Requisitos y pasos"}, {"id": "plazos_aranceles", "label": "Plazos y aranceles"}],
                "techniques": TRADING_METHODS,
            },
            "n_instances": len(self.traces),
            "n_total": len(self.traces),
            "view1": {
                "kpis": {"savings_usd": round(cost_id - cost_opt, 2), "mean_cr_pct": 43.3, "mean_faithfulness": 0.88, "mean_win_rate": 0.36},
                "bubbles": bubbles,
                "radar_axes": [
                    {"id": "faithfulness", "label": "Fidelidad"},
                    {"id": "answer_relevancy", "label": "Relevancia"},
                    {"id": "context_precision", "label": "Precisión"},
                    {"id": "cr", "label": "Compresión"},
                    {"id": "win_rate", "label": "Win rate"},
                ],
                "radar": radar,
                "table": rollups,
            },
            "view_likert": {
                "kpis": {"n_likert": len(self.traces), "mean_overall": 4.05, "mean_utilidad": 4.2, "mean_completitud": 3.95, "best_technique_id": "identity", "best_likert_mean": 4.4, "worst_technique_id": "truncate_chars", "worst_likert_mean": 3.3},
                "distribution": [{"score": s, "n": c} for s, c in [(1, 0), (2, 1), (3, 4), (4, 11), (5, 8)]],
                "techniques": likert_techs,
                "ranking": sorted(likert_techs, key=lambda x: x["likert_mean"], reverse=True),
            },
            "view2": {"hardware": "Mock Local Host", "stacked": stacked, "trend": trend, "profitability": profitability},
            "view3": {
                "spearman_rho": 0.83,
                "confusion": {"agree": 5, "disagree": 1, "high_high": 4, "high_low": 0, "low_high": 1, "low_low": 1, "human_threshold": 3.5, "ragas_threshold": 0.7},
                "dual_axis": dual_axis,
                "divergences": [],
            },
            "view4": {"techniques": TRADING_METHODS, "heatmap": heatmap, "queries": queries},
            "view5": {
                "rules": [{"when": {"doc_typology": "requisitos_pasos", "label": "Requisitos y pasos"}, "technique_id": "rerank_then_llmlingua2", "score": 0.77, "faithfulness": 0.92, "cr_pct": 58.0, "n": 8}],
                "pipeline_config": {"schema": "elmisio.pipeline_config.v1", "hardware": "Mock Local Host", "default_technique": "rerank_then_llmlingua2", "routing": []},
                "projection": {"monthly_volume": vol, "cost_identity_usd": cost_id, "cost_optimized_usd": cost_opt, "savings_usd": round(cost_id - cost_opt, 2), "savings_pct": 39.2, "overhead_s": 0.088},
            },
        }

    def consultations_list(self, users_only: bool = False) -> dict[str, Any]:
        by_run: dict[str, list[dict[str, Any]]] = {}
        for t in self.traces:
            if users_only and not t.get("participant_id"):
                continue
            cid = str(t.get("compare_run_id") or t.get("conversation_id") or t["id"])
            by_run.setdefault(cid, []).append(t)
        rows = []
        for cid, group in by_run.items():
            first = group[0]
            rows.append(
                {
                    "consultation_id": cid,
                    "participant_id": first.get("participant_id") or "",
                    "conversation_id": str(first.get("conversation_id") or ""),
                    "question": first.get("question") or first.get("query") or "",
                    "at": first.get("at") or "",
                    "technique_ids": [str(g.get("method_id")) for g in group],
                    "n_techniques": len(group),
                    "has_s4": True,
                    "has_s5": True,
                }
            )
        rows.sort(key=lambda r: str(r["at"]), reverse=True)
        return {"schema": "tesis.research.consultations.v1", "n": len(rows), "limit": 100, "offset": 0, "users_only": users_only, "rows": rows}

    def consultation_detail(self, cid: str) -> dict[str, Any]:
        group = [t for t in self.traces if str(t.get("compare_run_id") or t.get("conversation_id") or t["id"]) == cid]
        if not group:
            group = self.traces[:3]
        first = group[0]
        passages = [
            {
                "rank": idx + 1,
                "text": txt,
                "source": "Beeg resumido.pdf",
                "section_title": f"Sección {idx + 1}",
                "section_score": round(0.92 - idx * 0.07, 2),
                "matched_terms": ["boleto", "estudiantil", "DNI", "CAU"],
                "doc_rank": 1,
                "rrf_score": 0.032,
                "lex_rank": idx + 1,
                "vec_rank": idx + 1,
                "truncated": False,
            }
            for idx, txt in enumerate(SAMPLE_CONTEXT_PARAGRAPHS)
        ]
        techniques = [
            {
                "score_id": t["id"],
                "technique_id": t["method_id"],
                "answer": t.get("answer") or "",
                "compressed_context_raw": t.get("compressed_context_raw") or "",
                "compressed_context": t.get("compressed_context") or "",
                "focus_warnings": [],
                "tokens_pre": t.get("tokens_received") or 960,
                "tokens_post": t.get("tokens_reduced_to") or 420,
                "cr_pct": round(float(t.get("compression_ratio") or 0.4) * 100, 1),
                "t_comp_ms": t.get("reduce_ms") or 80,
                "t_inf_ms": t.get("llm_ms") or 820,
                "timings": {"retrieve_ms": t.get("retrieve_ms") or 85, "reduce_ms": t.get("reduce_ms") or 80, "llm_ms": t.get("llm_ms") or 820},
                "llm_provider": "mock",
                "llm_model": "mock-haiku",
                "llm_fallback": False,
            }
            for t in group
        ]
        return {
            "schema": "tesis.research.consultation.v1",
            "consultation_id": cid,
            "participant_id": first.get("participant_id") or "",
            "conversation_id": str(first.get("conversation_id") or ""),
            "question": first.get("question") or first.get("query") or "",
            "at": first.get("at") or "",
            "query_hash": first.get("query_hash") or "",
            "s4": {
                "retrieved_context": "\n\n".join(SAMPLE_CONTEXT_PARAGRAPHS),
                "tokens_pre": 960,
                "passages": passages,
                "meta": {
                    "intent": "tramite",
                    "domain": first.get("organism") or "BEEG",
                    "topic_terms": ["boleto", "estudiantil", "SUBE"],
                    "topic_miss": False,
                    "sections_considered": 6,
                    "docs": [{"doc_rank": 1, "source": "Beeg resumido.pdf", "rrf_score": 0.032, "lex_rank": 1, "vec_rank": 1, "chars": 1420, "n_sections": 3, "picked": ["Sección 1", "Sección 2"]}],
                    "warnings": [],
                    "chars_pre": 1840,
                    "chars_post": 1420,
                },
            },
            "techniques": techniques,
        }

    def admin_view(self, view_id: str) -> dict[str, Any]:
        with self._lock:
            key = (view_id or "").strip().lower()
            if key == "panel":
                return {"view": "panel", "revision": self.revision, "totals": self.totals(), "methods": self.method_stats(), "users": self.user_stats(), "alerts": []}
            if key == "usuarios":
                return {"view": "usuarios", "revision": self.revision, "participants": copy.deepcopy(self.participants), "user_stats": self.user_stats(), "n": len(self.participants)}
            if key == "banco":
                return {"view": "banco", "revision": self.revision, "gold": copy.deepcopy(self.gold), "n": len(self.gold), "protocol": copy.deepcopy(self.protocol)}
            if key == "trazas":
                return {"view": "trazas", "revision": self.revision, "traces": copy.deepcopy(self._valid_traces()), "n": len(self.traces)}
            if key == "contextos":
                return {"view": "contextos", "revision": self.revision, "instances": self.consultations_list()["rows"], "n": len(self.traces)}
            if key == "analisis":
                return {"view": "analisis", "revision": self.revision, "totals": self.totals(), "techniques": self.method_stats(), "decision": self.decision_dashboard()}
            if key == "hipotesis":
                return self.research_dashboard()
            if key == "exportacion":
                return {"view": "exportacion", "revision": self.revision, "tables": list(EXPORT_TABLES), "snapshots": copy.deepcopy(self.snapshots)}
            return {"view": key, "revision": self.revision}
