"""Pasos de lab reutilizables: alta, resume, gold (compare+choice+likert), feedback."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from http_client import extract_participant_id, http_json
from questions import CHOICES, DEFAULT_TECHNIQUES, assigned_methods_from_bundle, question_at


@dataclass
class LabUser:
    email: str
    dni: str
    first_name: str
    last_name: str
    participant_id: str | None = None
    assigned_pool: list[str] = field(default_factory=list)
    gold_done: int = 0
    errors: list[str] = field(default_factory=list)


def _post(
    base: str,
    path: str,
    body: dict[str, Any],
    *,
    token: str | None = None,
    timeout: float,
) -> tuple[int, Any, float]:
    return http_json("POST", f"{base.rstrip('/')}{path}", body, token=token, timeout=timeout)


def register_user(
    *,
    base: str,
    token: str,
    run_id: str,
    slot: int,
    timeout: float,
    prefix: str = "persona",
) -> LabUser:
    uniq = uuid.uuid4().hex[:10]
    dni = f"7{slot % 10}{int(uniq[:6], 16) % 1_000_000:06d}"
    email = f"{prefix}.{run_id}.{slot}.{uniq}@persona.prepublic.local"
    user = LabUser(
        email=email,
        dni=dni,
        first_name=f"Pers{slot}",
        last_name=run_id[-8:],
    )
    code, identified, _ = _post(
        base,
        "/v1/lab/identify",
        {
            "email": email,
            "dni": dni,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "create": True,
        },
        timeout=timeout,
    )
    pid = None
    if isinstance(identified, dict):
        pid = identified.get("participant_id") or extract_participant_id(
            identified, email=email, dni=dni
        )
    if code != 200 or not pid:
        code2, invited, _ = _post(
            base, "/v1/lab/participants", {}, token=token, timeout=timeout
        )
        if code2 == 200 and isinstance(invited, dict):
            pid = invited.get("participant_id") or extract_participant_id(
                invited, email=email, dni=dni
            )
        if not pid:
            user.errors.append(f"identify/invite fail HTTP {code}/{code2}")
            return user

    user.participant_id = str(pid)
    assign_body: dict[str, Any] | None = None
    for name, path, body in (
        ("consent", "/v1/lab/consent", {"participant_id": pid}),
        (
            "profile",
            "/v1/lab/profile",
            {
                "participant_id": pid,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "dni": dni,
                "role": "Estudiante",
                "age_range": "18-24",
                "device": "desktop",
                "scope": run_id,
            },
        ),
        ("assign", "/v1/lab/assign", {"participant_id": pid}),
    ):
        c, resp, _ = _post(base, path, body, timeout=timeout)
        if c >= 400:
            c, resp, _ = _post(base, path, body, token=token, timeout=timeout)
        if c >= 400:
            user.errors.append(f"{name} HTTP {c}")
            return user
        if name == "assign" and isinstance(resp, dict):
            assign_body = resp
    user.assigned_pool = assigned_methods_from_bundle(assign_body)
    return user


def resume_user(
    *,
    base: str,
    user: LabUser,
    timeout: float,
) -> dict[str, Any]:
    """Re-identify (sin create) → mismo participant_id server-side."""
    code, body, wall = _post(
        base,
        "/v1/lab/identify",
        {
            "email": user.email,
            "dni": user.dni,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "create": False,
        },
        timeout=timeout,
    )
    out: dict[str, Any] = {
        "ok": False,
        "http": code,
        "wall_ms": wall,
        "participant_id": None,
        "same_pid": False,
        "status": None,
        "errors": [],
    }
    if code != 200 or not isinstance(body, dict):
        out["errors"].append(f"resume identify HTTP {code}")
        return out
    pid = str(body.get("participant_id") or "") or extract_participant_id(
        body, email=user.email, dni=user.dni
    )
    out["participant_id"] = pid
    out["same_pid"] = bool(pid) and pid == user.participant_id
    if pid:
        user.participant_id = pid
    # status si viene en bundle
    person = None
    people = body.get("participants") or []
    if isinstance(people, list):
        for p in people:
            if isinstance(p, dict) and str(p.get("id") or "") == str(pid):
                person = p
                break
    cur = body.get("current") if isinstance(body.get("current"), dict) else None
    if person is None and isinstance(cur, dict) and str(cur.get("id") or "") == str(pid):
        person = cur
    if isinstance(person, dict):
        out["status"] = person.get("status")
        assigned = person.get("assigned") or {}
        if isinstance(assigned, dict) and assigned.get("method_ids"):
            user.assigned_pool = [
                str(m).strip() for m in assigned["method_ids"] if str(m).strip()
            ]
    out["ok"] = bool(pid) and out["same_pid"]
    if not out["same_pid"]:
        out["errors"].append(
            f"resume pid mismatch expected={user.participant_id} got={pid}"
        )
    return out


def gold_turn(
    *,
    base: str,
    user: LabUser,
    turn_i: int,
    timeout: float,
    do_likert: bool = True,
    choice: str | None = None,
) -> dict[str, Any]:
    """Compare ciego + choice (+ likert). La API elige terna de campaña."""
    pid = user.participant_id
    out: dict[str, Any] = {
        "ok": False,
        "turn": turn_i,
        "participant_id": pid,
        "question": question_at(turn_i),
        "compare_wall_ms": None,
        "choice_wall_ms": None,
        "conversation_id": None,
        "arms": [],
        "errors": [],
    }
    if not pid:
        out["errors"].append("sin participant_id")
        return out

    stub = list(user.assigned_pool)[:3] or list(DEFAULT_TECHNIQUES)[:3]
    c, body, wall = _post(
        base,
        "/v1/compare",
        {
            "message": out["question"],
            "history": [],
            "techniques": stub,
            "participant_id": pid,
        },
        timeout=timeout,
    )
    out["compare_wall_ms"] = wall
    out["compare_http"] = c
    if c != 200 or not isinstance(body, dict):
        out["errors"].append(f"compare HTTP {c}")
        return out
    cid = body.get("conversation_id")
    answers = body.get("answers") or []
    out["conversation_id"] = cid
    if not cid or not isinstance(answers, list) or len(answers) < 1:
        out["errors"].append("compare sin answers/conversation_id")
        return out

    pick = choice or CHOICES[turn_i % len(CHOICES)]
    c2, cbody, w2 = _post(
        base,
        "/v1/compare/choice",
        {"conversation_id": cid, "choice": pick, "participant_id": pid},
        timeout=min(timeout, 120.0),
    )
    out["choice_wall_ms"] = w2
    out["choice_http"] = c2
    arms_raw = (cbody or {}).get("arms") if isinstance(cbody, dict) else []
    arms: list[dict[str, Any]] = []
    if isinstance(arms_raw, list):
        for arm in arms_raw:
            if not isinstance(arm, dict):
                continue
            arms.append(
                {
                    "label": arm.get("label"),
                    "technique_id": arm.get("technique_id"),
                    "retrieve_ms": arm.get("retrieve_ms"),
                    "reduce_ms": arm.get("reduce_ms"),
                    "llm_ms": arm.get("llm_ms"),
                    "answer_from_t0_ms": arm.get("answer_from_t0_ms"),
                    "s5_from_cache": arm.get("s5_from_cache"),
                    "queue_wait_ms": arm.get("queue_wait_ms"),
                    "heavy_wait_ms": arm.get("heavy_wait_ms"),
                }
            )
    out["arms"] = arms

    if do_likert:
        _post(
            base,
            "/v1/lab/likert",
            {
                "participant_id": pid,
                "utilidad": 4,
                "claridad": 4,
                "completitud": 3,
                "confianza": 4,
                "overall": 4,
                "query": out["question"],
                "conversation_id": cid,
            },
            timeout=min(timeout, 60.0),
        )

    out["ok"] = c2 == 200 and len(arms) >= 1
    if out["ok"]:
        user.gold_done += 1
    else:
        out["errors"].append(f"choice HTTP {c2} arms={len(arms)}")
    return out


def submit_feedback(
    *,
    base: str,
    user: LabUser,
    timeout: float,
    overall: int = 4,
) -> dict[str, Any]:
    pid = user.participant_id
    out: dict[str, Any] = {"ok": False, "http": None, "status": None, "errors": []}
    if not pid:
        out["errors"].append("sin participant_id")
        return out
    c, body, _ = _post(
        base,
        "/v1/lab/feedback",
        {
            "participant_id": pid,
            "overall": overall,
            "failed": "",
            "missing": "",
            "comment": "persona_journey auto",
        },
        timeout=timeout,
    )
    out["http"] = c
    if c >= 400 or not isinstance(body, dict):
        out["errors"].append(f"feedback HTTP {c}")
        return out
    # status en participants del bundle
    status = None
    for p in body.get("participants") or []:
        if isinstance(p, dict) and str(p.get("id") or "") == str(pid):
            status = p.get("status")
            break
    cur = body.get("current") if isinstance(body.get("current"), dict) else None
    if status is None and isinstance(cur, dict) and str(cur.get("id") or "") == str(pid):
        status = cur.get("status")
    out["status"] = status or "complete"
    out["ok"] = True
    return out


def inspect_participant(
    *,
    base: str,
    token: str,
    participant_id: str,
    timeout: float,
) -> dict[str, Any]:
    """Métricas admin por participante (status / cuotas)."""
    code, body, wall = http_json(
        "GET",
        f"{base.rstrip('/')}/v1/lab/metrics/participants/{participant_id}",
        None,
        token=token,
        timeout=timeout,
    )
    return {"http": code, "wall_ms": wall, "body": body if isinstance(body, dict) else {}}
