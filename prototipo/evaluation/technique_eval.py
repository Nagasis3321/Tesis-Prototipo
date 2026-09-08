"""Ficha mínima de evaluación por técnica (calidad + tiempo + costo).

t=0 es el instante en que el participante envió la pregunta.
Cada técnica se mide aislada: el retrieve S4 es compartido; reduce y LLM no.

Concepto de cada campo: prototipo/evaluation/METRICAS.md (schema tesis.technique_eval.v1).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from prototipo.compression.offline.text import count_tokens
from prototipo.evaluation.campaign_s5.metrics import (
    digit_recall,
    fact_recall,
    query_coverage,
    reduction,
    validity,
)
from prototipo.evaluation.cost_model import (
    DEFAULT_COMPLETION_TOKENS,
    DEFAULT_PROVIDER,
    cost_usd,
)

SCHEMA = "tesis.technique_eval.v1"


def estimate_llm_ms(tokens_prompt: int, *, base_ms: int = 250, per_token_ms: float = 0.35) -> int:
    """Estimación de S6 si no se llama al modelo (campaña offline)."""
    return max(0, int(base_ms + float(per_token_ms) * max(0, int(tokens_prompt or 0))))


@dataclass
class StageTimings:
    """Tiempos en ms desde t=0 (envío del cliente), más duraciones aisladas."""

    retrieve_ms: int = 0
    reduce_ms: int = 0
    reduce_done_from_t0_ms: int = 0
    llm_send_from_t0_ms: int = 0
    llm_ms: int = 0
    answer_from_t0_ms: int = 0
    llm_timed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TechniqueEval:
    """Una fila analizable: volúmenes, calidad, costo y tiempos."""

    schema: str = SCHEMA
    policy_id: str = ""
    tokens_received: int = 0
    tokens_reduced_to: int = 0
    tokens_cut: int = 0
    chars_received: int = 0
    chars_reduced_to: int = 0
    reduction: float = 0.0
    query_coverage: float = 0.0
    fact_recall: Optional[float] = None
    digit_recall: float = 1.0
    validity: float = 0.0
    tokens_prompt: int = 0
    tokens_completion_est: int = DEFAULT_COMPLETION_TOKENS
    processing_speed_tok_s: Optional[float] = None
    cost_claude_usd: float = 0.0
    cost_groq_usd: float = 0.0
    cost_identity_claude_usd: Optional[float] = None
    cost_saved_vs_identity_usd: Optional[float] = None
    timings: StageTimings = field(default_factory=StageTimings)
    llm_called: bool = False
    worth_it: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["timings"] = self.timings.as_dict()
        return payload


def build_eval(
    *,
    policy_id: str,
    original: str,
    compressed: str,
    question: str = "",
    must_keep: list | None = None,
    tokens_received: int | None = None,
    tokens_reduced_to: int | None = None,
    tokens_prompt: int | None = None,
    tokens_completion: int | None = None,
    identity_tokens_prompt: int | None = None,
    retrieve_ms: int = 0,
    reduce_ms: int = 0,
    llm_ms: int = 0,
    llm_called: bool = False,
    provider: str = DEFAULT_PROVIDER,
) -> TechniqueEval:
    orig = original or ""
    comp = compressed or ""
    received = int(tokens_received if tokens_received is not None else count_tokens(orig))
    reduced = int(tokens_reduced_to if tokens_reduced_to is not None else count_tokens(comp))
    prompt = int(tokens_prompt if tokens_prompt is not None else reduced)
    completion = int(
        tokens_completion if tokens_completion is not None else DEFAULT_COMPLETION_TOKENS
    )
    qcov = query_coverage(question, comp) if question else 0.0
    frecall = fact_recall(must_keep or [], orig, comp) if must_keep else None
    drecall = digit_recall(orig, comp)
    val = validity(qcov, frecall)
    claude = cost_usd(prompt, completion, provider="claude_sonnet")
    groq = cost_usd(prompt, completion, provider="groq_llama70")
    ident_cost = None
    saved = None
    if identity_tokens_prompt is not None:
        ident = cost_usd(
            int(identity_tokens_prompt), completion, provider="claude_sonnet"
        )
        ident_cost = ident["usd_total"]
        saved = round(ident_cost - claude["usd_total"], 8)

    reduce_done = retrieve_ms + reduce_ms
    llm_send = reduce_done
    answer_from_t0 = retrieve_ms + reduce_ms + llm_ms
    speed = None
    if reduce_ms > 0:
        speed = round(received / (float(reduce_ms) / 1000.0), 2)
    timings = StageTimings(
        retrieve_ms=int(retrieve_ms),
        reduce_ms=int(reduce_ms),
        reduce_done_from_t0_ms=int(reduce_done),
        llm_send_from_t0_ms=int(llm_send),
        llm_ms=int(llm_ms),
        answer_from_t0_ms=int(answer_from_t0),
        llm_timed=bool(llm_called),
    )
    eval_row = TechniqueEval(
        policy_id=policy_id,
        tokens_received=received,
        tokens_reduced_to=reduced,
        tokens_cut=max(0, received - reduced),
        chars_received=len(orig),
        chars_reduced_to=len(comp),
        reduction=reduction(received, reduced),
        query_coverage=qcov,
        fact_recall=frecall,
        digit_recall=drecall,
        validity=val,
        tokens_prompt=prompt,
        tokens_completion_est=completion,
        processing_speed_tok_s=speed,
        cost_claude_usd=claude["usd_total"],
        cost_groq_usd=groq["usd_total"],
        cost_identity_claude_usd=ident_cost,
        cost_saved_vs_identity_usd=saved,
        timings=timings,
        llm_called=bool(llm_called),
    )
    eval_row.worth_it = judge_worth(eval_row)
    return eval_row


def judge_worth(row: TechniqueEval) -> dict[str, Any]:
    """Heurística para el capítulo de discusión. No es un resultado de Likert."""
    notes: list[str] = []
    fact = row.fact_recall if row.fact_recall is not None else row.validity
    keeps_facts = fact is not None and fact >= 0.85
    keeps_digits = row.digit_recall >= 0.5
    saves = (row.cost_saved_vs_identity_usd or 0.0) > 0
    cheap_s5 = row.timings.reduce_ms <= 200
    if keeps_facts:
        notes.append("Conserva la mayoría de los hechos must_keep.")
    else:
        notes.append("Pierde hechos del trámite (fact_recall < 0.85).")
    if not keeps_digits:
        notes.append("Pierde más de la mitad de los dígitos (horarios/aranceles).")
    if saves:
        notes.append("El prompt sale más barato que identity (mismo completion estimado).")
    else:
        notes.append("No ahorra costo de prompt frente a identity.")
    if not cheap_s5:
        notes.append(f"S5 aislado tardó {row.timings.reduce_ms} ms.")
    worth = bool(keeps_facts and keeps_digits and saves)
    return {
        "worth_compressing": worth,
        "keeps_facts": keeps_facts,
        "keeps_digits": keeps_digits,
        "saves_vs_identity": saves,
        "notes": notes,
        "provider_for_price": DEFAULT_PROVIDER,
    }


def conclusions_from_aggregates(per_policy: list[dict[str, Any]]) -> list[str]:
    """Frases para el análisis posterior (no sustituyen el capítulo humano)."""
    if not per_policy:
        return []
    by_id = {str(row.get("id") or row.get("policy_id")): row for row in per_policy}
    lines: list[str] = []
    identity = by_id.get("identity")
    truncate = by_id.get("truncate_chars")
    if identity and truncate:
        lines.append(
            "identity no reduce tokens; truncate (ElMisio) reduce pero suele "
            "perder dígitos. Las demás políticas se leen contra esas dos anclas."
        )
    ranked = sorted(
        per_policy,
        key=lambda r: (-float(r.get("mean_validity") or 0), -float(r.get("mean_reduction") or 0)),
    )
    best_quality = next((r for r in ranked if r.get("id") != "identity"), None)
    if best_quality:
        lines.append(
            f"Mejor validez entre las que comprimen: {best_quality.get('id')} "
            f"(validez={float(best_quality.get('mean_validity') or 0):.3f})."
        )
    cheapest = min(
        (r for r in per_policy if r.get("mean_cost_claude_usd") is not None),
        key=lambda r: float(r["mean_cost_claude_usd"]),
        default=None,
    )
    if cheapest:
        lines.append(
            f"Menor costo de prompt estimado (Claude): {cheapest.get('id')} "
            f"(USD {float(cheapest.get('mean_cost_claude_usd') or 0):.6f}/turno)."
        )
    slow = max(per_policy, key=lambda r: float(r.get("mean_reduce_ms") or 0), default=None)
    if slow:
        lines.append(
            f"S5 más lento (media reduce_ms): {slow.get('id')} "
            f"({float(slow.get('mean_reduce_ms') or 0):.0f} ms)."
        )
    if identity:
        ident_ms = float(identity.get("mean_answer_from_t0_ms") or 0)
        ident_cost = float(identity.get("mean_cost_claude_usd") or 0)
        lines.append(
            f"Ancla identity: ~{ident_ms:.0f} ms t=0→respuesta (LLM estimado) y "
            f"USD {ident_cost:.6f}/turno Claude. El retrieve S4 es compartido; "
            "lo que cambia por técnica es reduce_ms + llm_ms."
        )
    if truncate:
        t_digits = float(truncate.get("mean_digit_recall") or 0)
        t_saved = float(truncate.get("mean_cost_saved_vs_identity_usd") or 0)
        lines.append(
            f"truncate_chars (ElMisio) recorta barato (ahorro ~USD {t_saved:.6f} vs identity) "
            f"pero digit_recall media={t_digits:.2f}: el precio de reducir no es solo USD, "
            "es perder horarios y aranceles."
        )
    worthiest = max(
        (r for r in per_policy if r.get("id") not in {"identity"}),
        key=lambda r: float(r.get("worth_compressing_share") or 0),
        default=None,
    )
    if worthiest is not None:
        share = float(worthiest.get("worth_compressing_share") or 0)
        lines.append(
            f"Mayor fracción 'vale comprimir' (hechos+dígitos+ahorro USD): "
            f"{worthiest.get('id')} ({share:.0%} de ítems)."
        )
    fastest_s5 = min(
        (r for r in per_policy if float(r.get("mean_reduce_ms") or 0) > 0),
        key=lambda r: float(r.get("mean_reduce_ms") or 0),
        default=None,
    )
    if slow and fastest_s5:
        s5_slow = float(slow.get("mean_reduce_ms") or 0)
        llm_slow = float(slow.get("mean_llm_ms") or 0)
        if llm_slow and s5_slow < 0.25 * llm_slow:
            lines.append(
                "El costo procesacional de S5 (reduce_ms) es chico frente al tiempo "
                "estimado del LLM: el cuello de botella del turno es S6, no comprimir."
            )
        elif s5_slow >= 200:
            lines.append(
                "Alguna técnica tarda ≥200 ms en S5: hay que pesar si ese delay "
                "se justifica con el ahorro de USD y la validez."
            )
    lines.append(
        "Vale la pena comprimir si se ahorra USD vs identity y fact_recall y "
        "digit_recall se mantienen altos. Si el cap ciego gana en tokens pero "
        "pierde números, no conviene como política ciudadana."
    )
    return lines
