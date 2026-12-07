"""HTTP tesista: consume `evaluation.research.queries` (P1/P2/P3 + auditoría).

Si el paquete research todavía no está, responde schemas vacíos (200) para no
romper el laboratorio. No reimplementa las fórmulas oficiales.
"""

from __future__ import annotations

import csv
import io
import logging
from typing import Any, Optional

from fastapi import APIRouter, Query

from prototipo.core.api_errors import api_error

_LOG = logging.getLogger(__name__)

SCHEMA_INDEX = "tesis.research.index.v1"
SCHEMA_P1 = "tesis.research.p1.v1"
SCHEMA_P2 = "tesis.research.p2.v1"
SCHEMA_P3 = "tesis.research.p3.v1"
SCHEMA_INSTANCES = "tesis.research.instances.v1"
SCHEMA_AUDIT = "tesis.research.audit.v1"

try:
    from prototipo.evaluation.research.queries import (
        audit_card,
        list_instances,
        p1_faithfulness_vs_compression,
        p2_latency_cost_table,
        p3_human_vs_ragas,
    )

    RESEARCH_READY = True
except ImportError:  # el otro agente todavía no publicó el paquete
    RESEARCH_READY = False
    audit_card = None  # type: ignore[assignment]
    list_instances = None  # type: ignore[assignment]
    p1_faithfulness_vs_compression = None  # type: ignore[assignment]
    p2_latency_cost_table = None  # type: ignore[assignment]
    p3_human_vs_ragas = None  # type: ignore[assignment]

router = APIRouter()


def _empty_p1() -> dict[str, Any]:
    return {
        "schema": SCHEMA_P1,
        "points": [],
        "by_technique": [],
        "identity_baseline": None,
    }


def _empty_p2() -> dict[str, Any]:
    return {"schema": SCHEMA_P2, "rows": []}


def _empty_p3() -> dict[str, Any]:
    return {"schema": SCHEMA_P3, "spearman_rho": None, "ranks": []}


def _empty_instances() -> dict[str, Any]:
    return {"schema": SCHEMA_INSTANCES, "rows": [], "n": 0, "limit": 0, "offset": 0}


def _mean(values: list[float]) -> Optional[float]:
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def _cr_pct(pre: Any, post: Any) -> Optional[float]:
    try:
        from prototipo.evaluation.research.formulas import compression_rate_pct

        return compression_rate_pct(pre, post)
    except Exception:
        try:
            before = float(pre)
            after = float(post)
        except (TypeError, ValueError):
            return None
        if before <= 0:
            return None
        return round((1.0 - after / before) * 100.0, 2)


def _store_rows(
    *,
    technique_id: Optional[str] = None,
    run_id: Optional[str] = None,
    query_hash: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
) -> list[dict[str, Any]]:
    from prototipo.lab.store import get_store

    rows = get_store().list_ragas(
        technique_id=technique_id,
        run_id=run_id,
        status=status,
        limit=max(limit + offset, limit),
        offset=0,
    )
    if query_hash:
        wanted = str(query_hash)
        rows = [row for row in rows if str(row.get("query_hash") or "") == wanted]
    return rows[offset : offset + limit]


def _fallback_instances(
    *,
    technique_id: Optional[str] = None,
    run_id: Optional[str] = None,
    query_hash: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    rows = _store_rows(
        technique_id=technique_id,
        run_id=run_id,
        query_hash=query_hash,
        status=status,
        limit=limit,
        offset=offset,
    )
    out = []
    for row in rows:
        extras = row.get("extras") if isinstance(row.get("extras"), dict) else {}
        out.append(
            {
                "user_input": row.get("question") or "",
                "question": row.get("question") or "",
                "retrieved_context": extras.get("retrieved_context") or "",
                "compressed_context": row.get("compressed_context") or "",
                "answer": row.get("answer") or "",
                "gold_answer": row.get("gold_answer") or "",
                "technique_id": row.get("technique_id"),
                "run_id": row.get("run_id"),
                "query_hash": row.get("query_hash"),
                "status": row.get("status"),
                "ragas": row.get("ragas") or {},
                "tokens_pre": row.get("tokens_pre"),
                "tokens_post": row.get("tokens_post"),
                "tokens_in": row.get("tokens_in"),
                "tokens_out": row.get("tokens_out"),
                "t_comp_ms": row.get("t_comp_ms"),
                "t_inf_ms": row.get("t_inf_ms"),
                "cr_pct": _cr_pct(row.get("tokens_pre"), row.get("tokens_post")),
                "compare_run_id": row.get("compare_run_id"),
                "conversation_id": row.get("conversation_id"),
            }
        )
    return {
        "schema": SCHEMA_INSTANCES,
        "rows": out,
        "n": len(out),
        "limit": limit,
        "offset": offset,
    }


def _fallback_p1() -> dict[str, Any]:
    rows = _store_rows(limit=2000, offset=0)
    points: list[dict[str, Any]] = []
    by: dict[str, dict[str, Any]] = {}
    for row in rows:
        tid = str(row.get("technique_id") or "identity")
        cr = _cr_pct(row.get("tokens_pre"), row.get("tokens_post"))
        faith = row.get("faithfulness")
        points.append(
            {
                "technique_id": tid,
                "cr_pct": cr,
                "faithfulness": faith,
                "query_hash": row.get("query_hash"),
                "run_id": row.get("run_id"),
            }
        )
        bucket = by.setdefault(
            tid,
            {"technique_id": tid, "n": 0, "faithfulness": [], "cr_pct": [], "irs": None},
        )
        bucket["n"] += 1
        if isinstance(faith, (int, float)):
            bucket["faithfulness"].append(float(faith))
        if isinstance(cr, (int, float)):
            bucket["cr_pct"].append(float(cr))
    by_technique = []
    for tid, bucket in by.items():
        by_technique.append(
            {
                "technique_id": tid,
                "n": bucket["n"],
                "faithfulness": _mean(bucket["faithfulness"]),
                "cr_pct": _mean(bucket["cr_pct"]),
                "irs": bucket.get("irs"),
            }
        )
    identity = next((row for row in by_technique if row["technique_id"] == "identity"), None)
    return {
        "schema": SCHEMA_P1,
        "points": points,
        "by_technique": by_technique,
        "identity_baseline": identity,
    }


def _fallback_p2() -> dict[str, Any]:
    rows = _store_rows(limit=2000, offset=0)
    by: dict[str, dict[str, Any]] = {}
    for row in rows:
        tid = str(row.get("technique_id") or "identity")
        bucket = by.setdefault(
            tid,
            {"t_comp": [], "t_inf": [], "cr": [], "n": 0},
        )
        bucket["n"] += 1
        if row.get("t_comp_ms") is not None:
            bucket["t_comp"].append(float(row["t_comp_ms"]) / 1000.0)
        if row.get("t_inf_ms") is not None:
            bucket["t_inf"].append(float(row["t_inf_ms"]) / 1000.0)
        cr = _cr_pct(row.get("tokens_pre"), row.get("tokens_post"))
        if cr is not None:
            bucket["cr"].append(cr)
    out: list[dict[str, Any]] = []
    for tid, bucket in by.items():
        t_comp = _mean(bucket["t_comp"])
        t_inf = _mean(bucket["t_inf"])
        t_total = None
        if t_comp is not None or t_inf is not None:
            t_total = round((t_comp or 0.0) + (t_inf or 0.0), 4)
        out.append(
            {
                "pipeline": tid,
                "t_comp_s": t_comp,
                "t_inf_s": t_inf,
                "t_total_s": t_total,
                "cr_pct": _mean(bucket["cr"]),
                "delta_c_usd": None,
                "overhead_pct": None,
                "delta_t_neto_s": None,
                "n": bucket["n"],
            }
        )
    out.sort(key=lambda row: (0 if row["pipeline"] == "identity" else 1, str(row["pipeline"])))
    return {"schema": SCHEMA_P2, "rows": out}


def _fallback_p3() -> dict[str, Any]:
    rows = _store_rows(limit=2000, offset=0)
    techniques = sorted({str(row.get("technique_id") or "identity") for row in rows})
    ranks = [
        {
            "technique_id": tid,
            "rank_ragas": None,
            "rank_human": None,
            "win_rate": None,
            "likert": None,
        }
        for tid in techniques
    ]
    return {"schema": SCHEMA_P3, "spearman_rho": None, "ranks": ranks}


def _call_or_fallback(official, fallback, *args, **kwargs) -> dict[str, Any]:
    if official is None:
        return fallback(*args, **kwargs)
    payload = official(*args, **kwargs)
    if not isinstance(payload, dict):
        raise api_error("RESEARCH_QUERY_NOT_OBJECT")
    if payload.get("error") == "research_module_pending":
        raise api_error("RESEARCH_MODULE_PENDING")
    return payload


def _ensure_schema(payload: dict[str, Any], schema: str) -> dict[str, Any]:
    out = dict(payload)
    out.setdefault("schema", schema)
    return out


@router.get("/research")
def research_index() -> dict[str, Any]:
    return {
        "schema": SCHEMA_INDEX,
        "ready": RESEARCH_READY,
        "p1": {
            "path": "/v1/lab/research/p1",
            "titulo": "Compresión vs fidelidad",
            "hipotesis": (
                "P1: una mayor tasa de compresión (%CR) no debería derrumbar "
                "Faithfulness respecto de Identity (IRS / línea base)."
            ),
        },
        "p2": {
            "path": "/v1/lab/research/p2",
            "titulo": "Latencia, costo y overhead",
            "hipotesis": (
                "P2: el ahorro de tokens (ΔC) y el overhead de compresión "
                "compensan o no el tiempo neto frente a Identity."
            ),
        },
        "p3": {
            "path": "/v1/lab/research/p3",
            "titulo": "Humano vs RAGAS",
            "hipotesis": (
                "P3: el ranking humano (Likert / win-rate) correlaciona con el "
                "ranking RAGAS (Spearman ρ)."
            ),
        },
        "instances": {
            "path": "/v1/lab/research/instances",
            "titulo": "Instancias puntuadas",
            "descripcion": "Filas pregunta / contexto / respuesta / gold / RAGAS / telemetría.",
        },
        "audit": {
            "path": "/v1/lab/research/audit/{compare_run_id}",
            "titulo": "Ficha de auditoría A/B",
            "descripcion": "Una corrida compare con RAGAS, tokens, latencia y Likert.",
        },
        "dashboard": {
            "path": "/v1/lab/research/dashboard",
            "titulo": "Tablero de auditoría BI (5 vistas)",
            "descripcion": (
                "Filtros globales (organismo, complejidad, técnicas, Likert) "
                "y las cinco vistas de la memoria: trade-off, latencia, "
                "cuali-cuanti, tipología y recomendador de producción."
            ),
        },
        "docs": {
            "export": "/v1/lab/export/research.csv",
            "config": "/v1/lab/research/dashboard/config.json",
            "nota": "Las fórmulas viven en prototipo.evaluation.research; esta API solo las consume.",
        },
    }


@router.get("/research/instances")
def research_instances(
    technique_id: Optional[str] = None,
    run_id: Optional[str] = None,
    query_hash: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    def _fallback() -> dict[str, Any]:
        return _fallback_instances(
            technique_id=technique_id,
            run_id=run_id,
            query_hash=query_hash,
            status=status,
            limit=limit,
            offset=offset,
        )

    payload = _call_or_fallback(
        list_instances,
        _fallback,
        technique_id=technique_id,
        run_id=run_id,
        query_hash=query_hash,
        status=status,
        limit=limit,
        offset=offset,
    )
    out = _ensure_schema(payload, SCHEMA_INSTANCES)
    rows = out.get("rows")
    if rows is None:
        rows = out.get("instances") or out.get("items") or []
        out["rows"] = rows
    out.setdefault("n", len(rows) if isinstance(rows, list) else 0)
    return out


@router.get("/research/p1")
def research_p1() -> dict[str, Any]:
    payload = _call_or_fallback(p1_faithfulness_vs_compression, _fallback_p1)
    out = _ensure_schema(payload, SCHEMA_P1)
    out.setdefault("points", [])
    out.setdefault("by_technique", [])
    out.setdefault("identity_baseline", None)
    return out


@router.get("/research/p2")
def research_p2() -> dict[str, Any]:
    payload = _call_or_fallback(p2_latency_cost_table, _fallback_p2)
    out = _ensure_schema(payload, SCHEMA_P2)
    rows = list(out.get("rows") or [])
    rows.sort(key=lambda row: (0 if str(row.get("pipeline") or "") == "identity" else 1, str(row.get("pipeline") or "")))
    out["rows"] = rows
    return out


@router.get("/research/p3")
def research_p3() -> dict[str, Any]:
    payload = _call_or_fallback(p3_human_vs_ragas, _fallback_p3)
    out = _ensure_schema(payload, SCHEMA_P3)
    out.setdefault("spearman_rho", None)
    out.setdefault("ranks", [])
    return out


def _audit_from_store(compare_run_id: str) -> Optional[dict[str, Any]]:
    from prototipo.lab.store import get_store

    store = get_store()
    rows = store.list_ragas(run_id=compare_run_id, limit=50)
    if not rows:
        rows = [
            row
            for row in store.list_ragas(limit=500)
            if str(row.get("compare_run_id") or "") == str(compare_run_id)
        ]
    if not rows:
        return None
    rows = sorted(rows, key=lambda row: int(row.get("order_index") or 0))
    labels = "ABC"
    options = []
    for index, row in enumerate(rows[:3]):
        extras = row.get("extras") if isinstance(row.get("extras"), dict) else {}
        options.append(
            {
                "label": labels[index],
                "technique_id": row.get("technique_id"),
                "pipeline": row.get("technique_id"),
                "faithfulness": row.get("faithfulness"),
                "answer_relevancy": row.get("answer_relevancy"),
                "context_precision": row.get("context_precision"),
                "tokens_in": row.get("tokens_in"),
                "tokens_out": row.get("tokens_out"),
                "tokens_pre": row.get("tokens_pre"),
                "tokens_post": row.get("tokens_post"),
                "cr_pct": _cr_pct(row.get("tokens_pre"), row.get("tokens_post")),
                "t_comp_ms": row.get("t_comp_ms"),
                "t_inf_ms": row.get("t_inf_ms"),
                "likert": extras.get("likert"),
                "preferred": extras.get("preferred"),
                "answer": row.get("answer") or "",
            }
        )
    return {
        "schema": SCHEMA_AUDIT,
        "compare_run_id": compare_run_id,
        "question": rows[0].get("question") or "",
        "consulta": rows[0].get("question") or "",
        "options": options,
    }


def _resolve_conversation_run(conversation_id: str) -> str:
    from prototipo.lab.store import get_store

    matches = [
        row
        for row in get_store().list_ragas(limit=500)
        if str(row.get("conversation_id") or "") == str(conversation_id)
    ]
    if not matches:
        raise api_error("COMPARE_RUN_NOT_FOUND")
    matches.sort(key=lambda row: str(row.get("at") or ""), reverse=True)
    return str(matches[0].get("compare_run_id") or matches[0].get("run_id") or "")


@router.get("/research/audit/{compare_run_id}")
def research_audit(compare_run_id: str) -> dict[str, Any]:
    if audit_card is not None:
        try:
            card = audit_card(compare_run_id)
        except Exception as exc:
            _LOG.info("research: audit_card oficial no encontró %s (%s)", compare_run_id, exc)
            card = None
        if isinstance(card, dict) and card.get("error") not in {None, "not_found"}:
            if card.get("error") == "research_module_pending":
                raise api_error("RESEARCH_MODULE_PENDING")
        if isinstance(card, dict) and card and card.get("error") != "not_found":
            return _ensure_schema(card, SCHEMA_AUDIT)
    fallback = _audit_from_store(compare_run_id)
    if fallback is None:
        raise api_error("RESEARCH_AUDIT_FICHA_MISSING")
    return fallback


@router.get("/research/audit")
def research_audit_by_conversation(
    conversation_id: Optional[str] = None,
    compare_run_id: Optional[str] = None,
) -> dict[str, Any]:
    if compare_run_id:
        return research_audit(compare_run_id)
    if not conversation_id:
        raise api_error(
            "RESEARCH_COMPARE_ID_REQUIRED",
            message="Indicá compare_run_id o conversation_id.",
        )
    return research_audit(_resolve_conversation_run(conversation_id))


def _dashboard_kwargs(
    organismo: Optional[str],
    complexity: Optional[str],
    techniques: Optional[str],
    likert_min: Optional[float],
    likert_max: Optional[float],
    monthly_volume: int,
) -> dict[str, Any]:
    return {
        "organismo": organismo,
        "complexity": complexity,
        "techniques": techniques,
        "likert_min": likert_min,
        "likert_max": likert_max,
        "monthly_volume": monthly_volume,
    }


@router.get("/research/dashboard")
def research_dashboard(
    organismo: Optional[str] = None,
    complexity: Optional[str] = None,
    techniques: Optional[str] = None,
    likert_min: Optional[float] = Query(default=None),
    likert_max: Optional[float] = Query(default=None),
    monthly_volume: int = Query(default=50000, ge=1, le=5_000_000),
) -> dict[str, Any]:
    from prototipo.evaluation.research.dashboard import dashboard

    return dashboard(
        **_dashboard_kwargs(
            organismo, complexity, techniques, likert_min, likert_max, monthly_volume
        )
    )


@router.get("/research/dashboard/side-by-side")
def research_side_by_side(
    query_hash: Optional[str] = None,
    query_id: Optional[str] = None,
    techniques: Optional[str] = None,
) -> dict[str, Any]:
    from prototipo.evaluation.research.dashboard import side_by_side

    key = (query_hash or query_id or "").strip()
    if not key:
        raise api_error("RESEARCH_QUERY_HASH_REQUIRED")
    payload = side_by_side(key, techniques=techniques)
    if payload is None:
        raise api_error("RESEARCH_RUNS_NOT_FOUND")
    return payload


@router.get("/research/dashboard/consultations")
def research_consultations(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    users_only: bool = Query(default=False),
) -> dict[str, Any]:
    from prototipo.evaluation.research.dashboard import list_consultations

    return list_consultations(limit=limit, offset=offset, users_only=users_only)


@router.get("/research/dashboard/consultations/{consultation_id}")
def research_consultation_detail(consultation_id: str) -> dict[str, Any]:
    from prototipo.evaluation.research.dashboard import consultation_contexts

    key = (consultation_id or "").strip()
    if not key:
        raise api_error("RESEARCH_CONSULTATION_ID_REQUIRED")
    payload = consultation_contexts(key)
    if payload is None:
        raise api_error("RESEARCH_CONSULTATION_NOT_FOUND")
    return payload


@router.get("/research/dashboard/inspect/{score_id}")
def research_inspect(score_id: str) -> dict[str, Any]:
    from prototipo.evaluation.research.dashboard import inspect_instance

    payload = inspect_instance(score_id)
    if payload is None:
        raise api_error("RESEARCH_RAGAS_INSTANCE_NOT_FOUND")
    return payload


@router.get("/research/dashboard/config.json")
def research_pipeline_config(
    organismo: Optional[str] = None,
    complexity: Optional[str] = None,
    techniques: Optional[str] = None,
    likert_min: Optional[float] = Query(default=None),
    likert_max: Optional[float] = Query(default=None),
    monthly_volume: int = Query(default=50000, ge=1, le=5_000_000),
):
    from fastapi.responses import JSONResponse

    from prototipo.evaluation.research.dashboard import dashboard

    payload = dashboard(
        **_dashboard_kwargs(
            organismo, complexity, techniques, likert_min, likert_max, monthly_volume
        )
    )
    config = (payload.get("view5") or {}).get("pipeline_config") or {}
    return JSONResponse(
        config,
        headers={"Content-Disposition": 'attachment; filename="pipeline_config.json"'},
    )


def research_instances_csv() -> str:
    payload = research_instances(limit=2000, offset=0)
    rows = list(payload.get("rows") or [])
    headers = [
        "question",
        "user_input",
        "technique_id",
        "run_id",
        "query_hash",
        "status",
        "gold_answer",
        "answer",
        "retrieved_context",
        "compressed_context",
        "ragas_faithfulness",
        "ragas_answer_relevancy",
        "ragas_context_precision",
        "cr_pct",
        "tokens_pre",
        "tokens_post",
        "tokens_in",
        "tokens_out",
        "t_comp_ms",
        "t_inf_ms",
        "t_total_ms",
        "compare_run_id",
        "conversation_id",
        "likert_overall",
        "preferred",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        ragas = row.get("ragas") if isinstance(row.get("ragas"), dict) else {}
        t_comp = row.get("t_comp_ms")
        t_inf = row.get("t_inf_ms")
        t_total = None
        if t_comp is not None or t_inf is not None:
            t_total = int(t_comp or 0) + int(t_inf or 0)
        likert = row.get("likert") if isinstance(row.get("likert"), dict) else {}
        writer.writerow(
            {
                "question": row.get("question") or row.get("user_input") or "",
                "user_input": row.get("user_input") or row.get("question") or "",
                "technique_id": row.get("technique_id") or "",
                "run_id": row.get("run_id") or "",
                "query_hash": row.get("query_hash") or "",
                "status": row.get("status") or ragas.get("status") or "",
                "gold_answer": row.get("gold_answer") or "",
                "answer": row.get("answer") or "",
                "retrieved_context": row.get("retrieved_context") or "",
                "compressed_context": row.get("compressed_context") or "",
                "ragas_faithfulness": ragas.get("faithfulness", row.get("faithfulness")),
                "ragas_answer_relevancy": ragas.get(
                    "answer_relevancy", row.get("answer_relevancy")
                ),
                "ragas_context_precision": ragas.get(
                    "context_precision", row.get("context_precision")
                ),
                "cr_pct": row.get("cr_pct"),
                "tokens_pre": row.get("tokens_pre"),
                "tokens_post": row.get("tokens_post"),
                "tokens_in": row.get("tokens_in"),
                "tokens_out": row.get("tokens_out"),
                "t_comp_ms": t_comp,
                "t_inf_ms": t_inf,
                "t_total_ms": t_total,
                "compare_run_id": row.get("compare_run_id") or "",
                "conversation_id": row.get("conversation_id") or "",
                "likert_overall": likert.get("overall") if likert else row.get("likert"),
                "preferred": row.get("preferred") or "",
            }
        )
    return buf.getvalue()
