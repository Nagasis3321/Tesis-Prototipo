"""Catálogo de temas y modelos de pregunta para el paso 3 (chat).

Fuente: las 9 carpetas reales de KB ElMisio + `questions_30.yaml`.
El banco gold del laboratorio se suma sin duplicar el texto de la consulta.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from prototipo.lab.seed import GOLD, SUGGESTED_EXTRA

HERE = Path(__file__).resolve().parent
CAMPAIGN_QUESTIONS = HERE / "campaign_s5" / "questions_30.yaml"

_PUNCT = re.compile(r"[¿?¡!.,;:]+")
_SPACE = re.compile(r"\s+")

# Orden = carpetas de `base_conocimiento_resumido`. El `guide` arma la consulta;
# `ask` se usa si ese tema no tiene un modelo pendiente.
TOPIC_META: list[dict[str, str]] = [
    {
        "id": "renaper",
        "category": "Registro nacional de las personas",
        "short": "RENAPER",
        "blurb": "DNI, pasaporte, sede de Posadas, horarios y aranceles.",
        "guide": "Quiero consultar un trámite de RENAPER en Posadas:",
        "ask": "¿Qué trámites de DNI o pasaporte cubre RENAPER en Posadas?",
        "code": "DNI",
    },
    {
        "id": "atm",
        "category": "Agencia tributaria de Misiones",
        "short": "ATM",
        "blurb": "Clave fiscal, situación impositiva y pago de impuestos provinciales.",
        "guide": "Quiero consultar un trámite de ATM Misiones:",
        "ask": "¿Qué trámites cubre la Agencia Tributaria de Misiones?",
        "code": "ATM",
    },
    {
        "id": "beg",
        "category": "Boleto estudiantil gratuito",
        "short": "Boleto estudiantil",
        "blurb": "Alta, pasajes mensuales, renovación y horarios del CAU.",
        "guide": "Quiero consultar el boleto estudiantil gratuito:",
        "ask": "¿Cómo funciona el boleto estudiantil gratuito en Misiones?",
        "code": "BEG",
    },
    {
        "id": "emsa",
        "category": "Energia de Misiones SA",
        "short": "EMSA",
        "blurb": "Oficinas comerciales, cortes de luz, pagos y reclamos.",
        "guide": "Quiero consultar un trámite o reclamo de EMSA:",
        "ask": "¿Qué trámites y reclamos cubre EMSA en Posadas?",
        "code": "EMSA",
    },
    {
        "id": "madariaga",
        "category": "Hospital Madariaga",
        "short": "Hospital Madariaga",
        "blurb": "Turnos, ALEGRAMED, documentos y guardia.",
        "guide": "Quiero consultar un trámite del Hospital Madariaga:",
        "ask": "¿Cómo saco un turno en el Hospital Madariaga?",
        "code": "HM",
    },
    {
        "id": "elmisio",
        "category": "Informacion general del ChatBot",
        "short": "ElMisio",
        "blurb": "Qué cubre el chatbot, cómo usarlo y qué datos no pide.",
        "guide": "Quiero saber qué cubre ElMisio:",
        "ask": "¿Qué trámites cubre el chatbot ElMisio?",
        "code": "BOT",
    },
    {
        "id": "muni",
        "category": "Municipalidad de Posadas",
        "short": "Municipalidad",
        "blurb": "Licencia de conducir, residencia y habilitación comercial.",
        "guide": "Quiero consultar un trámite de la Municipalidad de Posadas:",
        "ask": "¿Qué trámites cubre la Municipalidad de Posadas?",
        "code": "MUNI",
    },
    {
        "id": "policia",
        "category": "Policia de Misiones",
        "short": "Policía",
        "blurb": "Certificado de domicilio, denuncias y antecedentes.",
        "guide": "Quiero consultar un trámite de la Policía de Misiones:",
        "ask": "¿Qué trámites cubre la Policía de Misiones?",
        "code": "POL",
    },
    {
        "id": "vacunas",
        "category": "Salud publica (Calendarios de vacunacion)",
        "short": "Vacunación",
        "blurb": "Calendario provincial, antigripal y vacunación infantil.",
        "guide": "Quiero consultar el calendario de vacunación en Misiones:",
        "ask": "¿Cuáles son las vacunas del calendario de vacunación en Misiones?",
        "code": "VAC",
    },
]

GOLD_TOPIC = {
    "Identidad": "Registro nacional de las personas",
    "Transporte": "Boleto estudiantil gratuito",
    "Domicilio": "Policia de Misiones",
    "ANSES": "Registro nacional de las personas",
    "Energía": "Energia de Misiones SA",
    "Salud": "Hospital Madariaga",
    "Tránsito": "Municipalidad de Posadas",
    "Municipio": "Municipalidad de Posadas",
    "Tributos": "Agencia tributaria de Misiones",
}


def normalize_prompt(text: str) -> str:
    raw = unicodedata.normalize("NFD", (text or "").lower())
    stripped = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    cleaned = _PUNCT.sub(" ", stripped)
    return _SPACE.sub(" ", cleaned).strip()


def _campaign_rows() -> list[dict[str, Any]]:
    path = CAMPAIGN_QUESTIONS
    if not path.is_file():
        return []
    try:
        import yaml
    except ImportError:
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        rows = list(data)
    else:
        rows = list((data or {}).get("questions") or (data or {}).get("items") or [])
    out: list[dict[str, Any]] = []
    for item in rows:
        prompt = str(item.get("question") or item.get("prompt") or "").strip()
        if not prompt:
            continue
        out.append(
            {
                "id": str(item.get("id") or "").strip(),
                "category": str(item.get("category") or "General").strip(),
                "difficulty": str(item.get("difficulty") or "media").strip(),
                "prompt": prompt,
                "source": "campaign",
            }
        )
    return out


def _gold_rows(seen: set[str]) -> list[dict[str, Any]]:
    extra: list[dict[str, Any]] = []
    for item in GOLD:
        prompt = str(item.get("prompt") or "").strip()
        key = normalize_prompt(prompt)
        if not prompt or key in seen:
            continue
        seen.add(key)
        original = str(item.get("category") or "General").strip()
        extra.append(
            {
                "id": str(item.get("id") or "").strip(),
                "category": GOLD_TOPIC.get(original, original),
                "difficulty": str(item.get("difficulty") or "media").strip(),
                "prompt": prompt,
                "source": "gold",
            }
        )
    return extra


def _extra_rows(seen: set[str]) -> list[dict[str, Any]]:
    extra: list[dict[str, Any]] = []
    for item in SUGGESTED_EXTRA:
        prompt = str(item.get("prompt") or "").strip()
        key = normalize_prompt(prompt)
        if not prompt or key in seen:
            continue
        seen.add(key)
        original = str(item.get("category") or "General").strip()
        extra.append(
            {
                "id": str(item.get("id") or "").strip(),
                "category": GOLD_TOPIC.get(original, original),
                "difficulty": str(item.get("difficulty") or "media").strip(),
                "prompt": prompt,
                "source": "extra",
            }
        )
    return extra


def prompts_catalog() -> dict[str, Any]:
    """Temas (9 organismos) + modelos de pregunta ordenados por tema."""
    questions = _campaign_rows()
    seen = {normalize_prompt(row["prompt"]) for row in questions}
    questions.extend(_gold_rows(seen))
    questions.extend(_extra_rows(seen))
    by_category: dict[str, list[dict[str, Any]]] = {}
    for row in questions:
        by_category.setdefault(row["category"], []).append(row)

    topics: list[dict[str, Any]] = []
    for meta in TOPIC_META:
        models = list(by_category.get(meta["category"]) or [])
        topics.append(
            {
                "id": meta["id"],
                "category": meta["category"],
                "short": meta["short"],
                "blurb": meta["blurb"],
                "guide": meta["guide"],
                "ask": meta["ask"],
                "code": meta["code"],
                "count": len(models),
            }
        )

    ordered: list[dict[str, Any]] = []
    used: set[str] = set()
    for meta in TOPIC_META:
        for row in by_category.get(meta["category"]) or []:
            key = row["id"] or normalize_prompt(row["prompt"])
            if key in used:
                continue
            used.add(key)
            ordered.append(row)
    for row in questions:
        key = row["id"] or normalize_prompt(row["prompt"])
        if key in used:
            continue
        used.add(key)
        ordered.append(row)

    return {
        "api_version": "v1",
        "topics": topics,
        "questions": ordered,
        "n_topics": len(topics),
        "n_questions": len(ordered),
    }
