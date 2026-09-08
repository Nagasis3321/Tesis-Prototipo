"""Estado inicial del laboratorio: protocolo + banco gold. Sin testers ficticios."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from prototipo.data.ledger import empty_ledger


def _protocol_kb_fingerprint() -> str:
    """Huella congelada del corte (= golden S4). Evita el placeholder a3f2."""
    golden = Path(__file__).resolve().parents[1] / "tests" / "goldens" / "kb_fingerprint.txt"
    try:
        text = golden.read_text(encoding="utf-8").strip()
        if text:
            return text
    except OSError:
        pass
    return "kb:elmisio:resumido:a3f2"


DEFAULT_KB_FINGERPRINT = _protocol_kb_fingerprint()
DEFAULT_API_VERSION = "v1"
PROTOCOL_VERSION = "v1.3"

GOLD: list[dict[str, Any]] = [
    {
        "id": "G01",
        "category": "Identidad",
        "difficulty": "baja",
        "prompt": "¿Cómo tramito el DNI en RENAPER?",
        "expected_hint": "Requisitos, turno y lugares de emisión.",
    },
    {
        "id": "G02",
        "category": "Transporte",
        "difficulty": "media",
        "prompt": "¿Qué es el boleto estudiantil provincial?",
        "expected_hint": "Beneficio, requisitos y dónde se gestiona.",
    },
    {
        "id": "G03",
        "category": "Domicilio",
        "difficulty": "baja",
        "prompt": "¿Dónde saco el certificado de domicilio?",
        "expected_hint": "Autoridad emisora y documentación.",
    },
    {
        "id": "G04",
        "category": "ANSES",
        "difficulty": "media",
        "prompt": "¿Cómo consulto o tramito el CUIL?",
        "expected_hint": "ANSES, Mi ANSES, documentación.",
    },
    {
        "id": "G05",
        "category": "Salud",
        "difficulty": "alta",
        "prompt": "¿Cómo saco un turno en un hospital público?",
        "expected_hint": "Vía digital o presencial, documentación.",
    },
    {
        "id": "G06",
        "category": "Tránsito",
        "difficulty": "media",
        "prompt": "¿Qué necesito para renovar la licencia de conducir?",
        "expected_hint": "Exámenes, vencimiento y municipio.",
    },
]

METHODS = [
    "identity",
    "truncate_chars",
    "pruning",
    "llmlingua2",
    "rerank_then_truncate",
    "compact",
]

# Campaña humana del TFC: techo, baseline de producto, hipótesis S5.
CANONICAL_COMPARE = ("identity", "truncate_chars", "rerank_then_truncate")

CODEBOOK = [
    {"key": "participant_id", "desc": "Identificador interno del tester."},
    {"key": "first_name", "desc": "Nombre del tester (identidad; se confirma en la ficha)."},
    {"key": "last_name", "desc": "Apellido del tester."},
    {"key": "email", "desc": "Correo de contacto / clave de reingreso."},
    {"key": "dni", "desc": "Documento; clave de reingreso y confirmación de muestra."},
    {"key": "session_id", "desc": "Sesión de captura ligada al participante."},
    {"key": "query_id", "desc": "Ítem del banco gold."},
    {"key": "query", "desc": "Texto de la consulta (asignada o libre)."},
    {"key": "method_id", "desc": "Técnica o secuencia aplicada (oculta al tester)."},
    {"key": "eval_kind", "desc": "Instrumento del turno: compare (elección A/B/C) y, si hay puntaje, Likert sobre la elegida."},
    {"key": "likert_overall", "desc": "Puntaje global 1-5 (media de utilidad y completitud si no se pidió aparte)."},
    {"key": "likert_utilidad", "desc": "Ítem Likert utilidad 1-5 (sirve para hacer el trámite)."},
    {"key": "likert_claridad", "desc": "Ítem Likert claridad 1-5 (opcional; se rellena con overall)."},
    {"key": "likert_completitud", "desc": "Ítem Likert completitud 1-5 (requisitos, lugar, horario)."},
    {"key": "likert_confianza", "desc": "Ítem Likert confianza 1-5 (opcional; se rellena con overall)."},
    {"key": "compare_choice", "desc": "Etiqueta ciega A/B/C elegida."},
    {"key": "compare_winner_id", "desc": "Técnica ganadora en comparación ciega."},
    {"key": "justification", "desc": "Justificación corta de la elección A/B/C."},
    {"key": "tokens_in", "desc": "LAB/COMPARE: tokens de prompt enviados al LLM (puede incluir plantilla). NO es tokens_received de campaña salvo coincidencia. Ver prototipo/evaluation/METRICAS.md."},
    {"key": "tokens_out", "desc": "LAB/COMPARE: tokens de completion (respuesta del modelo). NO es el contexto reducido; ese es tokens_reduced_to. En campaña tokens_out SÍ es contexto S5. Ver METRICAS.md homónimos."},
    {"key": "latency_ms", "desc": "Tiempo de pared t=0→respuesta de esa técnica (= wall_ms / answer_from_t0_ms). NO es solo reduce_ms ni solo llm_ms. Glosario: prototipo/evaluation/METRICAS.md."},
    {"key": "retrieve_ms", "desc": "S4 compartido: ms desde t=0 (envío de la pregunta) hasta chunks listos. No es tiempo de S5. METRICAS.md."},
    {"key": "reduce_ms", "desc": "Costo procesacional de S5 aislado (ms de CPU de ESA técnica). No es espera total ni costo USD. METRICAS.md."},
    {"key": "reduce_done_from_t0_ms", "desc": "Espera t=0→contexto reducido listo (S4+S5). En campaña = retrieve_ms+reduce_ms. METRICAS.md."},
    {"key": "llm_send_from_t0_ms", "desc": "Espera t=0→despacho del prompt al LLM. No incluye generación. METRICAS.md."},
    {"key": "llm_ms", "desc": "S6 aislado hasta la respuesta. En compare es medido; en campaña es estimado. No es answer_from_t0_ms. METRICAS.md."},
    {"key": "answer_from_t0_ms", "desc": "Espera t=0→respuesta de esa técnica (S4+S5+S6). En compare = wall_ms. METRICAS.md."},
    {"key": "tokens_received", "desc": "Tokens del contexto S4 ANTES de comprimir (cantidad recibida). No es retrieved (n de chunks). METRICAS.md."},
    {"key": "tokens_reduced_to", "desc": "Tokens del contexto YA comprimido (salida S5). Usar este campo para alinear lab con campaña. METRICAS.md."},
    {"key": "tokens_cut", "desc": "Cantidad reducida: max(0, tokens_received - tokens_reduced_to). No es reduction (proporción). METRICAS.md."},
    {"key": "processing_speed_tok_s", "desc": "Velocidad de S5: tokens_received / (reduce_ms/1000). No es tokens/s del LLM. None si reduce_ms=0. METRICAS.md."},
    {"key": "cost_claude_usd", "desc": "USD estimado prompt+completion si S6 fuera Claude Sonnet (orden 2026). No es factura ni costo de CPU de S5. METRICAS.md."},
    {"key": "cost_groq_usd", "desc": "Mismos tokens tasados como Groq Llama 70B (producto). No implica que el turno se haya corrido en Groq. METRICAS.md."},
    {"key": "retrieved", "desc": "Cantidad de fragmentos S4."},
    {"key": "s4_fallback", "desc": "Si S4 cayó a fallback."},
    {"key": "kb_fingerprint", "desc": "Huella de la base de conocimiento."},
    {"key": "api_version", "desc": "Versión del contrato HTTP."},
    {"key": "at", "desc": "Timestamp UTC del turno."},
    {"key": "age_range", "desc": "Rango etario de la ficha de muestra."},
    {"key": "scope", "desc": "Ámbito: Posadas, interior de Misiones u otra provincia/país."},
    {"key": "study_link", "desc": "Vínculo con el estudio (independencia / universidad / autores / ElMisio)."},
    {"key": "tramite_experience", "desc": "Frecuencia de trámites en Misiones (12 meses)."},
    {"key": "chatbot_experience", "desc": "Hábito de uso de chatbots o IA de texto."},
]


def empty_state() -> dict[str, Any]:
    return {
        "protocol": {
            "version": PROTOCOL_VERSION,
            "n_target": 30,
            "quota_likert": 0,
            "quota_compare": 30,
            "gold_per_session": 3,
            "inclusion": (
                "Mayor de 18 años, lee español, completa consentimiento "
                "y al menos 3 consultas gold con elección ciega y valoración."
            ),
            "exclusion": (
                "Sesión incompleta, consentimiento rechazado, "
                "fingerprint de KB distinto al del corte."
            ),
            "seed": "ELM-2026-09",
            "frozen": True,
            "kb_fingerprint": DEFAULT_KB_FINGERPRINT,
            "api_version": DEFAULT_API_VERSION,
        },
        "gold": [dict(item) for item in GOLD],
        "participants": [],
        "traces": [],
        "feedback": [],
        "snapshots": [],
        "snapshot_payloads": {},
        "pending_compare": {},
        "data_ledger": empty_ledger(),
        "current_id": "",
        "last_turn": None,
    }


def demo_state() -> dict[str, Any]:
    """Corte de ejemplo para el contenedor. No reemplaza un snapshot de tesis."""
    state = empty_state()
    fp = DEFAULT_KB_FINGERPRINT
    api = DEFAULT_API_VERSION
    state["current_id"] = "P-1008"
    state["participants"] = [
        _person(
            "P-1001",
            "T-18A3",
            "complete",
            "2026-08-28T14:01:00.000Z",
            {"age_range": "18-24", "role": "Estudiante", "tramite_experience": "Media", "chatbot_experience": "Alta", "device": "Notebook"},
            "likert",
            ["G01", "G02", "G03"],
            ["identity"],
            3,
        ),
        _person(
            "P-1002",
            "T-22B9",
            "complete",
            "2026-08-29T10:02:00.000Z",
            {"age_range": "25-34", "role": "Empleado público", "tramite_experience": "Alta", "chatbot_experience": "Media", "device": "Celular"},
            "compare",
            ["G01", "G04", "G06"],
            ["identity", "truncate_chars", "pruning"],
            3,
        ),
        _person(
            "P-1003",
            "T-31C4",
            "in_progress",
            "2026-09-01T09:10:00.000Z",
            {"age_range": "35-44", "role": "Docente", "tramite_experience": "Media", "chatbot_experience": "Baja", "device": "Notebook"},
            "likert",
            ["G02", "G03", "G05"],
            ["llmlingua2"],
            1,
        ),
        _person(
            "P-1004",
            "T-44D1",
            "complete",
            "2026-09-02T16:20:00.000Z",
            {"age_range": "18-24", "role": "Estudiante", "tramite_experience": "Baja", "chatbot_experience": "Alta", "device": "Celular"},
            "likert",
            ["G01", "G05", "G06"],
            ["rerank_then_truncate"],
            3,
        ),
        _person(
            "P-1005",
            "T-50E8",
            "excluded",
            "2026-09-03T12:00:00.000Z",
            {"age_range": "45-54", "role": "Particular", "tramite_experience": "Alta", "chatbot_experience": "Baja", "device": "Notebook"},
            "compare",
            ["G03", "G04", "G05"],
            ["identity", "pruning", "llmlingua2"],
            0,
            exclude="Sesión incompleta: menos de 3 consultas gold.",
        ),
        _person("P-1006", "T-61F2", "invited", None, None, None, [], [], 0),
        _person(
            "P-1007",
            "T-77G0",
            "complete",
            "2026-09-04T13:05:00.000Z",
            {"age_range": "25-34", "role": "Estudiante", "tramite_experience": "Media", "chatbot_experience": "Media", "device": "Notebook"},
            "compare",
            ["G02", "G03", "G06"],
            ["identity", "llmlingua2", "compact"],
            3,
        ),
        _person("P-1008", "T-88H5", "in_progress", None, None, None, [], [], 0),
    ]
    state["traces"] = [
        _trace("TR-01", "P-1001", "G01", "¿Cómo tramito el DNI en RENAPER?", "identity", 1840, 220, 2100, 4, "likert", {"utilidad": 5, "claridad": 4, "completitud": 5, "confianza": 4, "overall": 5}, None, None, "2026-08-28T14:22:00.000Z", fp, api),
        _trace("TR-02", "P-1001", "G02", "¿Qué es el boleto estudiantil provincial?", "identity", 1620, 190, 1980, 3, "likert", {"utilidad": 4, "claridad": 4, "completitud": 3, "confianza": 4, "overall": 4}, None, None, "2026-08-28T14:40:00.000Z", fp, api),
        _trace("TR-03", "P-1001", "G03", "¿Dónde saco el certificado de domicilio?", "identity", 1410, 160, 1750, 3, "likert", {"utilidad": 4, "claridad": 5, "completitud": 4, "confianza": 4, "overall": 4}, None, None, "2026-08-28T14:58:00.000Z", fp, api),
        _trace("TR-04", "P-1002", "G01", "¿Cómo tramito el DNI en RENAPER?", "truncate_chars", 720, 180, 1320, 4, "compare", None, "A", "identity", "2026-08-29T10:30:00.000Z", fp, api),
        _trace("TR-05", "P-1002", "G04", "¿Cómo consulto o tramito el CUIL?", "pruning", 910, 170, 1540, 4, "compare", None, "B", "pruning", "2026-08-29T10:48:00.000Z", fp, api),
        _trace("TR-06", "P-1002", "G06", "¿Qué necesito para renovar la licencia de conducir?", "identity", 2010, 240, 2400, 5, "compare", None, "C", "identity", "2026-08-29T11:10:00.000Z", fp, api),
        _trace("TR-07", "P-1003", "G02", "¿Qué es el boleto estudiantil provincial?", "llmlingua2", 640, 150, 1680, 3, "likert", {"utilidad": 3, "claridad": 3, "completitud": 2, "confianza": 3, "overall": 3}, None, None, "2026-09-01T09:28:00.000Z", fp, api),
        _trace("TR-08", "P-1004", "G01", "¿Cómo tramito el DNI en RENAPER?", "rerank_then_truncate", 880, 200, 1460, 3, "likert", {"utilidad": 4, "claridad": 4, "completitud": 4, "confianza": 3, "overall": 4}, None, None, "2026-09-02T16:36:00.000Z", fp, api),
        _trace("TR-09", "P-1004", "G05", "¿Cómo saco un turno en un hospital público?", "rerank_then_truncate", 760, 140, 1390, 2, "likert", {"utilidad": 3, "claridad": 3, "completitud": 3, "confianza": 3, "overall": 3}, None, None, "2026-09-02T16:55:00.000Z", fp, api),
        _trace("TR-10", "P-1004", "G06", "¿Qué necesito para renovar la licencia de conducir?", "rerank_then_truncate", 990, 175, 1510, 3, "likert", {"utilidad": 4, "claridad": 4, "completitud": 3, "confianza": 4, "overall": 4}, None, None, "2026-09-02T17:12:00.000Z", fp, api),
        _trace("TR-11", "P-1007", "G02", "¿Qué es el boleto estudiantil provincial?", "llmlingua2", 610, 155, 1710, 3, "compare", None, "A", "identity", "2026-09-04T13:22:00.000Z", fp, api),
        _trace("TR-12", "P-1007", "G03", "¿Dónde saco el certificado de domicilio?", "compact", 540, 130, 1220, 3, "compare", None, "B", "compact", "2026-09-04T13:41:00.000Z", fp, api),
    ]
    state["feedback"] = [
        {
            "id": "F-01",
            "participant_id": "P-1001",
            "overall": 4,
            "failed": "A veces recorta el trámite a medias.",
            "missing": "Horarios de las oficinas.",
            "comment": "Útil para orientarse.",
            "submitted_at": "2026-08-28T15:12:00.000Z",
        },
        {
            "id": "F-02",
            "participant_id": "P-1002",
            "overall": 3,
            "failed": "La opción B era más corta pero menos clara.",
            "missing": "Enlaces oficiales.",
            "comment": "Prefiero respuestas completas.",
            "submitted_at": "2026-08-29T11:40:00.000Z",
        },
    ]
    return state


def _person(
    pid: str,
    code: str,
    status: str,
    consent_at: str | None,
    profile: dict[str, Any] | None,
    protocol: str | None,
    gold_ids: list[str],
    method_ids: list[str],
    index: int,
    exclude: str | None = None,
) -> dict[str, Any]:
    assigned = None
    if protocol:
        assigned = {
            "seed": f"ELM-2026-09-{pid.split('-')[-1]}",
            "protocol": protocol,
            "gold_query_ids": gold_ids,
            "method_ids": method_ids,
            "current_query_index": index,
        }
    return {
        "id": pid,
        "code": code,
        "status": status,
        "exclude_reason": exclude,
        "consent_at": consent_at,
        "protocol_version": PROTOCOL_VERSION if consent_at else None,
        "first_name": "",
        "last_name": "",
        "email": "",
        "dni": "",
        "profile": profile,
        "assigned": assigned,
        "created_at": consent_at or "2026-09-04T08:00:00.000Z",
    }


def _trace(
    tid: str,
    participant_id: str,
    query_id: str,
    query: str,
    method_id: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: int,
    retrieved: int,
    eval_kind: str,
    likert: dict[str, int] | None,
    compare_choice: str | None,
    compare_winner_id: str | None,
    at: str,
    fingerprint: str,
    api_version: str,
) -> dict[str, Any]:
    return {
        "id": tid,
        "session_id": f"S-{participant_id}-1",
        "participant_id": participant_id,
        "query_id": query_id,
        "query": query,
        "method_id": method_id,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_ms": latency_ms,
        "retrieved": retrieved,
        "kb_fingerprint": fingerprint,
        "api_version": api_version,
        "eval_kind": eval_kind,
        "likert": likert,
        "compare_choice": compare_choice,
        "compare_winner_id": compare_winner_id,
        "justification": "",
        "s4_fallback": False,
        "at": at,
    }
