"""Modelos de persona: continuo, partes, abandono — invocables por nombre."""

from __future__ import annotations

import time
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from lab_flow import (
    LabUser,
    gold_turn,
    register_user,
    resume_user,
    submit_feedback,
)

PersonaName = Literal["continuo", "partes", "abandono"]


@dataclass(frozen=True)
class PersonaSpec:
    name: PersonaName
    """Bloques de gold consecutivos. Entre bloques (si >1) hay pause + resume."""
    chunks: tuple[int, ...]
    pause_s: float = 0.0
    do_likert: bool = True
    do_feedback: bool = True
    expected_status: str = "complete"
    """Si True, éxito = quedar incompleto (sin feedback)."""
    abandon: bool = False


PERSONA_REGISTRY: dict[str, PersonaSpec] = {
    "continuo": PersonaSpec(
        name="continuo",
        chunks=(10,),
        pause_s=0.0,
        do_likert=True,
        do_feedback=True,
        expected_status="complete",
    ),
    "partes": PersonaSpec(
        name="partes",
        chunks=(3, 4, 3),
        pause_s=120.0,
        do_likert=True,
        do_feedback=True,
        expected_status="complete",
    ),
    "abandono": PersonaSpec(
        name="abandono",
        chunks=(5,),
        pause_s=0.0,
        do_likert=True,
        do_feedback=False,
        expected_status="in_progress",
        abandon=True,
    ),
}


def resolve_personas(raw: str) -> list[PersonaSpec]:
    """Parsea `continuo`, `continuo,abandono`, `all` / `*`.

    También acepta aliases: continuous→continuo, parts→partes, abandon→abandono.
    """
    text = (raw or "").strip().lower()
    if not text or text in {"all", "*", "todas"}:
        return [PERSONA_REGISTRY[k] for k in ("continuo", "partes", "abandono")]
    alias = {
        "continuous": "continuo",
        "complete": "continuo",
        "parts": "partes",
        "partial": "partes",
        "resume": "partes",
        "abandon": "abandono",
        "halfway": "abandono",
        "incomplete": "abandono",
    }
    out: list[PersonaSpec] = []
    seen: set[str] = set()
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        key = alias.get(part, part)
        if key not in PERSONA_REGISTRY:
            raise ValueError(
                f"persona desconocida: {part!r} "
                f"(válidas: continuo, partes, abandono, all)"
            )
        if key in seen:
            continue
        seen.add(key)
        out.append(PERSONA_REGISTRY[key])
    if not out:
        raise ValueError("ninguna persona seleccionada")
    return out


def apply_overrides(
    spec: PersonaSpec,
    *,
    gold_n: int | None = None,
    pause_s: float | None = None,
    stop_after: int | None = None,
    chunks: str | None = None,
) -> PersonaSpec:
    """Ajustes CLI sin mutar el registry."""
    new_chunks = spec.chunks
    if chunks:
        parsed = tuple(int(x) for x in chunks.split(",") if x.strip())
        if not parsed:
            raise ValueError("--chunks vacío")
        new_chunks = parsed
    elif gold_n is not None and gold_n > 0:
        if len(spec.chunks) == 1:
            new_chunks = (int(gold_n),)
        else:
            # reparte gold_n proporcional a los chunks originales
            total = sum(spec.chunks) or 1
            scaled = [max(1, int(round(gold_n * c / total))) for c in spec.chunks]
            # corregir suma
            while sum(scaled) > gold_n and any(x > 1 for x in scaled):
                for i in range(len(scaled)):
                    if scaled[i] > 1 and sum(scaled) > gold_n:
                        scaled[i] -= 1
            while sum(scaled) < gold_n:
                scaled[-1] += 1
            new_chunks = tuple(scaled)
    if stop_after is not None and stop_after > 0:
        new_chunks = (int(stop_after),)
    return replace(
        spec,
        chunks=new_chunks,
        pause_s=float(pause_s) if pause_s is not None else spec.pause_s,
        do_feedback=False if spec.abandon or (stop_after and not spec.do_feedback) else spec.do_feedback,
    )


@dataclass
class PersonaRunResult:
    persona: str
    copy_i: int
    ok: bool
    participant_id: str | None
    gold_done: int
    expected_gold: int
    expected_status: str
    observed_status: str | None
    wall_s: float
    steps: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    email: str | None = None


def run_persona(
    *,
    spec: PersonaSpec,
    base: str,
    token: str,
    run_id: str,
    slot: int,
    timeout: float,
    copy_i: int = 0,
    sleep_fn=time.sleep,
) -> PersonaRunResult:
    t0 = time.perf_counter()
    steps: list[dict[str, Any]] = []
    errors: list[str] = []
    expected_gold = sum(spec.chunks)

    user = register_user(
        base=base,
        token=token,
        run_id=run_id,
        slot=slot,
        timeout=timeout,
        prefix=f"p.{spec.name}",
    )
    steps.append(
        {
            "step": "register",
            "ok": bool(user.participant_id) and not user.errors,
            "participant_id": user.participant_id,
            "errors": list(user.errors),
        }
    )
    errors.extend(user.errors)
    if not user.participant_id:
        return PersonaRunResult(
            persona=spec.name,
            copy_i=copy_i,
            ok=False,
            participant_id=None,
            gold_done=0,
            expected_gold=expected_gold,
            expected_status=spec.expected_status,
            observed_status=None,
            wall_s=time.perf_counter() - t0,
            steps=steps,
            errors=errors,
            email=user.email,
        )

    turn = 0
    for bi, chunk in enumerate(spec.chunks):
        if bi > 0 and spec.pause_s > 0:
            steps.append({"step": "pause", "seconds": spec.pause_s, "after_chunk": bi})
            sleep_fn(float(spec.pause_s))
            resume = resume_user(base=base, user=user, timeout=timeout)
            steps.append({"step": "resume", **resume})
            if not resume.get("ok"):
                errors.extend(resume.get("errors") or ["resume falló"])

        for _ in range(int(chunk)):
            row = gold_turn(
                base=base,
                user=user,
                turn_i=turn,
                timeout=timeout,
                do_likert=spec.do_likert,
            )
            steps.append({"step": "gold", **row})
            wall = row.get("compare_wall_ms")
            print(
                f"    [{spec.name}#{copy_i}] gold {turn+1}/{expected_gold} "
                f"ok={row.get('ok')} wall_ms={wall} "
                f"pid={user.participant_id}",
                flush=True,
            )
            if not row.get("ok"):
                errors.extend(row.get("errors") or [f"gold turn {turn} falló"])
            turn += 1

    observed_status: str | None = None
    if spec.do_feedback and not spec.abandon:
        fb = submit_feedback(base=base, user=user, timeout=timeout)
        steps.append({"step": "feedback", **fb})
        observed_status = fb.get("status")
        if not fb.get("ok"):
            errors.extend(fb.get("errors") or ["feedback falló"])
    else:
        # abandono: re-identify para leer status sin cerrar
        resume = resume_user(base=base, user=user, timeout=timeout)
        steps.append({"step": "final_peek", **resume})
        observed_status = resume.get("status") or "in_progress"

    gold_ok = user.gold_done >= expected_gold
    if spec.abandon:
        # éxito = incompleto (no feedback) y al menos stop_after gold
        ok = gold_ok and not spec.do_feedback and observed_status != "complete"
    else:
        ok = gold_ok and observed_status == spec.expected_status and not errors

    return PersonaRunResult(
        persona=spec.name,
        copy_i=copy_i,
        ok=ok,
        participant_id=user.participant_id,
        gold_done=user.gold_done,
        expected_gold=expected_gold,
        expected_status=spec.expected_status,
        observed_status=observed_status,
        wall_s=round(time.perf_counter() - t0, 2),
        steps=steps,
        errors=errors,
        email=user.email,
    )
