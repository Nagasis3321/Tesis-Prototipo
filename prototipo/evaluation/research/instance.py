"""Instancia de evaluación: C_ret, GT y derivados de telemetría."""

from __future__ import annotations

from typing import Any, Optional

from prototipo.core.context import CandidateSet, Chunk
from prototipo.evaluation.cost_model import PROVIDERS
from prototipo.evaluation.research.formulas import (
    compression_rate_pct,
    delta_cost_usd,
    overhead_pct,
    remaining_ratio,
    t_total_ms,
)

_CLAUDE = PROVIDERS["claude_sonnet"]
_PIN = float(_CLAUDE["usd_per_m_input"])
_POUT = float(_CLAUDE["usd_per_m_output"])


def retrieved_texts(candidates) -> list[str]:
    """Lista de textos de chunks S4 (C_ret).

    Acepta CandidateSet, list[Chunk], list[dict] con 'text', o list[str].
    """
    if candidates is None:
        return []
    if isinstance(candidates, CandidateSet):
        return [text for text in candidates.texts() if text]
    inner = getattr(candidates, "candidates", None)
    if inner is not None and inner is not candidates:
        return retrieved_texts(inner)
    if hasattr(candidates, "chunks") and not isinstance(candidates, list):
        return retrieved_texts(list(getattr(candidates, "chunks") or []))
    if not isinstance(candidates, list):
        return []
    out: list[str] = []
    for item in candidates:
        if isinstance(item, str):
            if item:
                out.append(item)
        elif isinstance(item, Chunk):
            if item.text:
                out.append(item.text)
        elif isinstance(item, dict):
            text = item.get("text")
            if text:
                out.append(str(text))
    return out


def _gold_rows_from_db() -> Optional[list[dict[str, Any]]]:
    """Lee LabGoldQuery si el store está disponible. None si no hay filas o falla."""
    try:
        from sqlalchemy import select

        from prototipo.data.db.models import LabGoldQuery
        from prototipo.lab import store as lab_store

        store = lab_store._store
        if store is None:
            return None
        with store._factory() as session:
            rows = session.scalars(
                select(LabGoldQuery).order_by(LabGoldQuery.position, LabGoldQuery.gold_id)
            ).all()
            if not rows:
                return None
            return [
                {
                    "id": row.gold_id,
                    "gold_id": row.gold_id,
                    "prompt": row.prompt,
                    "gold_answer": row.gold_answer or "",
                    "expected_hint": row.expected_hint or "",
                }
                for row in rows
            ]
    except Exception:
        return None


def _gold_rows_from_seed() -> list[dict[str, Any]]:
    from prototipo.lab.seed import GOLD

    return [dict(item) for item in GOLD]


def lookup_gold_answer(
    question: str,
    gold_rows: Optional[list[dict]] = None,
) -> Optional[str]:
    """Match exacto o query_hash contra banco gold. Campo canónico: gold_answer.

    Fallback: ``expected_hint`` SOLO si ``gold_answer`` está vacío (el hint no es
    una respuesta curada; sirve de GT mínimo cuando el banco aún no tiene texto).
    Si ``gold_rows`` es None, lee LabGoldQuery + seed; si la DB no está, usa
    ``lab.seed.GOLD`` sin abrir sesión.
    """
    from prototipo.data.ledger import query_hash

    q = (question or "").strip()
    if not q:
        return None
    rows = gold_rows
    if rows is None:
        rows = _gold_rows_from_db() or _gold_rows_from_seed()
    qh = query_hash(q)
    for row in rows or []:
        prompt = str(row.get("prompt") or row.get("question") or "").strip()
        gold_id = str(row.get("id") or row.get("gold_id") or "").strip()
        row_hash = str(row.get("query_hash") or "")
        if prompt:
            from prototipo.data.ledger import query_hash as _qh

            row_hash = row_hash or _qh(prompt)
        if not (prompt == q or row_hash == qh or gold_id == q or gold_id.upper() == q.upper()):
            continue
        answer = str(row.get("gold_answer") or "").strip()
        if answer:
            return answer
        # Fallback documentado: hint solo si no hay gold_answer.
        hint = str(row.get("expected_hint") or "").strip()
        return hint or None
    return None


def derive_instance_metrics(record: dict) -> dict:
    """Enriquece el record con %CR, ratio restante, T_total, %OH y costos Claude.

    Lee ``tokens_pre`` / ``tokens_post``, ``t_comp_ms``, ``t_inf_ms``,
    ``tokens_out``, ``cost_aux_usd``. No pisa la rama RAGAS ni sus tres scores.
    Devuelve el mismo dict.
    """
    tokens_base = record.get("tokens_pre")
    tokens_comp = record.get("tokens_post")
    t_comp = record.get("t_comp_ms")
    t_inf = record.get("t_inf_ms")
    tokens_out = record.get("tokens_out")
    try:
        cost_aux = float(record.get("cost_aux_usd") or 0.0)
    except (TypeError, ValueError):
        cost_aux = 0.0

    record["cr_pct"] = compression_rate_pct(tokens_base, tokens_comp)
    record["remaining_ratio"] = remaining_ratio(tokens_base, tokens_comp)
    if t_comp is not None and t_inf is not None:
        record["t_total_ms"] = t_total_ms(t_comp, t_inf)
    record["oh_pct"] = overhead_pct(t_comp, record.get("t_total_ms"))
    record["cost_aux_usd"] = cost_aux

    identity_usd = None
    pipeline_usd = None
    try:
        if tokens_base is not None and tokens_comp is not None:
            base = max(0, int(tokens_base))
            comp = max(0, int(tokens_comp))
            out = max(0, int(tokens_out or 0))
            identity_usd = (base * _PIN + out * _POUT) / 1_000_000.0
            pipeline_usd = (comp * _PIN + out * _POUT) / 1_000_000.0 + cost_aux
            record["cost_identity_claude_usd"] = identity_usd
            record["cost_claude_usd"] = pipeline_usd
            record["delta_cost_usd"] = delta_cost_usd(
                tokens_base=base,
                tokens_comp=comp,
                tokens_out=out,
                usd_per_m_in=_PIN,
                usd_per_m_out=_POUT,
                cost_aux_usd=cost_aux,
            )
        else:
            record.setdefault("cost_identity_claude_usd", None)
            record.setdefault("cost_claude_usd", record.get("cost_claude_usd"))
            record.setdefault("delta_cost_usd", None)
    except (TypeError, ValueError):
        record.setdefault("cost_identity_claude_usd", None)
        record.setdefault("delta_cost_usd", None)

    return record
