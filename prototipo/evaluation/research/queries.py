"""Consultas Python (sin HTTP) para hipótesis P1 / P2 / P3.

Abren sesión vía ``get_store()`` si no reciben ``session``.
Los dicts son JSON-serializables.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from prototipo.data.db.models import LabCompareArm, LabCompareRun, LabRagasScore
from prototipo.data.db.ragas_repo import list_scores, score_out
from prototipo.evaluation.research.formulas import (
    delta_t_neto_ms,
    semantic_retention_index,
    spearman_rho,
    weighted_ragas,
)
from prototipo.evaluation.research.instance import derive_instance_metrics, lookup_gold_answer

IDENTITY_ID = "identity"


@contextmanager
def _session_scope(session: Optional[Session] = None) -> Iterator[Session]:
    if session is not None:
        yield session
        return
    from prototipo.lab.store import get_store

    store = get_store()
    with store._factory() as sess:
        yield sess


def _mean(values: list[float]) -> Optional[float]:
    if not values:
        return None
    return sum(values) / len(values)


def _ms_to_s(ms: Any) -> Optional[float]:
    if ms is None:
        return None
    try:
        return round(float(ms) / 1000.0, 4)
    except (TypeError, ValueError):
        return None


def _has_telemetry(row: dict[str, Any]) -> bool:
    return any(
        row.get(key) is not None
        for key in ("t_comp_ms", "t_inf_ms", "t_total_ms", "tokens_pre", "tokens_post")
    )


def _instance_view(row: dict[str, Any]) -> dict[str, Any]:
    """Vista de instancia: Q, C_ret, C_comp, R, GT + telemetría/RAGAS/derivados."""
    item = derive_instance_metrics(dict(row))
    item["Q"] = item.get("question")
    item["C_ret"] = item.get("retrieved_context")
    item["C_comp"] = item.get("compressed_context")
    item["R"] = item.get("answer")
    item["GT"] = item.get("gold_answer")
    return item


def list_instances(
    *,
    technique_id: Optional[str] = None,
    run_id: Optional[str] = None,
    query_hash: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 500,
    offset: int = 0,
    session: Optional[Session] = None,
) -> dict[str, Any]:
    """{schema, n, items: [instance_out...]}."""
    with _session_scope(session) as sess:
        items = list_scores(
            sess,
            technique_id=technique_id,
            run_id=run_id,
            status=status,
            query_hash_value=query_hash,
            limit=limit,
            offset=offset,
        )
    views = [_instance_view(item) for item in items]
    return {
        "schema": "tesis.research.instances.v1",
        "n": len(views),
        "items": views,
    }


def _load_score_dicts(
    sess: Session,
    *,
    technique_id: Optional[str] = None,
    limit: int = 5000,
) -> list[dict[str, Any]]:
    stmt = select(LabRagasScore)
    if technique_id:
        stmt = stmt.where(LabRagasScore.technique_id == technique_id)
    stmt = stmt.order_by(LabRagasScore.at.asc(), LabRagasScore.score_id.asc())
    stmt = stmt.limit(max(1, min(int(limit or 5000), 20_000)))
    return [derive_instance_metrics(score_out(row)) for row in sess.scalars(stmt).all()]


def p1_faithfulness_vs_compression(
    *,
    technique_id: Optional[str] = None,
    limit: int = 5000,
    session: Optional[Session] = None,
) -> dict[str, Any]:
    """Pregunta 1: fidelidad vs %CR, con IRS apareado a identity."""
    with _session_scope(session) as sess:
        rows = _load_score_dicts(sess, technique_id=None, limit=limit)

    identity_by_hash: dict[str, dict[str, Any]] = {}
    identity_by_run: dict[str, dict[str, Any]] = {}
    for row in rows:
        if (row.get("technique_id") or IDENTITY_ID) != IDENTITY_ID:
            continue
        qh = str(row.get("query_hash") or "")
        if qh:
            identity_by_hash[qh] = row
        rid = str(row.get("run_id") or "")
        if rid:
            identity_by_run[rid] = row

    def _identity_for(row: dict[str, Any]) -> Optional[dict[str, Any]]:
        qh = str(row.get("query_hash") or "")
        if qh and qh in identity_by_hash:
            return identity_by_hash[qh]
        rid = str(row.get("run_id") or "")
        if rid and rid in identity_by_run:
            return identity_by_run[rid]
        return None

    scoped = [
        row
        for row in rows
        if technique_id is None or row.get("technique_id") == technique_id
    ]

    points: list[dict[str, Any]] = []
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in scoped:
        irs = semantic_retention_index(
            row.get("faithfulness"),
            (_identity_for(row) or {}).get("faithfulness"),
        )
        row["irs"] = irs
        points.append(
            {
                "technique_id": row.get("technique_id"),
                "cr_pct": row.get("cr_pct"),
                "faithfulness": row.get("faithfulness"),
                "query_hash": row.get("query_hash"),
                "run_id": row.get("run_id"),
                "irs": irs,
            }
        )
        tid = str(row.get("technique_id") or IDENTITY_ID)
        buckets.setdefault(tid, []).append(row)

    by_technique: list[dict[str, Any]] = []
    for tid, items in sorted(buckets.items()):
        by_technique.append(
            {
                "technique_id": tid,
                "mean_cr_pct": _mean(
                    [float(r["cr_pct"]) for r in items if r.get("cr_pct") is not None]
                ),
                "mean_faithfulness": _mean(
                    [
                        float(r["faithfulness"])
                        for r in items
                        if r.get("faithfulness") is not None
                    ]
                ),
                "mean_irs": _mean(
                    [float(r["irs"]) for r in items if r.get("irs") is not None]
                ),
                "n": len(items),
            }
        )

    id_items = buckets.get(IDENTITY_ID) or [
        r for r in rows if (r.get("technique_id") or IDENTITY_ID) == IDENTITY_ID
    ]
    identity_baseline = {
        "technique_id": IDENTITY_ID,
        "mean_cr_pct": _mean(
            [float(r["cr_pct"]) for r in id_items if r.get("cr_pct") is not None]
        ),
        "mean_faithfulness": _mean(
            [float(r["faithfulness"]) for r in id_items if r.get("faithfulness") is not None]
        ),
        "mean_irs": _mean([float(r["irs"]) for r in id_items if r.get("irs") is not None])
        if id_items and any(r.get("irs") is not None for r in id_items)
        else None,
        "n": len(id_items),
    }

    return {
        "schema": "tesis.research.p1.v1",
        "points": points,
        "by_technique": by_technique,
        "identity_baseline": identity_baseline,
    }


def p2_latency_cost_table(
    *,
    session: Optional[Session] = None,
) -> dict[str, Any]:
    """Pregunta 2. Tabla comparativa vs identity (línea base cr_pct=0, delta=0)."""
    with _session_scope(session) as sess:
        rows = _load_score_dicts(sess, limit=20_000)

    usable = [
        row
        for row in rows
        if row.get("status") == "ready" or _has_telemetry(row)
    ]
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in usable:
        buckets.setdefault(str(row.get("technique_id") or IDENTITY_ID), []).append(row)

    id_items = buckets.get(IDENTITY_ID) or []
    id_t_total = _mean(
        [float(r["t_total_ms"]) for r in id_items if r.get("t_total_ms") is not None]
    )

    def _row_for(tid: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        t_comp = _mean(
            [float(r["t_comp_ms"]) for r in items if r.get("t_comp_ms") is not None]
        )
        t_inf = _mean(
            [float(r["t_inf_ms"]) for r in items if r.get("t_inf_ms") is not None]
        )
        t_total = _mean(
            [float(r["t_total_ms"]) for r in items if r.get("t_total_ms") is not None]
        )
        cr = _mean([float(r["cr_pct"]) for r in items if r.get("cr_pct") is not None])
        oh = _mean([float(r["oh_pct"]) for r in items if r.get("oh_pct") is not None])
        delta_c = _mean(
            [float(r["delta_cost_usd"]) for r in items if r.get("delta_cost_usd") is not None]
        )
        if tid == IDENTITY_ID:
            return {
                "pipeline": tid,
                "t_comp_s": _ms_to_s(t_comp),
                "t_inf_s": _ms_to_s(t_inf),
                "t_total_s": _ms_to_s(t_total),
                "cr_pct": 0.0,
                "delta_c_usd": 0.0,
                "overhead_pct": oh if oh is not None else 0.0,
                "delta_t_neto_s": 0.0,
                "n": len(items),
            }
        delta_t = (
            delta_t_neto_ms(id_t_total, t_total)
            if id_t_total is not None and t_total is not None
            else None
        )
        return {
            "pipeline": tid,
            "t_comp_s": _ms_to_s(t_comp),
            "t_inf_s": _ms_to_s(t_inf),
            "t_total_s": _ms_to_s(t_total),
            "cr_pct": cr,
            "delta_c_usd": delta_c,
            "overhead_pct": oh,
            "delta_t_neto_s": _ms_to_s(delta_t) if delta_t is not None else None,
            "n": len(items),
        }

    table_rows = [_row_for(IDENTITY_ID, id_items)]
    for tid in sorted(k for k in buckets if k != IDENTITY_ID):
        table_rows.append(_row_for(tid, buckets[tid]))

    return {
        "schema": "tesis.research.p2.v1",
        "identity_id": IDENTITY_ID,
        "rows": table_rows,
    }


def _human_score(stat: dict[str, Any]) -> Optional[float]:
    """win_rate si existe; si no, likert_mean. None si no hay Likert aún."""
    win = stat.get("win_rate")
    if win is not None:
        try:
            return float(win)
        except (TypeError, ValueError):
            pass
    likert = stat.get("likert_mean")
    if likert is None:
        likert = stat.get("likertMean")
    if likert is None:
        return None
    try:
        return float(likert)
    except (TypeError, ValueError):
        return None


def _rank_desc(values: list[Optional[float]]) -> list[Optional[float]]:
    """Rango 1 = mejor (valor más alto). Empates: promedio. None se omite del ranking."""
    indexed = [(i, v) for i, v in enumerate(values) if v is not None]
    ranks: list[Optional[float]] = [None] * len(values)
    if not indexed:
        return ranks
    indexed.sort(key=lambda pair: pair[1], reverse=True)
    i = 0
    n = len(indexed)
    while i < n:
        j = i + 1
        while j < n and indexed[j][1] == indexed[i][1]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg
        i = j
    return ranks


def p3_human_vs_ragas(
    *,
    session: Optional[Session] = None,
) -> dict[str, Any]:
    """Pregunta 3. Ranking RAGAS ponderado vs ranking humano (win_rate / Likert)."""
    with _session_scope(session) as sess:
        rows = _load_score_dicts(sess, limit=20_000)

    ragas_buckets: dict[str, list[float]] = {}
    for row in rows:
        if row.get("status") != "ready":
            continue
        wr = weighted_ragas(
            row.get("faithfulness"),
            row.get("answer_relevancy"),
            row.get("context_precision"),
        )
        if wr is None:
            continue
        tid = str(row.get("technique_id") or IDENTITY_ID)
        ragas_buckets.setdefault(tid, []).append(wr)

    human_by_id: dict[str, dict[str, Any]] = {}
    try:
        from prototipo.lab.stats import method_stats
        from prototipo.lab.store import get_store

        snap = get_store().snapshot()
        for stat in method_stats(snap):
            mid = str(stat.get("method_id") or "")
            if mid:
                human_by_id[mid] = stat
    except Exception:
        human_by_id = {}

    technique_ids = sorted(set(ragas_buckets) | set(human_by_id))
    ranks: list[dict[str, Any]] = []
    ragas_scores: list[Optional[float]] = []
    human_scores: list[Optional[float]] = []
    for tid in technique_ids:
        mean_wr = _mean(ragas_buckets.get(tid) or [])
        stat = human_by_id.get(tid) or {}
        win = stat.get("win_rate")
        likert = stat.get("likert_mean")
        if likert is None:
            likert = stat.get("likertMean")
        ranks.append(
            {
                "technique_id": tid,
                "ragas_rank": None,
                "human_rank": None,
                "mean_weighted_ragas": mean_wr,
                "win_rate": win,
                "likert_mean": likert,
            }
        )
        ragas_scores.append(mean_wr)
        human_scores.append(_human_score(stat))

    ragas_rank = _rank_desc(ragas_scores)
    human_rank = _rank_desc(human_scores)
    for index, item in enumerate(ranks):
        item["ragas_rank"] = ragas_rank[index]
        item["human_rank"] = human_rank[index]

    paired_r: list[float] = []
    paired_h: list[float] = []
    for item in ranks:
        if item["ragas_rank"] is None or item["human_rank"] is None:
            continue
        paired_r.append(float(item["ragas_rank"]))
        paired_h.append(float(item["human_rank"]))
    rho = spearman_rho(paired_r, paired_h)

    return {
        "schema": "tesis.research.p3.v1",
        "n_techniques": len(ranks),
        "spearman_rho": rho,
        "ranks": ranks,
    }


def audit_card(
    compare_run_id: str,
    *,
    session: Optional[Session] = None,
) -> Optional[dict[str, Any]]:
    """Ficha admin de una prueba A/B (labels desde lab_compare_arms o order_index)."""
    rid = (compare_run_id or "").strip()
    if not rid:
        return None

    with _session_scope(session) as sess:
        run = sess.get(LabCompareRun, rid)
        arms = list(run.arms) if run is not None else []
        if run is None:
            arms = list(
                sess.scalars(
                    select(LabCompareArm)
                    .where(LabCompareArm.run_id == rid)
                    .order_by(LabCompareArm.position)
                ).all()
            )
        scores = [
            derive_instance_metrics(score_out(row))
            for row in sess.scalars(
                select(LabRagasScore).where(
                    (LabRagasScore.compare_run_id == rid) | (LabRagasScore.run_id == rid)
                )
            ).all()
        ]

    if run is None and not scores and not arms:
        return None

    by_tech = {str(s.get("technique_id") or ""): s for s in scores}
    question = (run.query if run is not None else "") or (
        scores[0].get("question") if scores else ""
    )
    winner_id = run.winner_id if run is not None else None
    choice = run.choice if run is not None else None

    gold = lookup_gold_answer(question) if question else None
    tramite = None
    if question:
        try:
            from prototipo.lab.seed import GOLD

            for item in GOLD:
                if item.get("prompt") == question:
                    tramite = item.get("category")
                    break
        except Exception:
            tramite = None

    options: list[dict[str, Any]] = []
    if arms:
        for arm in arms:
            tech = arm.technique_id
            score = by_tech.get(tech) or {}
            label = arm.label or ""
            preview = (arm.answer or score.get("answer") or "")[:240]
            options.append(
                _audit_option(
                    label=label,
                    technique_id=tech,
                    score=score,
                    answer_preview=preview,
                    preferred=bool(
                        (winner_id and winner_id == tech)
                        or (choice and choice == label)
                    ),
                )
            )
    else:
        ordered = sorted(scores, key=lambda s: int(s.get("order_index") or 0))
        for index, score in enumerate(ordered):
            label = chr(65 + index) if index < 26 else str(index)
            options.append(
                _audit_option(
                    label=label,
                    technique_id=str(score.get("technique_id") or ""),
                    score=score,
                    answer_preview=str(score.get("answer") or "")[:240],
                    preferred=bool(winner_id and winner_id == score.get("technique_id")),
                )
            )

    return {
        "schema": "tesis.research.audit_card.v1",
        "compare_run_id": rid,
        "question": question,
        "tramite": tramite,
        "gold_answer": gold,
        "options": options,
    }


def _audit_option(
    *,
    label: str,
    technique_id: str,
    score: dict[str, Any],
    answer_preview: str,
    preferred: bool,
) -> dict[str, Any]:
    return {
        "label": label,
        "technique_id": technique_id,
        "faithfulness": score.get("faithfulness"),
        "answer_relevancy": score.get("answer_relevancy"),
        "context_precision": score.get("context_precision"),
        "tokens_post": score.get("tokens_post"),
        "cr_pct": score.get("cr_pct"),
        "t_total_s": _ms_to_s(score.get("t_total_ms")),
        "t_comp_s": _ms_to_s(score.get("t_comp_ms")),
        "t_inf_s": _ms_to_s(score.get("t_inf_ms")),
        "likert_mean": score.get("likert_mean"),
        "preferred": preferred,
        "answer_preview": answer_preview,
    }
