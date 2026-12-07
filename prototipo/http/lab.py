"""HTTP del laboratorio: usuarios, muestreo, trazas, estadísticas y export."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel

from prototipo.core.api_errors import api_error
from prototipo.http.auth import require_admin
from prototipo.http.loki_client import (
    LokiUnavailable,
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
) -> PlainTextResponse:
    if not loki_configured():
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE")
    try:
        rows = query_range(
            hours=hours,
            minutes=minutes,
            service=service,
            corr_id=corr_id,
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
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=1.0,
        window_label="recent~1h",
        service=service,
        corr_id=corr_id,
        format=format,
    )


@admin.get("/export/ops-logs-24h.csv")
def export_ops_logs_24h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=24,
        window_label="24h",
        service=service,
        corr_id=corr_id,
        format=format,
    )


@admin.get("/export/ops-logs-8h.csv")
def export_ops_logs_8h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=8,
        window_label="8h",
        service=service,
        corr_id=corr_id,
        format=format,
    )


@admin.get("/export/ops-logs-4h.csv")
def export_ops_logs_4h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=4,
        window_label="4h",
        service=service,
        corr_id=corr_id,
        format=format,
    )


@admin.get("/export/ops-logs-1h.csv")
def export_ops_logs_1h(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
) -> PlainTextResponse:
    return _ops_logs_csv(
        hours=1,
        window_label="1h",
        service=service,
        corr_id=corr_id,
        format=format,
    )


@admin.get("/export/ops-logs-20m.csv")
def export_ops_logs_20m(
    service: str = Query("all"),
    corr_id: str = Query(""),
    format: str = Query("full"),
) -> PlainTextResponse:
    return _ops_logs_csv(
        minutes=20,
        window_label="20m",
        service=service,
        corr_id=corr_id,
        format=format,
    )


@admin.get("/ops-logs")
def list_ops_logs(
    hours: float = Query(1.0, ge=0.05, le=168.0),
    service: str = Query("all"),
    q: str = Query(""),
    level: str = Query(""),
    corr_id: str = Query(""),
    limit: int = Query(500, ge=1, le=5000),
) -> dict[str, Any]:
    if not loki_configured():
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE")
    try:
        rows = query_range(
            hours=hours,
            service=service,
            corr_id=corr_id,
            q=q,
            level=level,
            limit=limit,
        )
    except LokiUnavailable as exc:
        raise api_error("LAB_OPS_LOGS_UNAVAILABLE", message=str(exc)[:200]) from exc
    return {
        "rows": rows,
        "count": len(rows),
        "summary": summarize_rows(rows),
        "hours": hours,
        "service": service,
        "corr_id": corr_id or None,
        "q": q or None,
        "level": level or None,
    }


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


admin.include_router(research_router)
router.include_router(admin)
