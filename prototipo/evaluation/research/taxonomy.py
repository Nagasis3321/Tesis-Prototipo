"""Clasificación de consultas para filtros del dashboard tesista.

Organismo, complejidad y tipología documental se infieren del banco gold
(por id o prompt) y, si no hay match, por palabras clave. No exige columnas
nuevas en SQL: el corte ya tiene category/difficulty.
"""

from __future__ import annotations

from typing import Any, Optional

from prototipo.data.ledger import query_hash

COMPLEXITY_DIRECT = "directas"
COMPLEXITY_TEMPORAL = "temporales"
COMPLEXITY_MULTI = "multicriterio"

TYPOLOGY_TABLES = "tablas_aranceles"
TYPOLOGY_DATES = "fechas_calendarios"
TYPOLOGY_LISTS = "listas_requisitos"
TYPOLOGY_NARRATIVE = "guias_narrativas"

COMPLEXITY_FROM_DIFFICULTY = {
    "baja": COMPLEXITY_DIRECT,
    "media": COMPLEXITY_TEMPORAL,
    "alta": COMPLEXITY_MULTI,
}

COMPLEXITY_LABELS = {
    COMPLEXITY_DIRECT: "Directas / fácticas",
    COMPLEXITY_TEMPORAL: "Temporales / condicionales",
    COMPLEXITY_MULTI: "Multi-criterio / procedimentales",
}

TYPOLOGY_LABELS = {
    TYPOLOGY_TABLES: "Tablas y aranceles",
    TYPOLOGY_DATES: "Fechas y calendarios",
    TYPOLOGY_LISTS: "Listas de requisitos",
    TYPOLOGY_NARRATIVE: "Guías narrativas",
}

GOLD_META: dict[str, dict[str, str]] = {
    "G01": {
        "organismo": "RENAPER",
        "complexity": COMPLEXITY_DIRECT,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G02": {
        "organismo": "Transporte provincial",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_NARRATIVE,
    },
    "G03": {
        "organismo": "Policía / Municipio",
        "complexity": COMPLEXITY_DIRECT,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G04": {
        "organismo": "EMSA",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G05": {
        "organismo": "Hospital Madariaga",
        "complexity": COMPLEXITY_MULTI,
        "doc_typology": TYPOLOGY_DATES,
    },
    "G06": {
        "organismo": "Municipio / Tránsito",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G07": {
        "organismo": "EMSA",
        "complexity": COMPLEXITY_DIRECT,
        "doc_typology": TYPOLOGY_DATES,
    },
    "G08": {
        "organismo": "Municipio / Tránsito",
        "complexity": COMPLEXITY_DIRECT,
        "doc_typology": TYPOLOGY_NARRATIVE,
    },
    "G09": {
        "organismo": "RENAPER",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G10": {
        "organismo": "ATM",
        "complexity": COMPLEXITY_MULTI,
        "doc_typology": TYPOLOGY_TABLES,
    },
    "G11": {
        "organismo": "RENAPER",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G12": {
        "organismo": "Hospital Madariaga",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_DATES,
    },
    "G13": {
        "organismo": "EMSA",
        "complexity": COMPLEXITY_TEMPORAL,
        "doc_typology": TYPOLOGY_LISTS,
    },
    "G14": {
        "organismo": "Municipio / Tránsito",
        "complexity": COMPLEXITY_DIRECT,
        "doc_typology": TYPOLOGY_NARRATIVE,
    },
    "G15": {
        "organismo": "Municipio / Tránsito",
        "complexity": COMPLEXITY_DIRECT,
        "doc_typology": TYPOLOGY_NARRATIVE,
    },
}

_ORGANISMO_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("RENAPER", ("renaper", "dni", "pasaporte", "documento nacional")),
    ("ATM", ("atm", "impuesto", "inmobiliario", "patente", "arancel")),
    ("EMSA", ("emsa", "luz", "electricidad", "factura de luz")),
    ("Hospital Madariaga", ("madariaga", "hospital", "turno en un hospital", "salud pública")),
    ("ANSES", ("anses", "cuil", "mi anses", "asignación")),
    ("Transporte provincial", ("boleto estudiantil", "beeg", "transporte estudiantil")),
    ("Policía / Municipio", ("certificado de domicilio", "policía")),
    ("Municipio / Tránsito", ("licencia de conducir", "registro de conducir", "tránsito")),
)

_DATE_KEYS = (
    "fecha",
    "horario",
    "calendario",
    "vacun",
    "vencimiento",
    "turno",
    "hora",
)
_TABLE_KEYS = ("arancel", "tarifa", "monto", "tabla", "impuesto", "atm")
_LIST_KEYS = ("requisito", "necesito", "documentación", "papeles", "qué llev")


def _fold(text: str) -> str:
    return (text or "").lower()


def organismo_from_text(question: str, category: str = "") -> str:
    blob = f"{question} {category}"
    folded = _fold(blob)
    for name, keys in _ORGANISMO_KEYWORDS:
        if any(key in folded for key in keys):
            return name
    cat = (category or "").strip()
    if cat and cat.lower() not in {"general", ""}:
        return cat
    return "Otros"


def complexity_from_difficulty(difficulty: str = "") -> str:
    return COMPLEXITY_FROM_DIFFICULTY.get((difficulty or "").strip().lower(), COMPLEXITY_TEMPORAL)


def typology_from_text(question: str, category: str = "") -> str:
    folded = _fold(f"{question} {category}")
    if any(key in folded for key in _TABLE_KEYS):
        return TYPOLOGY_TABLES
    if any(key in folded for key in _DATE_KEYS):
        return TYPOLOGY_DATES
    if any(key in folded for key in _LIST_KEYS):
        return TYPOLOGY_LISTS
    return TYPOLOGY_NARRATIVE


def classify(
    question: str,
    *,
    gold_id: Optional[str] = None,
    category: str = "",
    difficulty: str = "",
    gold_rows: Optional[list[dict[str, Any]]] = None,
) -> dict[str, str]:
    """Devuelve organismo, complexity, doc_typology y etiquetas en castellano."""
    meta: dict[str, str] = {}
    gid = (gold_id or "").strip().upper()
    if gid in GOLD_META:
        meta = dict(GOLD_META[gid])
    q = (question or "").strip()
    qh = query_hash(q) if q else ""
    for row in gold_rows or []:
        prompt = str(row.get("prompt") or "").strip()
        rid = str(row.get("id") or row.get("gold_id") or "").strip().upper()
        if prompt == q or (qh and query_hash(prompt) == qh) or rid == gid:
            if rid in GOLD_META and not meta:
                meta = dict(GOLD_META[rid])
            if row.get("organismo"):
                meta["organismo"] = str(row["organismo"])
            if row.get("complexity"):
                meta["complexity"] = str(row["complexity"])
            if row.get("doc_typology"):
                meta["doc_typology"] = str(row["doc_typology"])
            category = category or str(row.get("category") or "")
            difficulty = difficulty or str(row.get("difficulty") or "")
            gid = gid or rid
            break
    organismo = meta.get("organismo") or organismo_from_text(q, category)
    complexity = meta.get("complexity") or complexity_from_difficulty(difficulty)
    typology = meta.get("doc_typology") or typology_from_text(q, category)
    return {
        "gold_id": gid,
        "organismo": organismo,
        "complexity": complexity,
        "complexity_label": COMPLEXITY_LABELS.get(complexity, complexity),
        "doc_typology": typology,
        "doc_typology_label": TYPOLOGY_LABELS.get(typology, typology),
        "category": category or "",
        "difficulty": difficulty or "",
    }


def facets_catalog() -> dict[str, Any]:
    organismos = [
        "ATM",
        "EMSA",
        "RENAPER",
        "Hospital Madariaga",
        "ANSES",
        "Transporte provincial",
        "Policía / Municipio",
        "Municipio / Tránsito",
        "Otros",
    ]
    seen = {row["organismo"] for row in GOLD_META.values()}
    for name in sorted(seen):
        if name not in organismos:
            organismos.insert(-1, name)
    return {
        "organismos": organismos,
        "complexities": [
            {"id": key, "label": label} for key, label in COMPLEXITY_LABELS.items()
        ],
        "typologies": [
            {"id": key, "label": label} for key, label in TYPOLOGY_LABELS.items()
        ],
    }
