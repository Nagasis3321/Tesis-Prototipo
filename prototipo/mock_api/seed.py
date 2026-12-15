"""Datos semilla realistas para el servidor mock de prototipo/web."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

KB_FINGERPRINT = "10bdd5ae4611cd0e9123c4f49fa5af7e162fde94d7179e63052e3e1186acbd10"


def iso_ago(*, hours: float = 0, minutes: float = 0) -> str:
    dt = datetime.now(timezone.utc) - timedelta(hours=hours, minutes=minutes)
    return dt.isoformat().replace("+00:00", "Z")


def query_hash(text: str) -> str:
    return hashlib.sha1((text or "").strip().lower().encode("utf-8")).hexdigest()[:12]


PROTOCOL_SEED: dict[str, Any] = {
    "version": "v1.4",
    "n_target": 30,
    "quota_likert": 0,
    "quota_compare": 30,
    "gold_per_session": 10,
    "inclusion": "Mayor de 18 años, lee español, completa consentimiento y al menos 10 consultas gold.",
    "exclusion": "Sesión incompleta, consentimiento rechazado, fingerprint de KB distinto al del corte.",
    "seed": "ELM-2026-09",
    "frozen": True,
    "kb_fingerprint": KB_FINGERPRINT,
    "api_version": "v1",
}

CATALOG_SEED: dict[str, Any] = {
    "api_version": "v1",
    "max_parallel": 3,
    "eval_types": [
        {
            "id": "likert",
            "title": "Likert (humano)",
            "summary": "Valorás una respuesta del 1 al 5, sin ver el nombre de la técnica.",
        },
        {
            "id": "compare",
            "title": "Comparación ciega",
            "summary": "La misma pregunta, hasta 3 técnicas distintas. Elegís cuál respuesta te sirve más (A / B / C).",
        },
    ],
    "techniques": [
        {"id": "identity", "kind": "technique", "label": "identity", "description": "Control C0. No modifica el contexto."},
        {"id": "truncate_chars", "kind": "technique", "label": "truncate_chars", "description": "Truncado por caracteres."},
        {"id": "rerank", "kind": "technique", "label": "rerank", "description": "Reordena documentos según la pregunta."},
        {"id": "pruning", "kind": "technique", "label": "pruning", "description": "Poda de oraciones query-aware."},
        {"id": "cpc", "kind": "technique", "label": "cpc", "description": "Poda por coseno BoW (CPC)."},
        {"id": "exit", "kind": "technique", "label": "exit", "description": "Keep/drop con ventana de vecinas."},
        {"id": "recomp", "kind": "technique", "label": "recomp", "description": "Extractivo query-aware (oraciones)."},
        {"id": "summarization", "kind": "technique", "label": "summarization", "description": "Resumen extractivo del contexto."},
        {"id": "llmlingua2", "kind": "technique", "label": "llmlingua2", "description": "Poda de tokens del prompt."},
        {"id": "longllmlingua", "kind": "technique", "label": "longllmlingua", "description": "Coarse-to-fine: rerank + poda."},
        {"id": "compact", "kind": "technique", "label": "compact", "description": "Drop iterativo de oraciones."},
    ],
    "sequences": [
        {"id": "rerank_then_truncate", "kind": "sequence", "label": "rerank_then_truncate", "description": "Rerank -> truncate", "steps": ["rerank", "truncate_chars"]},
        {"id": "rerank_then_llmlingua2", "kind": "sequence", "label": "rerank_then_llmlingua2", "description": "Rerank -> LLMLingua-2", "steps": ["rerank", "llmlingua2"]},
        {"id": "rerank_then_pruning", "kind": "sequence", "label": "rerank_then_pruning", "description": "Rerank -> pruning", "steps": ["rerank", "pruning"]},
        {"id": "rerank_then_summarization", "kind": "sequence", "label": "rerank_then_summarization", "description": "Rerank -> summarization", "steps": ["rerank", "summarization"]},
        {"id": "pruning_then_truncate", "kind": "sequence", "label": "pruning_then_truncate", "description": "Pruning -> truncate", "steps": ["pruning", "truncate_chars"]},
        {"id": "llmlingua2_then_truncate", "kind": "sequence", "label": "llmlingua2_then_truncate", "description": "LLMLingua-2 -> truncate", "steps": ["llmlingua2", "truncate_chars"]},
        {"id": "summarization_then_truncate", "kind": "sequence", "label": "summarization_then_truncate", "description": "Summarization -> truncate", "steps": ["summarization", "truncate_chars"]},
        {"id": "rerank_pruning_truncate", "kind": "sequence", "label": "rerank_pruning_truncate", "description": "Rerank -> pruning -> truncate", "steps": ["rerank", "pruning", "truncate_chars"]},
        {"id": "rerank_llmlingua2_truncate", "kind": "sequence", "label": "rerank_llmlingua2_truncate", "description": "Rerank -> LLMLingua-2 -> truncate", "steps": ["rerank", "llmlingua2", "truncate_chars"]},
    ],
}

GOLD_SEED: list[dict[str, Any]] = [
    {"id": "G01", "category": "Identidad", "difficulty": "baja", "prompt": "¿Cómo tramito el DNI en RENAPER?", "expected_hint": "Requisitos, turno y lugares de emisión.", "gold_answer": "Sacá turno en Mi Argentina o en el CDR de Posadas (Av. Mitre y Buenos Aires) con DNI anterior o partida de nacimiento."},
    {"id": "G02", "category": "Transporte", "difficulty": "media", "prompt": "¿Qué es el boleto estudiantil provincial?", "expected_hint": "Beneficio, requisitos y dónde se gestiona.", "gold_answer": "Beneficio de pasajes gratuitos mensuales para estudiantes regulares en Misiones, gestionado en boletoestudiantil.misiones.gov.ar y validado en CAU."},
    {"id": "G03", "category": "Domicilio", "difficulty": "baja", "prompt": "¿Dónde saco el certificado de domicilio?", "expected_hint": "Autoridad emisora y documentación.", "gold_answer": "Se tramita en la comisaría de la Policía de Misiones correspondiente a tu jurisdicción con DNI y boleta de servicio."},
    {"id": "G04", "category": "Energía", "difficulty": "media", "prompt": "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?", "expected_hint": "Alta de servicio, DNI y deuda no excluyente.", "gold_answer": "Concurrí a oficinas comerciales de EMSA con DNI, título o contrato de alquiler y formulario de solicitud."},
    {"id": "G05", "category": "Salud", "difficulty": "alta", "prompt": "¿Cómo saco un turno en un hospital público?", "expected_hint": "Vía digital o presencial, documentación.", "gold_answer": "Mediante la app ALEGRAMED o de forma presencial en el Hospital Escuela Dr. Ramón Madariaga con DNI."},
    {"id": "G06", "category": "Tránsito", "difficulty": "media", "prompt": "¿Qué requisitos pide la renovación de licencia de conducir?", "expected_hint": "Exámenes, tasas y libre deuda.", "gold_answer": "DNI con domicilio en Posadas, licencia anterior, CENAT pago, libre deuda de infracciones y examen psicofísico."},
    {"id": "G07", "category": "Rentas", "difficulty": "alta", "prompt": "¿Cómo consulto mi situación impositiva en ATM Misiones?", "expected_hint": "Clave fiscal, constancia e ingresos brutos.", "gold_answer": "Ingresando a atm.misiones.gob.ar con CUIT y Clave Fiscal Nivel 2 o 3."},
    {"id": "G08", "category": "Salud", "difficulty": "baja", "prompt": "¿Dónde veo el calendario de vacunación provincial?", "expected_hint": "Vacunas obligatorias y centros de salud.", "gold_answer": "En el portal del Ministerio de Salud Pública de Misiones y en cualquier CAPS u hospital público."},
    {"id": "G09", "category": "Identidad", "difficulty": "media", "prompt": "¿Qué hago si perdí el DNI y necesito constancia?", "expected_hint": "Denuncia de extravío y reimpresión.", "gold_answer": "Realizá la exposición policial por extravío y solicitá nuevo ejemplar en RENAPER."},
    {"id": "G10", "category": "Chatbot", "difficulty": "baja", "prompt": "¿Qué trámites puedo consultar en ElMisio?", "expected_hint": "Alcance de organismos provinciales y municipales.", "gold_answer": "Trámites de RENAPER, ATM, BEEG, EMSA, Hospital Madariaga, Municipalidad de Posadas, Policía de Misiones y Salud Pública."},
]

PROMPTS_SEED: dict[str, Any] = {
    "api_version": "v1",
    "n_topics": 9,
    "n_questions": 18,
    "topics": [
        {"id": "renaper", "category": "Registro nacional de las personas", "short": "RENAPER", "blurb": "DNI, pasaporte, sede de Posadas, horarios y aranceles.", "guide": "Quiero consultar un trámite de RENAPER en Posadas:", "ask": "¿Qué trámites de DNI o pasaporte cubre RENAPER en Posadas?", "code": "DNI", "count": 2},
        {"id": "atm", "category": "Agencia tributaria de Misiones", "short": "ATM", "blurb": "Clave fiscal, situación impositiva y pago de impuestos provinciales.", "guide": "Quiero consultar un trámite de ATM Misiones:", "ask": "¿Cómo consulto mi situación impositiva en ATM Misiones?", "code": "ATM", "count": 2},
        {"id": "beg", "category": "Boleto estudiantil gratuito", "short": "Boleto estudiantil", "blurb": "Alta, pasajes mensuales, renovación y horarios del CAU.", "guide": "Quiero consultar el boleto estudiantil gratuito:", "ask": "¿Qué es el boleto estudiantil provincial?", "code": "BEG", "count": 2},
        {"id": "emsa", "category": "Energia de Misiones SA", "short": "EMSA", "blurb": "Oficinas comerciales, cortes de luz, pagos y reclamos.", "guide": "Quiero consultar un trámite o reclamo de EMSA:", "ask": "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?", "code": "EMSA", "count": 2},
        {"id": "madariaga", "category": "Hospital Madariaga", "short": "Hospital Madariaga", "blurb": "Turnos, ALEGRAMED, documentos y guardia.", "guide": "Quiero consultar un trámite del Hospital Madariaga:", "ask": "¿Cómo saco un turno en un hospital público?", "code": "HM", "count": 2},
        {"id": "elmisio", "category": "Informacion general del ChatBot", "short": "ElMisio", "blurb": "Qué cubre el chatbot, cómo usarlo y qué datos no pide.", "guide": "Quiero saber qué cubre ElMisio:", "ask": "¿Qué trámites puedo consultar en ElMisio?", "code": "BOT", "count": 2},
        {"id": "muni", "category": "Municipalidad de Posadas", "short": "Municipalidad", "blurb": "Licencia de conducir, residencia y habilitación comercial.", "guide": "Quiero consultar un trámite de la Municipalidad de Posadas:", "ask": "¿Qué requisitos pide la renovación de licencia de conducir?", "code": "MUNI", "count": 2},
        {"id": "policia", "category": "Policia de Misiones", "short": "Policía", "blurb": "Certificado de domicilio, denuncias y antecedentes.", "guide": "Quiero consultar un trámite de la Policía de Misiones:", "ask": "¿Dónde saco el certificado de domicilio?", "code": "POL", "count": 2},
        {"id": "vacunas", "category": "Salud publica (Calendarios de vacunacion)", "short": "Vacunación", "blurb": "Calendario provincial, antigripal y vacunación infantil.", "guide": "Quiero consultar el calendario de vacunación en Misiones:", "ask": "¿Dónde veo el calendario de vacunación provincial?", "code": "VAC", "count": 2},
    ],
    "questions": [
        {"id": "Q01", "topic": "renaper", "question": "¿Cómo tramito el DNI en RENAPER?", "organismo": "RENAPER"},
        {"id": "Q02", "topic": "renaper", "question": "¿Qué hago si perdí el DNI y necesito constancia?", "organismo": "RENAPER"},
        {"id": "Q03", "topic": "beg", "question": "¿Qué es el boleto estudiantil provincial?", "organismo": "BEEG"},
        {"id": "Q04", "topic": "emsa", "question": "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?", "organismo": "EMSA"},
        {"id": "Q05", "topic": "madariaga", "question": "¿Cómo saco un turno en un hospital público?", "organismo": "Hospital Madariaga"},
        {"id": "Q06", "topic": "muni", "question": "¿Qué requisitos pide la renovación de licencia de conducir?", "organismo": "Municipalidad de Posadas"},
        {"id": "Q07", "topic": "atm", "question": "¿Cómo consulto mi situación impositiva en ATM Misiones?", "organismo": "ATM"},
        {"id": "Q08", "topic": "policia", "question": "¿Dónde saco el certificado de domicilio?", "organismo": "Policía de Misiones"},
        {"id": "Q09", "topic": "vacunas", "question": "¿Dónde veo el calendario de vacunación provincial?", "organismo": "Salud Pública"},
        {"id": "Q10", "topic": "elmisio", "question": "¿Qué trámites puedo consultar en ElMisio?", "organismo": "ElMisio"},
    ],
}

SAMPLE_CONTEXT_PARAGRAPHS = [
    "### Boleto Estudiantil Gratuito (BEEG) — Misiones\nEl Boleto Estudiantil Gratuito (Ley VI N.° 193) otorga pasajes mensuales sin costo para estudiantes regulares de nivel inicial, primario, secundario, terciario y universitario en la provincia de Misiones.\n\n**Requisitos principales:**\n- DNI vigente (original y fotocopia).\n- Constancia de alumno regular emitida por la institución educativa.\n- Inscripción previa en el formulario web oficial (`boletoestudiantil.misiones.gov.ar`).\n- Validación presencial en el Centro de Atención al Usuario (CAU) con tarjeta SUBE Misionero.",
    "### Horarios y topes mensuales\nLos estudiantes primarios y secundarios disponen de hasta 40 boletos mensuales; nivel terciario y universitario hasta 50 boletos según distancia. El CAU Posadas atiende de lunes a viernes de 07:00 a 19:00 hs en Terminal de Ómnibus y Plaza San Martín.",
    "### Renovación anual\nLa renovación se realiza al inicio de cada ciclo lectivo presentando nuevamente la constancia de alumno regular actualizada. En caso de extravío de la tarjeta SUBE Misionero, debe abonarse la reposición en el CAU presentando DNI.",
]

TRADING_METHODS = [
    "identity",
    "rerank_then_truncate",
    "rerank_then_llmlingua2",
    "rerank_then_pruning",
    "rerank_then_summarization",
    "truncate_chars",
]

METHOD_PROFILES: dict[str, dict[str, Any]] = {
    "identity": {
        "ratio": 1.0,
        "reduce_ms": 2,
        "llm_ms": 1180,
        "faithfulness": 0.94,
        "relevancy": 0.91,
        "precision": 0.89,
        "fact_recall": 0.98,
        "digit_recall": 0.97,
        "validity": 0.96,
        "likert": 4.4,
        "compressed_snippet": "\n\n".join(SAMPLE_CONTEXT_PARAGRAPHS),
        "answer_tpl": (
            "Para gestionar el **Boleto Estudiantil Gratuito** en Misiones (Ley VI N.° 193) necesitás:\n"
            "1. Ser alumno regular de nivel inicial, primario, secundario, terciario o universitario.\n"
            "2. Completar la inscripción en `boletoestudiantil.misiones.gov.ar`.\n"
            "3. Presentar **DNI vigente** y **constancia de alumno regular** en el CAU (lunes a viernes de 07:00 a 19:00 hs en Posadas) para habilitar la tarjeta SUBE Misionero.\n\n"
            "El cupo mensual es de 40 boletos (primario/secundario) o hasta 50 boletos (terciario/universitario)."
        ),
    },
    "rerank_then_llmlingua2": {
        "ratio": 0.42,
        "reduce_ms": 145,
        "llm_ms": 790,
        "faithfulness": 0.92,
        "relevancy": 0.90,
        "precision": 0.93,
        "fact_recall": 0.93,
        "digit_recall": 0.88,
        "validity": 0.92,
        "likert": 4.3,
        "compressed_snippet": (
            "Boleto Estudiantil Gratuito Misiones (Ley VI 193): pasajes mensuales gratis estudiantes regulares. "
            "Requisitos: DNI vigente, constancia alumno regular, registro boletoestudiantil.misiones.gov.ar, "
            "validación CAU con SUBE Misionero (lun-vie 07:00-19:00 Posadas). Tope: 40/50 boletos mensuales."
        ),
        "answer_tpl": (
            "El **Boleto Estudiantil Gratuito (BEEG)** cubre pasajes mensuales sin costo en Misiones.\n"
            "- **Dónde inscribirse:** `boletoestudiantil.misiones.gov.ar`.\n"
            "- **Documentación:** DNI vigente + constancia de alumno regular.\n"
            "- **Validación:** presencial en el CAU Posadas (lun. a vie. 07:00–19:00 hs) con tarjeta SUBE Misionero.\n"
            "- **Cupo:** 40 boletos/mes en nivel inicial-secundario y hasta 50 en superior."
        ),
    },
    "rerank_then_pruning": {
        "ratio": 0.54,
        "reduce_ms": 62,
        "llm_ms": 840,
        "faithfulness": 0.91,
        "relevancy": 0.89,
        "precision": 0.91,
        "fact_recall": 0.91,
        "digit_recall": 0.85,
        "validity": 0.90,
        "likert": 4.1,
        "compressed_snippet": (
            "El Boleto Estudiantil Gratuito otorga pasajes mensuales sin costo para estudiantes regulares en Misiones.\n"
            "Requisitos: DNI vigente, constancia de alumno regular, inscripción en boletoestudiantil.misiones.gov.ar "
            "y validación en CAU con tarjeta SUBE Misionero (07:00 a 19:00 hs)."
        ),
        "answer_tpl": (
            "Podés tramitar el **Boleto Estudiantil Gratuito** inscribiéndote en `boletoestudiantil.misiones.gov.ar` "
            "y validando tu **DNI** junto con la **constancia de alumno regular** en el CAU Posadas (07:00 a 19:00 hs) con tu SUBE Misionero."
        ),
    },
    "rerank_then_summarization": {
        "ratio": 0.36,
        "reduce_ms": 110,
        "llm_ms": 740,
        "faithfulness": 0.86,
        "relevancy": 0.88,
        "precision": 0.87,
        "fact_recall": 0.87,
        "digit_recall": 0.62,
        "validity": 0.84,
        "likert": 3.8,
        "compressed_snippet": (
            "Resumen: El BEEG ofrece viajes gratuitos a estudiantes regulares de Misiones mediante inscripción web "
            "y validación presencial en el CAU con DNI y constancia escolar."
        ),
        "answer_tpl": (
            "El **Boleto Estudiantil Gratuito** brinda viajes gratuitos a estudiantes regulares en Misiones. "
            "Requiere inscripción previa por web y validación presencial en el CAU presentando DNI y constancia de alumno regular."
        ),
    },
    "rerank_then_truncate": {
        "ratio": 0.58,
        "reduce_ms": 38,
        "llm_ms": 860,
        "faithfulness": 0.89,
        "relevancy": 0.87,
        "precision": 0.88,
        "fact_recall": 0.88,
        "digit_recall": 0.78,
        "validity": 0.87,
        "likert": 3.9,
        "compressed_snippet": SAMPLE_CONTEXT_PARAGRAPHS[0] + "\n\n" + SAMPLE_CONTEXT_PARAGRAPHS[1][:180] + "...",
        "answer_tpl": (
            "Para acceder al **Boleto Estudiantil Gratuito** debés inscribirte en `boletoestudiantil.misiones.gov.ar`, "
            "contar con DNI vigente y constancia de alumno regular, y validar la tarjeta SUBE Misionero en el CAU (40 a 50 boletos mensuales)."
        ),
    },
    "truncate_chars": {
        "ratio": 0.50,
        "reduce_ms": 3,
        "llm_ms": 810,
        "faithfulness": 0.76,
        "relevancy": 0.80,
        "precision": 0.74,
        "fact_recall": 0.72,
        "digit_recall": 0.44,
        "validity": 0.75,
        "likert": 3.3,
        "compressed_snippet": SAMPLE_CONTEXT_PARAGRAPHS[0][:420] + "...",
        "answer_tpl": (
            "El Boleto Estudiantil Gratuito cubre pasajes en Misiones para estudiantes regulares. "
            "Se solicita con DNI, constancia de alumno regular e inscripción previa online."
        ),
    },
}


def build_initial_participants() -> list[dict[str, Any]]:
    gold_ids = [g["id"] for g in GOLD_SEED]
    return [
        {
            "id": "P-001",
            "code": "ELM-001",
            "status": "complete",
            "exclude_reason": None,
            "consent_at": iso_ago(hours=48),
            "protocol_version": "v1.4",
            "first_name": "Sofía",
            "last_name": "Gómez",
            "email": "sofia.gomez@example.com",
            "dni": "38111222",
            "profile": {
                "age_range": "25-34",
                "role": "Estudiante",
                "scope": "Posadas",
                "study_link": "UGD",
                "tramite_experience": "Frecuente",
                "chatbot_experience": "Media",
                "device": "Notebook",
            },
            "assigned": {
                "seed": "ELM-2026-09",
                "protocol": "compare",
                "gold_query_ids": gold_ids,
                "method_ids": TRADING_METHODS[:3],
                "current_query_index": 10,
            },
            "created_at": iso_ago(hours=49),
        },
        {
            "id": "P-002",
            "code": "ELM-002",
            "status": "complete",
            "exclude_reason": None,
            "consent_at": iso_ago(hours=24),
            "protocol_version": "v1.4",
            "first_name": "Mateo",
            "last_name": "Fernández",
            "email": "mateo.fernandez@example.com",
            "dni": "40333444",
            "profile": {
                "age_range": "18-24",
                "role": "Ciudadano",
                "scope": "Posadas",
                "study_link": "Externo",
                "tramite_experience": "Ocasional",
                "chatbot_experience": "Alta",
                "device": "Desktop",
            },
            "assigned": {
                "seed": "ELM-2026-09",
                "protocol": "compare",
                "gold_query_ids": gold_ids,
                "method_ids": TRADING_METHODS[1:4],
                "current_query_index": 10,
            },
            "created_at": iso_ago(hours=25),
        },
        {
            "id": "P-003",
            "code": "ELM-003",
            "status": "in_progress",
            "exclude_reason": None,
            "consent_at": iso_ago(hours=3),
            "protocol_version": "v1.4",
            "first_name": "Lucía",
            "last_name": "Benítez",
            "email": "lucia.benitez@example.com",
            "dni": "35777888",
            "profile": {
                "age_range": "35-44",
                "role": "Docente",
                "scope": "Interior Misiones",
                "study_link": "UGD",
                "tramite_experience": "Frecuente",
                "chatbot_experience": "Baja",
                "device": "Móvil",
            },
            "assigned": {
                "seed": "ELM-2026-09",
                "protocol": "compare",
                "gold_query_ids": gold_ids,
                "method_ids": TRADING_METHODS[2:5],
                "current_query_index": 4,
            },
            "created_at": iso_ago(hours=3.5),
        },
        {
            "id": "P-004",
            "code": "ELM-004",
            "status": "excluded",
            "exclude_reason": "Sesión abandonada en consulta 1",
            "consent_at": iso_ago(hours=72),
            "protocol_version": "v1.4",
            "first_name": "Carlos",
            "last_name": "Ruiz",
            "email": "carlos.ruiz@example.com",
            "dni": "29555666",
            "profile": {
                "age_range": "45+",
                "role": "Ciudadano",
                "scope": "Posadas",
                "study_link": "Externo",
                "tramite_experience": "Baja",
                "chatbot_experience": "Baja",
                "device": "Móvil",
            },
            "assigned": {
                "seed": "ELM-2026-09",
                "protocol": "compare",
                "gold_query_ids": gold_ids,
                "method_ids": TRADING_METHODS[:3],
                "current_query_index": 1,
            },
            "created_at": iso_ago(hours=73),
        },
    ]


def build_initial_traces() -> list[dict[str, Any]]:
    traces: list[dict[str, Any]] = []
    pairs = [
        ("P-001", "G01", "¿Cómo tramito el DNI en RENAPER?", "RENAPER", "identity", "rerank_then_llmlingua2", "rerank_then_truncate", "B", "rerank_then_llmlingua2"),
        ("P-001", "G02", "¿Qué es el boleto estudiantil provincial?", "BEEG", "identity", "rerank_then_pruning", "rerank_then_summarization", "A", "identity"),
        ("P-001", "G04", "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?", "EMSA", "rerank_then_llmlingua2", "rerank_then_pruning", "truncate_chars", "A", "rerank_then_llmlingua2"),
        ("P-002", "G05", "¿Cómo saco un turno en un hospital público?", "Hospital Madariaga", "identity", "rerank_then_llmlingua2", "rerank_then_summarization", "B", "rerank_then_llmlingua2"),
        ("P-002", "G06", "¿Qué requisitos pide la renovación de licencia de conducir?", "Municipalidad de Posadas", "rerank_then_pruning", "rerank_then_truncate", "truncate_chars", "A", "rerank_then_pruning"),
        ("P-002", "G07", "¿Cómo consulto mi situación impositiva en ATM Misiones?", "ATM", "identity", "rerank_then_summarization", "rerank_then_truncate", "A", "identity"),
        ("P-003", "G02", "¿Qué es el boleto estudiantil provincial?", "BEEG", "rerank_then_llmlingua2", "rerank_then_pruning", "truncate_chars", "A", "rerank_then_llmlingua2"),
        ("P-003", "G08", "¿Dónde veo el calendario de vacunación provincial?", "Salud Pública", "identity", "rerank_then_llmlingua2", "rerank_then_truncate", "B", "rerank_then_llmlingua2"),
    ]
    labels = ("A", "B", "C")
    tid_seq = 1
    for idx, (pid, qid, question, org, m_a, m_b, m_c, choice, winner) in enumerate(pairs):
        conv_id = 100 + idx
        run_id = f"cmp-run-{idx + 1:03d}"
        qh = query_hash(question)
        arms = (m_a, m_b, m_c)
        for arm_idx, method in enumerate(arms):
            prof = METHOD_PROFILES.get(method, METHOD_PROFILES["identity"])
            recv = 940 + (idx * 35)
            red_to = max(120, int(round(recv * prof["ratio"])))
            cut = max(0, recv - red_to)
            tok_out = 135 + (arm_idx * 12)
            ret_ms = 85 + (idx % 4) * 10
            red_ms = int(prof["reduce_ms"])
            llm_ms = int(prof["llm_ms"]) + (idx % 3) * 40
            total_ms = ret_ms + red_ms + llm_ms
            is_winner = method == winner
            likert_base = round(prof["likert"])
            traces.append(
                {
                    "id": f"TR-{tid_seq:04d}",
                    "session_id": f"SES-{pid}",
                    "participant_id": pid,
                    "query_id": qid,
                    "query": question,
                    "question": question,
                    "query_hash": qh,
                    "organism": org,
                    "answer": prof["answer_tpl"],
                    "method_id": method,
                    "conversation_id": conv_id,
                    "compare_run_id": run_id,
                    "ragas": {
                        "status": "ready",
                        "source": "mock-llm",
                        "faithfulness": prof["faithfulness"],
                        "answer_relevancy": prof["relevancy"],
                        "context_precision": prof["precision"],
                        "judge_model": "claude-haiku-mock",
                    },
                    "tokens_in": red_to + 160,
                    "tokens_out": tok_out,
                    "latency_ms": total_ms,
                    "retrieve_ms": ret_ms,
                    "reduce_ms": red_ms,
                    "reduce_done_from_t0_ms": ret_ms + red_ms,
                    "llm_send_from_t0_ms": ret_ms + red_ms + 8,
                    "llm_ms": llm_ms,
                    "answer_from_t0_ms": total_ms,
                    "tokens_received": recv,
                    "tokens_reduced_to": red_to,
                    "tokens_cut": cut,
                    "processing_speed_tok_s": round(recv / max(0.01, red_ms / 1000.0), 1),
                    "cost_claude_usd": round(((red_to + 160) * 3 + tok_out * 15) / 1_000_000, 6),
                    "cost_groq_usd": round(((red_to + 160) * 0.15 + tok_out * 0.6) / 1_000_000, 6),
                    "compression_ratio": round(1.0 - (red_to / recv), 4),
                    "retrieved": 4,
                    "retrieved_context": list(SAMPLE_CONTEXT_PARAGRAPHS),
                    "compressed_context_raw": prof["compressed_snippet"],
                    "compressed_context": prof["compressed_snippet"],
                    "kb_fingerprint": KB_FINGERPRINT,
                    "api_version": "v1",
                    "eval_kind": "compare",
                    "likert": {
                        "utilidad": min(5, max(1, likert_base + (1 if is_winner else 0))),
                        "claridad": min(5, max(1, likert_base)),
                        "completitud": min(5, max(1, likert_base)),
                        "confianza": min(5, max(1, likert_base)),
                        "overall": min(5, max(1, likert_base)),
                    },
                    "compare_choice": choice if is_winner else None,
                    "compare_label": labels[arm_idx],
                    "compare_winner_id": winner,
                    "at": iso_ago(hours=max(1, 20 - idx * 2)),
                }
            )
            tid_seq += 1
    return traces


INITIAL_FEEDBACK: list[dict[str, Any]] = [
    {
        "id": "FB-001",
        "participant_id": "P-001",
        "overall": 5,
        "failed": "",
        "missing": "Horarios de sucursales del interior.",
        "comment": "Las respuestas concisas y con pasos numerados fueron las más claras.",
        "submitted_at": iso_ago(hours=46),
    },
    {
        "id": "FB-002",
        "participant_id": "P-002",
        "overall": 4,
        "failed": "En una pregunta faltó el link del portal.",
        "missing": "",
        "comment": "Buen tiempo de respuesta en comparación A/B/C.",
        "submitted_at": iso_ago(hours=22),
    },
]

INITIAL_SNAPSHOTS: list[dict[str, Any]] = [
    {
        "id": "SNAP-2026-01",
        "at": iso_ago(hours=12),
        "created_at": iso_ago(hours=12),
        "label": "Corte mock inicial",
        "n_participants": 4,
        "n_traces": 24,
        "n_excluded": 1,
        "protocol_version": "v1.4",
        "kb_fingerprint": KB_FINGERPRINT,
        "seed": "ELM-2026-09",
        "sha256": "a94f3c8e21b7d0194b8c32e5f0d1a9c4b8f7e6a5d4c3b2a10987654321fedcba",
    }
]

INITIAL_AUDIT: list[dict[str, Any]] = [
    {
        "id": 1,
        "at": iso_ago(hours=1),
        "action": "compare_choice",
        "entity": "trace",
        "entity_id": "cmp-run-008",
        "participant_id": "P-003",
        "actor": "P-003",
        "actor_kind": "participant",
        "ip": "127.0.0.1",
        "user_agent": "Mozilla/5.0",
        "request_path": "/v1/compare/choice",
        "request_method": "POST",
        "summary": "Eligió B (rerank_then_llmlingua2)",
    },
    {
        "id": 2,
        "at": iso_ago(hours=3),
        "action": "identify",
        "entity": "participant",
        "entity_id": "P-003",
        "participant_id": "P-003",
        "actor": "P-003",
        "actor_kind": "participant",
        "ip": "127.0.0.1",
        "user_agent": "Mozilla/5.0",
        "request_path": "/v1/lab/identify",
        "request_method": "POST",
        "summary": "Ingreso participante P-003",
    },
]

INITIAL_BLOCKED_IPS: list[dict[str, Any]] = [
    {
        "ip": "198.51.100.42",
        "reason": "Demo de bloqueo en UI",
        "created_by": "admin",
        "created_at": iso_ago(hours=6),
        "last_hit_at": None,
    }
]


def build_salud_payload() -> dict[str, Any]:
    now = iso_ago()
    return {
        "host": {
            "at": now,
            "ncpu": 8,
            "host": {
                "cpu_approx_pct": 24.5,
                "load1": 1.42,
                "load5": 1.18,
                "load15": 0.95,
                "loadavg": "1.42 1.18 0.95",
                "mem_pct": 46.2,
                "mem_used_mb": 7392,
                "mem_total_mb": 16000,
                "disk_pct": 38.4,
            },
            "near_ceiling": [],
            "containers": [
                {
                    "compose_service": "api",
                    "name": "ELMISIO-MOCK-API",
                    "status": "running",
                    "cpu_pct": 4.2,
                    "budget_cpus": 2,
                    "mem_used_mb": 48,
                    "mem_pct": 2.4,
                    "budget_mem_gb": 2,
                    "near_ceiling": False,
                },
                {
                    "compose_service": "web-dev",
                    "name": "ELMISIO-TESIS-FRONTEND-DEV",
                    "status": "running",
                    "cpu_pct": 6.8,
                    "budget_cpus": 2,
                    "mem_used_mb": 310,
                    "mem_pct": 15.5,
                    "budget_mem_gb": 2,
                    "near_ceiling": False,
                },
            ],
        },
        "ops_summary": {
            "by_level": {"INFO": 42, "WARNING": 2, "ERROR": 0},
            "by_service": {"api": 30, "web-dev": 14},
            "error_count": 0,
            "warn_count": 2,
            "total": 44,
        },
        "failed_corr_ids": [],
        "compare_inflight": {"active": 0, "limit": 6, "queued": 0},
        "worker_queues": {"s4": 0, "pruning": 0, "llmlingua": 0, "summarization": 0},
    }


def build_host_history_rows(minutes: float = 60.0) -> list[dict[str, Any]]:
    steps = max(6, min(24, int(minutes // 3) or 12))
    rows: list[dict[str, Any]] = []
    for i in range(steps):
        mins_ago = (steps - i) * 3
        rows.append(
            {
                "at": iso_ago(minutes=mins_ago),
                "host": {
                    "load1": round(1.1 + 0.35 * ((i % 4) / 3), 2),
                    "mem_pct": round(43.0 + (i % 5) * 0.9, 1),
                    "cpu_approx_pct": round(18.0 + (i % 6) * 2.5, 1),
                },
            }
        )
    return rows


def build_ops_logs_rows() -> list[dict[str, Any]]:
    return [
        {
            "timestamp": iso_ago(minutes=12),
            "compose_service": "api",
            "container": "ELMISIO-MOCK-API",
            "level": "INFO",
            "corr_id": "corr-mock-001",
            "phase": "S4",
            "method": "POST",
            "duration_ms": 88,
            "msg": "mock S4 retrieval ok (4 chunks)",
        },
        {
            "timestamp": iso_ago(minutes=11),
            "compose_service": "api",
            "container": "ELMISIO-MOCK-API",
            "level": "INFO",
            "corr_id": "corr-mock-001",
            "phase": "S5",
            "technique": "rerank_then_llmlingua2",
            "duration_ms": 142,
            "msg": "mock S5 compression ok (CR=58%)",
        },
        {
            "timestamp": iso_ago(minutes=5),
            "compose_service": "api",
            "container": "ELMISIO-MOCK-API",
            "level": "WARNING",
            "corr_id": "corr-mock-002",
            "phase": "S6",
            "duration_ms": 920,
            "msg": "mock slow stream simulation",
        },
    ]
