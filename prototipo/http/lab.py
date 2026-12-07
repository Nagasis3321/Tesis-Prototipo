"""HTTP del laboratorio: usuarios, muestreo, trazas, estadísticas y export."""

from __future__ import annotations

from typing import Any, Optional

import asyncio
import io
import zipfile
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse, Response, StreamingResponse
from pydantic import BaseModel

from prototipo.core.api_errors import api_error
from prototipo.http.auth import require_admin
from prototipo.http.loki_client import (
    LokiUnavailable,
    build_corr_timeline,
    loki_configured,
    query_range,
    rows_to_csv,
    summarize_rows,
)
from prototipo.http.research import research_instances_csv, router as research_router
from prototipo.http.request_context import set_participant
from prototipo.lab.service import LabError, lab_service
from prototipo.data.agent import data_agent

router = APIRouter(prefix="/v1/lab", tags=["lab"])
admin = APIRouter(dependencies=[Depends(require_admin)])


class ProfileIn(BaseModel):
    first_name: str = ""
    last_name: str = ""
    dni: str = ""
    age_range: str = ""
    role: str = ""
    scope: str = ""
    study_link: str = ""
    tramite_experience: str = ""
    chatbot_experience: str = ""
    device: str = ""
    participant_id: Optional[str] = None


class ParticipantRef(BaseModel):
    participant_id: Optional[str] = None


class IdentifyIn(BaseModel):
    email: str = ""
    dni: str = ""
    first_name: str = ""
    last_name: str = ""
    create: bool = False


class ExcludeIn(BaseModel):
    reason: str = ""


class ProtocolIn(BaseModel):
    version: Optional[str] = None
    n_target: Optional[int] = None
    quota_likert: Optional[int] = None
    quota_compare: Optional[int] = None
    gold_per_session: Optional[int] = None
    inclusion: Optional[str] = None
    exclusion: Optional[str] = None
    seed: Optional[str] = None


class GoldIn(BaseModel):
    category: str = "General"
    difficulty: str = "media"
    prompt: str
    expected_hint: str = ""
    gold_answer: str = ""


class LikertIn(BaseModel):
    utilidad: int
    completitud: int
    claridad: Optional[int] = None
    confianza: Optional[int] = None
    overall: Optional[int] = None
    participant_id: Optional[str] = None
    query: str = ""
    conversation_id: Optional[int] = None


class ComparePickIn(BaseModel):
    choice: str
    winner_id: str
    method_id: str
    participant_id: Optional[str] = None
    justification: str = ""
    conversation_id: Optional[int] = None


class FeedbackIn(BaseModel):
    overall: int
    failed: str = ""
    missing: str = ""
    comment: str = ""
    participant_id: Optional[str] = None


class BlockIpIn(BaseModel):
    ip: str
    reason: str = ""


def _call(fn):
    """Ejecuta lógica de lab; LabError lo atrapa el handler de la app."""
    return fn()


@admin.get("/bundle")
def lab_bundle() -> dict[str, Any]:
    return _call(lambda: lab_service().bundle())


@admin.get("/stats")
def lab_stats() -> dict[str, Any]:
    """Panel liviano: Redis puntero → archivo materializado (sin bundle completo)."""
    store = lab_service().store
    if not store.ping():
        raise api_error("LAB_STATS_LOAD_FAILED")
    return _call(lambda: lab_service().stats_payload())


@admin.get("/admin/views")
def lab_admin_views_index() -> dict[str, Any]:
    return _call(lambda: lab_service().admin_views_index())


@admin.get("/admin/views/{view_id}/meta")
def lab_admin_view_meta(view_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().admin_view_meta(view_id))


@admin.get("/admin/views/{view_id}")
def lab_admin_view(view_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().admin_view(view_id))


@admin.get("/metrics")
def lab_metrics() -> dict[str, Any]:
    return _call(lambda: lab_service().metrics_overview())


@admin.get("/decision")
def lab_decision() -> dict[str, Any]:
    """Análisis de datos: 5 ventanas (gate, humano, eficiencia, operabilidad, síntesis)."""
    return _call(lambda: lab_service().decision_dashboard())


@admin.get("/metrics/non-human")
def lab_metrics_non_human() -> dict[str, Any]:
    """Análisis no humano (RAGAS): tabla técnica × métrica + store JSONL."""
    return _call(lambda: lab_service().non_human_metrics())


class NonHumanRescoreIn(BaseModel):
    run_id: Optional[str] = None
    requeue_lexical: bool = False
    sync_traces: bool = True


@admin.post("/metrics/non-human/rescore")
def lab_metrics_non_human_rescore(body: NonHumanRescoreIn | None = None) -> dict[str, Any]:
    """Re-puntúa pending/skipped/error y sincroniza RAGAS históricos en trazas."""
    payload = body or NonHumanRescoreIn()
    return _call(
        lambda: lab_service().rescore_non_human(
            payload.run_id,
            requeue_lexical=payload.requeue_lexical,
            sync_traces=payload.sync_traces,
        )
    )


@admin.get("/metrics/techniques/{method_id}")
def lab_metrics_technique(method_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().metrics_for_technique(method_id))


@admin.get("/metrics/participants/{participant_id}")
def lab_metrics_participant(participant_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().metrics_for_participant(participant_id))


@admin.get("/traces")
def lab_traces(
    participant_id: Optional[str] = None,
    method_id: Optional[str] = None,
    limit: int = 200,
) -> dict[str, Any]:
    return _call(
        lambda: lab_service().traces_query(
            participant_id=participant_id, method_id=method_id, limit=limit
        )
    )


@admin.get("/data")
def lab_data_overview() -> dict[str, Any]:
    return _call(lambda: data_agent().overview(lab_service().store.snapshot()))


@admin.get("/data/insights")
def lab_data_insights() -> dict[str, Any]:
    return _call(lambda: data_agent().insights(lab_service().store.snapshot()))


@admin.get("/data/compare")
def lab_data_compare() -> dict[str, Any]:
    overview = _call(lambda: data_agent().overview(lab_service().store.snapshot()))
    return overview["compare"]


@admin.get("/data/quotas")
def lab_data_quotas() -> dict[str, Any]:
    overview = _call(lambda: data_agent().overview(lab_service().store.snapshot()))
    return {"quotas": overview["quotas"]}


@admin.get("/data/frequent")
def lab_data_frequent() -> dict[str, Any]:
    return _call(
        lambda: {
            "frequent": data_agent().hot_frequent(lab_service().store.snapshot(), limit=20)
        }
    )


@admin.get("/data/tables")
def lab_data_tables() -> dict[str, Any]:
    store = lab_service().store
    ok = store.ping()
    if not ok:
        raise api_error("INFRA_DB_DOWN")
    return {
        "dialect": store.dialect,
        "url_scheme": store.url.split(":", 1)[0],
        "ok": ok,
        "counts": store.counts(),
    }


@admin.get("/data/audit")
def lab_data_audit(
    limit: int = 100,
    entity: Optional[str] = None,
    ip: Optional[str] = None,
    actor: Optional[str] = None,
    action: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "audit": lab_service().store.audit_rows(
            limit=limit, entity=entity, ip=ip, actor=actor, action=action
        )
    }


@admin.get("/security/ips")
def lab_blocked_ips() -> dict[str, Any]:
    return {"blocked": lab_service().store.blocked_ips()}


@admin.post("/security/block")
def lab_block_ip(body: BlockIpIn, username: str = Depends(require_admin)) -> dict[str, Any]:
    try:
        row = lab_service().store.block_ip(body.ip, reason=body.reason, actor=username)
    except ValueError as exc:
        raise api_error(
            "SEC_IP_REQUIRED",
            message=str(exc),
            where="POST /v1/lab/security/block",
        ) from exc
    return {"blocked": row, "ips": lab_service().store.blocked_ips()}


@admin.delete("/security/block/{ip}")
def lab_unblock_ip(ip: str) -> dict[str, Any]:
    row = lab_service().store.unblock_ip(ip)
    if row is None:
        raise api_error(
            "SEC_IP_NOT_BLOCKED",
            where=f"DELETE /v1/lab/security/block/{ip}",
        )
    return {"unblocked": row, "ips": lab_service().store.blocked_ips()}


@router.get("/session/metrics")
def lab_session_metrics(participant_id: Optional[str] = None) -> dict[str, Any]:
    set_participant(participant_id)
    return _call(lambda: lab_service().session_metrics(participant_id))


@router.post("/identify")
def lab_identify(body: IdentifyIn) -> dict[str, Any]:
    return _call(
        lambda: lab_service().identify(
            email=body.email,
            dni=body.dni,
            first_name=body.first_name,
            last_name=body.last_name,
            create=body.create,
        )
    )


@router.post("/consent")
def lab_consent(body: ParticipantRef) -> dict[str, Any]:
    set_participant(body.participant_id)
    return _call(lambda: lab_service().accept_consent(body.participant_id))


@router.post("/profile")
def lab_profile(body: ProfileIn) -> dict[str, Any]:
    set_participant(body.participant_id)
    return _call(lambda: lab_service().save_profile(body.model_dump(), body.participant_id))


@router.post("/assign")
def lab_assign(body: ParticipantRef) -> dict[str, Any]:
    set_participant(body.participant_id)
    return _call(lambda: lab_service().assign_block(body.participant_id))


@admin.post("/participants")
def lab_invite() -> dict[str, Any]:
    return _call(lambda: lab_service().invite())


@admin.post("/participants/{participant_id}/use")
def lab_use(participant_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().set_current(participant_id))


@admin.post("/participants/{participant_id}/exclude")
def lab_exclude(participant_id: str, body: ExcludeIn) -> dict[str, Any]:
    return _call(lambda: lab_service().exclude(participant_id, body.reason))


@admin.post("/participants/{participant_id}/include")
def lab_include(participant_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().include(participant_id))


@admin.post("/participants/{participant_id}/delete")
def lab_delete_participant(participant_id: str) -> dict[str, Any]:
    return _call(lambda: lab_service().delete_participant(participant_id))


@admin.put("/protocol")
def lab_protocol(body: ProtocolIn) -> dict[str, Any]:
    return _call(lambda: lab_service().save_protocol(body.model_dump(exclude_none=True)))


@admin.post("/protocol/freeze")
def lab_freeze_protocol() -> dict[str, Any]:
    return _call(lambda: lab_service().freeze_protocol())


@admin.post("/gold")
def lab_add_gold(body: GoldIn) -> dict[str, Any]:
    return _call(lambda: lab_service().add_gold(body.model_dump()))


@router.post("/likert")
def lab_likert(body: LikertIn) -> dict[str, Any]:
    set_participant(body.participant_id)
    return _call(lambda: lab_service().save_likert(body.model_dump(), body.participant_id))


@router.post("/compare")
def lab_compare(body: ComparePickIn) -> dict[str, Any]:
    set_participant(body.participant_id)
    return _call(
        lambda: lab_service().save_compare(
            body.choice,
            body.winner_id,
            body.method_id,
            body.participant_id,
            body.justification,
            conversation_id=body.conversation_id,
        )
    )


@router.post("/feedback")
def lab_feedback(body: FeedbackIn) -> dict[str, Any]:
    set_participant(body.participant_id)
    return _call(lambda: lab_service().save_feedback(body.model_dump(), body.participant_id))


@admin.post("/snapshots")
def lab_snapshot() -> dict[str, Any]:
    return _call(lambda: lab_service().freeze_snapshot())


@admin.get("/export/dataset.json")
def export_json() -> Response:
    payload = lab_service().export_dataset()
    return Response(content=payload, media_type="application/json")


@admin.get("/export/trazas.csv")
def export_traces() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_traces_csv(), media_type="text/csv")


@admin.get("/export/tecnicas.csv")
def export_methods() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_methods_csv(), media_type="text/csv")


@admin.get("/export/codebook.csv")
def export_codebook() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_codebook(), media_type="text/csv")


@admin.get("/export/tabla.tex")
def export_latex() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_latex(), media_type="text/plain")


@admin.get("/export/research.csv")
def export_research() -> PlainTextResponse:
    return PlainTextResponse(research_instances_csv(), media_type="text/csv")


@admin.get("/export/tecnicas-resultados.csv")
def export_technique_results() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_technique_results_csv(), media_type="text/csv")


@admin.get("/export/usuarios.csv")
def export_users() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_users_csv(), media_type="text/csv")


@admin.get("/export/logs.csv")
def export_logs() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_logs_csv(), media_type="text/csv")


@admin.get("/export/logs-24h.csv")
def export_logs_24h() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_logs_csv(hours=24), media_type="text/csv")


@admin.get("/export/logs-8h.csv")
def export_logs_8h() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_logs_csv(hours=8), media_type="text/csv")


@admin.get("/export/logs-4h.csv")
def export_logs_4h() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_logs_csv(hours=4), media_type="text/csv")


@admin.get("/export/logs-1h.csv")
def export_logs_1h() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_logs_csv(hours=1), media_type="text/csv")


@admin.get("/export/logs-20m.csv")
def export_logs_20m() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_logs_csv(minutes=20), media_type="text/csv")


def _ops_logs_csv(
    *,
    hours: float = 0.0,
    minutes: float | None = None,
    window_label: str,
    service: str = "all",
    corr_id: str = "",
    format: str = "full",
    level: str = "",
    errors_only: bool = False,
) -> PlainTextResponse:
    if not loki_configured():
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE")
    try:
        if errors_only:
            err = query_range(
                hours=hours,
                minutes=minutes,
                service=service,
                corr_id=corr_id,
                level="ERROR",
            )
            warn = query_range(
                hours=hours,
                minutes=minutes,
                service=service,
                corr_id=corr_id,
                level="WARNING",
            )
            merged = {
                (r.get("timestamp"), r.get("compose_service"), r.get("msg")): r
                for r in err + warn
            }
            rows = sorted(merged.values(), key=lambda r: str(r.get("timestamp") or ""))
        else:
            rows = query_range(
                hours=hours,
                minutes=minutes,
                service=service,
                corr_id=corr_id,
                level=level,
            )
    except LokiUnavailable as exc:
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE", message=str(exc)[:200]) from exc
    body = rows_to_csv(
        rows,
        format=format,
        window_label=window_label,
        service=service,
    )
    return PlainTextResponse(body, media_type="text/csv; charset=utf-8")


@admin.get("/export/ops-logs.csv")
def export_ops_logs(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
    level: str = Query(""),
    errors_only: bool = Query(False),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=1.0,
        window_label="recent~1h",
        service=service,
        corr_id=corr_id,
        format=format,
        level=level,
        errors_only=errors_only,
    )


@admin.get("/export/ops-logs-24h.csv")
def export_ops_logs_24h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
    level: str = Query(""),
    errors_only: bool = Query(False),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=24,
        window_label="24h",
        service=service,
        corr_id=corr_id,
        format=format,
        level=level,
        errors_only=errors_only,
    )


@admin.get("/export/ops-logs-8h.csv")
def export_ops_logs_8h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
    level: str = Query(""),
    errors_only: bool = Query(False),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=8,
        window_label="8h",
        service=service,
        corr_id=corr_id,
        format=format,
        level=level,
        errors_only=errors_only,
    )


@admin.get("/export/ops-logs-4h.csv")
def export_ops_logs_4h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
    level: str = Query(""),
    errors_only: bool = Query(False),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=4,
        window_label="4h",
        service=service,
        corr_id=corr_id,
        format=format,
        level=level,
        errors_only=errors_only,
    )


@admin.get("/export/ops-logs-1h.csv")
def export_ops_logs_1h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
    level: str = Query(""),
    errors_only: bool = Query(False),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=1,
        window_label="1h",
        service=service,
        corr_id=corr_id,
        format=format,
        level=level,
        errors_only=errors_only,
    )


@admin.get("/export/ops-logs-20m.csv")
def export_ops_logs_20m(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
    level: str = Query(""),
    errors_only: bool = Query(False),
) -> PlainTextResponse:
    return _ops_logs_csv(
        minutes=20,
        window_label="20m",
        service=service,
        corr_id=corr_id,
        format=format,
        level=level,
        errors_only=errors_only,
    )


@admin.get("/ops-logs")
def list_ops_logs(
    hours: float = Query(1.0, ge=0.05, le=168.0),
    service: str = Query("all"),
    q: str = Query(""),
    level: str = Query(""),
    corr_id: str = Query(""),
    limit: int = Query(500, ge=1, le=5000),
    errors_only: bool = Query(False),
) -> dict[str, Any]:
    if not loki_configured():
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE")
    lvl = level
    if errors_only and not lvl:
        lvl = "ERROR"
    try:
        rows = query_range(
            hours=hours,
            service=service,
            corr_id=corr_id,
            q=q,
            level=lvl,
            limit=limit,
        )
        if errors_only and level == "":
            # Incluir WARNING también cuando preset errores.
            warn_rows = query_range(
                hours=hours,
                service=service,
                corr_id=corr_id,
                q=q,
                level="WARNING",
                limit=limit,
            )
            merged = { (r.get("timestamp"), r.get("compose_service"), r.get("msg")): r for r in rows + warn_rows }
            rows = sorted(merged.values(), key=lambda r: str(r.get("timestamp") or ""))
            if len(rows) > limit:
                rows = rows[:limit]
    except LokiUnavailable as exc:
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE", message=str(exc)[:200]) from exc
    summary = summarize_rows(rows)
    # Sparkline: buckets de 1 min con ERROR/WARN counts en la ventana.
    spark = _ops_sparkline(rows, hours=hours)
    timeline = build_corr_timeline(rows) if (corr_id or "").strip() else None
    return {
        "rows": rows,
        "count": len(rows),
        "summary": summary,
        "sparkline": spark,
        "timeline": timeline,
        "hours": hours,
        "service": service,
        "corr_id": corr_id or None,
        "q": q or None,
        "level": level or None,
        "errors_only": errors_only,
    }


def _ops_sparkline(rows: list[dict[str, Any]], *, hours: float) -> dict[str, Any]:
    buckets = max(1, min(60, int(hours * 60)))
    err = [0] * buckets
    warn = [0] * buckets
    now = datetime.now(timezone.utc)
    span = max(60.0, float(hours) * 3600.0)
    for row in rows:
        try:
            ts = datetime.fromisoformat(str(row.get("timestamp") or "").replace("Z", "+00:00"))
        except Exception:
            continue
        age = (now - ts).total_seconds()
        if age < 0 or age > span:
            continue
        idx = min(buckets - 1, int((1.0 - age / span) * buckets))
        lvl = str(row.get("level") or "").upper()
        if lvl in {"ERROR", "CRITICAL"}:
            err[idx] += 1
        elif lvl in {"WARNING", "WARN"}:
            warn[idx] += 1
    return {"buckets": buckets, "error": err, "warn": warn}


@admin.get("/ops-logs/timeline")
def ops_logs_timeline(
    corr_id: str = Query(..., min_length=1),
    hours: float = Query(4.0, ge=0.05, le=168.0),
) -> dict[str, Any]:
    if not loki_configured():
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE")
    try:
        rows = query_range(hours=hours, corr_id=corr_id.strip(), limit=2000)
    except LokiUnavailable as exc:
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE", message=str(exc)[:200]) from exc
    tl = build_corr_timeline(rows)
    tl["corr_id"] = corr_id.strip()
    tl["hours"] = hours
    return tl


@admin.get("/ops-logs/stream")
async def ops_logs_stream(
    request: Request,
    hours: float = Query(0.25, ge=0.05, le=2.0),
    service: str = Query("all"),
    level: str = Query(""),
    corr_id: str = Query(""),
):
    """SSE live tail (poll Loki cada 3s)."""
    if not loki_configured():
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE")

    async def gen():
        last_ts = ""
        while True:
            if await request.is_disconnected():
                break
            try:
                rows = await asyncio.to_thread(
                    query_range,
                    hours=hours,
                    service=service,
                    level=level,
                    corr_id=corr_id,
                    limit=80,
                )
            except Exception as exc:
                yield f"event: error\ndata: {str(exc)[:120]}\n\n"
                await asyncio.sleep(3)
                continue
            fresh = [r for r in rows if str(r.get("timestamp") or "") > last_ts]
            if fresh:
                last_ts = str(fresh[-1].get("timestamp") or last_ts)
                import json as _json

                yield f"event: logs\ndata: {_json.dumps({'rows': fresh[-40:]}, ensure_ascii=False)}\n\n"
            else:
                yield "event: ping\ndata: {}\n\n"
            await asyncio.sleep(3)

    return StreamingResponse(gen(), media_type="text/event-stream")


@admin.get("/export/respuestas.csv")
def export_answers() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_answers_csv(), media_type="text/csv")


@admin.get("/export/respuestas-metricas.csv")
def export_answers_metricas() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_answers_metricas_csv(), media_type="text/csv")


@admin.get("/export/respuestas-usuarios.csv")
def export_answers_usuarios() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_answers_usuarios_csv(), media_type="text/csv")


@admin.get("/export/respuestas-metricas-usuario.csv")
def export_answers_metricas_usuario() -> PlainTextResponse:
    return PlainTextResponse(
        lab_service().export_answers_metricas_usuario_csv(),
        media_type="text/csv",
    )


@admin.get("/export/respuestas-completo.csv")
def export_answers_completo() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_answers_completo_csv(), media_type="text/csv")


@admin.get("/export/respuestas-detalle.txt")
def export_answers_detail_text() -> PlainTextResponse:
    return PlainTextResponse(
        lab_service().export_answers_detail_text(),
        media_type="text/plain; charset=utf-8",
    )


@admin.get("/export/respuestas-detalle.csv")
def export_answers_detail_csv() -> PlainTextResponse:
    return PlainTextResponse(lab_service().export_answers_detail_csv(), media_type="text/csv")


@admin.get("/export/tablas")
def export_table_index() -> dict[str, Any]:
    return {"tables": lab_service().export_table_names()}


@admin.get("/export/tablas/{table_name}")
def export_named_table(table_name: str) -> PlainTextResponse:
    name = table_name[:-4] if table_name.endswith(".csv") else table_name
    try:
        body = lab_service().export_table_csv(name)
    except KeyError:
        raise api_error("LAB_METRICS_TECHNIQUE_NOT_FOUND")
    return PlainTextResponse(body, media_type="text/csv")


@admin.get("/host-metrics")
def host_metrics_latest() -> dict[str, Any]:
    from prototipo.ops import host_metrics as hm

    snap = hm.latest()
    return snap


@admin.get("/host-metrics/history")
def host_metrics_history(
    minutes: float = Query(60.0, ge=1.0, le=180.0),
) -> dict[str, Any]:
    from prototipo.ops import host_metrics as hm

    rows = hm.history(minutes=minutes)
    return {"minutes": minutes, "count": len(rows), "rows": rows}


def _host_metrics_csv(*, minutes: float, window_label: str) -> PlainTextResponse:
    from prototipo.ops import host_metrics as hm

    body = hm.rows_to_csv(hm.history(minutes=minutes), window_label=window_label)
    return PlainTextResponse(body, media_type="text/csv; charset=utf-8")


@admin.get("/export/host-metrics-1h.csv")
def export_host_metrics_1h() -> PlainTextResponse:
    return _host_metrics_csv(minutes=60, window_label="1h")


@admin.get("/export/host-metrics-20m.csv")
def export_host_metrics_20m() -> PlainTextResponse:
    return _host_metrics_csv(minutes=20, window_label="20m")


@admin.get("/export/host-metrics-4h.csv")
def export_host_metrics_4h() -> PlainTextResponse:
    return _host_metrics_csv(minutes=240, window_label="4h")


@admin.get("/export/incidente.md")
def export_incidente_md(
    hours: float = Query(1.0, ge=0.05, le=24.0),
    service: str = Query("all"),
    corr_id: str = Query(""),
) -> PlainTextResponse:
    """Informe Markdown de corte de incidente (ops + host snapshot)."""
    from prototipo.ops import host_metrics as hm

    generated = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    host = hm.latest()
    lines = [
        f"# Corte de incidente — lab KVM8",
        "",
        f"- Generado: `{generated}`",
        f"- Ventana: **{hours}h** · servicio: `{service}`",
    ]
    if corr_id.strip():
        lines.append(f"- corr_id: `{corr_id.strip()}`")
    lines += ["", "## Host (snapshot)", ""]
    h = host.get("host") or {}
    lines.append(
        f"- loadavg: `{h.get('loadavg')}` · mem: `{h.get('mem_pct')}%` "
        f"({h.get('mem_used_mb')}/{h.get('mem_total_mb')} MiB) · disco: `{h.get('disk_pct')}%`"
    )
    near = host.get("near_ceiling") or []
    if near:
        lines.append(f"- near_ceiling: {', '.join(near)}")
    lines += ["", "## Contenedores cerca del techo", ""]
    for c in host.get("containers") or []:
        if not c.get("near_ceiling"):
            continue
        lines.append(
            f"- `{c.get('compose_service')}` cpu={c.get('cpu_pct')}% "
            f"mem={c.get('mem_used_mb')}MiB / budget {c.get('budget_cpus')}CPU {c.get('budget_mem_gb')}GiB"
        )
    if not any(c.get("near_ceiling") for c in (host.get("containers") or [])):
        lines.append("- (ninguno)")

    summary = None
    top_err: list[dict[str, Any]] = []
    exemplar = (corr_id or "").strip()
    if loki_configured():
        try:
            rows = query_range(
                hours=hours,
                service=service,
                corr_id=exemplar,
                level="ERROR",
                limit=200,
            )
            summary = summarize_rows(
                query_range(hours=hours, service=service, corr_id=exemplar, limit=2000)
            )
            top_err = rows[-15:]
            if not exemplar:
                for r in reversed(rows):
                    cid = str(r.get("corr_id") or "").strip()
                    if cid:
                        exemplar = cid
                        break
        except LokiUnavailable as exc:
            lines += ["", f"> Loki no disponible: {exc}", ""]

    lines += ["", "## Summary ops", ""]
    if summary:
        lines.append(
            f"- total={summary.get('total')} · ERROR={summary.get('error_count')} · "
            f"WARN={summary.get('warn_count')}"
        )
        lines.append(f"- by_service: `{summary.get('by_service')}`")
    else:
        lines.append("- (sin datos Loki)")

    lines += ["", "## Top errores", ""]
    if top_err:
        for r in top_err:
            dur = r.get("duration_ms") or "—"
            lines.append(
                f"- `{r.get('timestamp')}` · `{r.get('compose_service')}` · "
                f"dur={dur}ms · {r.get('msg')}"
            )
    else:
        lines.append("- (sin ERROR en la ventana)")

    if exemplar:
        lines += ["", f"## Timeline corr_id `{exemplar}`", ""]
        try:
            tl = build_corr_timeline(
                query_range(hours=hours, corr_id=exemplar, limit=500)
            )
            lines.append(f"- wall_ms: **{tl.get('wall_ms')}** · hops: {tl.get('count')}")
            for hop in tl.get("hops") or []:
                lines.append(
                    f"  - `{hop.get('timestamp')}` · {hop.get('compose_service')} · "
                    f"phase={hop.get('phase') or '—'} · duration_ms={hop.get('duration_ms') or '—'} · "
                    f"gap_ms={hop.get('gap_ms')}"
                )
        except Exception:
            lines.append("- (no se pudo armar timeline)")

    body = "\n".join(lines) + "\n"
    return PlainTextResponse(body, media_type="text/markdown; charset=utf-8")


@admin.get("/export/bitacora-pack.zip")
def export_bitacora_pack(
    hours: float = Query(1.0, ge=0.05, le=24.0),
    service: str = Query("all"),
) -> Response:
    """Zip: ops CSV + audit + host-metrics + health + incidente.md."""
    from prototipo.ops import host_metrics as hm
    import json as _json
    import urllib.request

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        # ops
        if loki_configured():
            try:
                rows = query_range(hours=hours, service=service, limit=20000)
                zf.writestr(
                    "ops-logs.csv",
                    rows_to_csv(rows, format="full", window_label=f"{hours}h", service=service),
                )
                err_rows = [r for r in rows if str(r.get("level") or "").upper() in {"ERROR", "WARNING"}]
                zf.writestr(
                    "ops-logs-errors.csv",
                    rows_to_csv(
                        err_rows,
                        format="compact",
                        window_label=f"{hours}h-errors",
                        service=service,
                    ),
                )
            except LokiUnavailable as exc:
                zf.writestr("ops-logs-ERROR.txt", str(exc))
        # audit
        try:
            zf.writestr("audit-logs.csv", lab_service().export_logs_csv(hours=hours))
        except Exception as exc:
            zf.writestr("audit-logs-ERROR.txt", str(exc))
        # host metrics
        zf.writestr(
            "host-metrics.csv",
            hm.rows_to_csv(hm.history(minutes=hours * 60), window_label=f"{hours}h"),
        )
        # health
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/v1/health", timeout=10) as resp:
                zf.writestr("health.json", resp.read().decode("utf-8", errors="replace"))
        except Exception:
            zf.writestr("health.json", _json.dumps({"ok": False, "note": "unreachable_from_handler"}))
        # incidente md (inline)
        md = export_incidente_md(hours=hours, service=service, corr_id="")
        raw_md = md.body if isinstance(md.body, (bytes, bytearray)) else str(md.body).encode("utf-8")
        zf.writestr("incidente.md", raw_md)

    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="bitacora-pack.zip"'},
    )


@admin.get("/salud")
def lab_salud() -> dict[str, Any]:
    """Snapshot unificado para Admin · Salud del lab."""
    from prototipo.ops import host_metrics as hm

    host = hm.latest()
    ops_summary: dict[str, Any] | None = None
    failed_corr: list[dict[str, Any]] = []
    if loki_configured():
        try:
            rows = query_range(hours=1, level="ERROR", limit=200)
            ops_summary = summarize_rows(rows)
            # Últimos corr_id con ERROR (únicos, más recientes primero).
            seen: set[str] = set()
            for row in reversed(rows):
                cid = str(row.get("corr_id") or "").strip()
                if not cid or cid in seen:
                    continue
                seen.add(cid)
                failed_corr.append(
                    {
                        "corr_id": cid,
                        "compose_service": row.get("compose_service"),
                        "timestamp": row.get("timestamp"),
                        "msg": row.get("msg"),
                        "duration_ms": row.get("duration_ms"),
                    }
                )
                if len(failed_corr) >= 5:
                    break
        except LokiUnavailable:
            ops_summary = None

    inflight: dict[str, Any] = {}
    try:
        from prototipo.http.compare_limits import compare_inflight_status

        inflight = compare_inflight_status()
    except Exception:
        inflight = {}

    queues: dict[str, Any] = {}
    try:
        from prototipo.workers.protocol import redis_client

        r = redis_client()
        for fam in ("s4", "pruning", "llmlingua", "summarization"):
            key = f"tesis:w:{fam}:jobs"
            try:
                queues[fam] = int(r.llen(key) or 0)
            except Exception:
                queues[fam] = None
    except Exception:
        pass

    return {
        "host": host,
        "ops_summary": ops_summary,
        "failed_corr_ids": failed_corr,
        "compare_inflight": inflight,
        "worker_queues": queues,
    }


admin.include_router(research_router)
router.include_router(admin)
