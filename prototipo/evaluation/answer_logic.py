"""Rúbrica determinista: ¿la respuesta es considerablemente lógica? Sin LLM."""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from prototipo.core.chitchat import normalize_talk

TECHNIQUE_LEAKS = (
    "llmlingua",
    "truncate_chars",
    "rerank_then",
    "method_id",
    "tecnica de reduccion",
    "técnica de reducción",
    "tecnicas de reduccion",
    "contexto comprimido",
    "analisis interno",
    "análisis interno",
    "checklist interno",
    "clasificacion:",
    "clasificación:",
    "campo pedido",
    "no hay fragmentos de tramites",
    "no hay fragmentos de trámites",
)

HISTORY_WITHOUT_HISTORY = (
    "segun el historial",
    "según el historial",
)

NO_HISTORY_WHEN_HISTORY = (
    "no hay historial",
    "no hay contexto previo",
    "no tengo contexto previo",
    "no hay mensajes previos",
)

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "dni": (
        "dni",
        "renaper",
        "documento nacional",
        "identificacion",
        "identificación",
        "sarmiento",
        "turno web",
    ),
    "boleto": (
        "boleto",
        "estudiantil",
        "transporte",
        "sube",
        "pasajes",
        "centros de atencion",
        "centros de atención",
    ),
    "domicilio": (
        "domicilio",
        "certificado",
        "comisaria",
        "comisaría",
        "policia",
        "policía",
        "radicacion",
        "radicación",
    ),
    "cuil": ("cuil", "anses", "mi anses", "clave fiscal anses"),
    "emsa": (
        "emsa",
        "luz",
        "corte",
        "0800",
        "energiademisiones",
        "medidor",
        "yaboti",
        "yabotí",
        "ayacucho",
        "oficina comercial",
        "energia de misiones",
        "energía de misiones",
    ),
    "atm": (
        "atm",
        "inmobiliario",
        "clave fiscal",
        "atmisiones",
        "agencia tributaria",
        "felix de azara",
        "félix de azara",
    ),
    "salud": (
        "turno",
        "hospital",
        "salud",
        "madariaga",
        "vacuna",
        "antigripal",
        "vacunatorio",
        "alegramed",
        "marconi",
        "guardia",
        "parquesalud",
    ),
    "licencia": (
        "licencia",
        "conducir",
        "transito",
        "tránsito",
        "municipalidad",
        "posadas.gov",
    ),
}

RIVAL_MARKERS: dict[str, tuple[str, ...]] = {
    "dni": ("emsa", "factura de luz", "castracion", "castración", "madariaga"),
    "boleto": ("renaper", "emsa factura", "imusa", "castracion", "castración", "intendente"),
    "domicilio": ("boleto estudiantil", "renaper"),
    "cuil": ("emsa", "boleto estudiantil"),
    "emsa": (
        "renaper",
        "alegramed",
        "boleto estudiantil",
        "clave fiscal",
        "municipalidad",
        "posadas.gov",
        "madariaga",
        "atmisiones",
        "calendario de vacunacion",
        "vacunacion",
    ),
    "atm": ("emsa", "renaper", "alegramed", "boleto estudiantil", "madariaga"),
    "salud": ("boleto estudiantil", "renaper dni", "energiademisiones"),
    "licencia": ("boleto estudiantil", "cuil", "emsa"),
}


def infer_domain(question: str) -> Optional[str]:
    compact = normalize_talk(question)
    if any(k in compact for k in ("dni", "renaper")):
        return "dni"
    if "boleto" in compact or "estudiantil" in compact or "pasajes" in compact:
        return "boleto"
    if "domicilio" in compact:
        return "domicilio"
    if "cuil" in compact or "anses" in compact:
        return "cuil"
    if any(
        k in compact
        for k in ("emsa", "corte de luz", "factura de luz", "energia de misiones", "energia misiones")
    ):
        return "emsa"
    if any(k in compact for k in ("atm", "inmobiliario", "clave fiscal", "agencia tributaria")):
        return "atm"
    if any(k in compact for k in ("hospital", "madariaga", "turno en un hospital", "salud publica")):
        return "salud"
    if any(k in compact for k in ("vacuna", "antigripal", "vacunatorio", "calendario de vacunacion")):
        return "salud"
    if "licencia" in compact or "conducir" in compact:
        return "licencia"
    if "turno" in compact:
        return "salud"
    return None


def _has_any(text: str, needles: Iterable[str]) -> bool:
    compact = normalize_talk(text)
    raw = (text or "").lower()
    for needle in needles:
        n = normalize_talk(needle)
        if n and n in compact:
            return True
        if needle.lower() in raw:
            return True
    return False


def evaluate_reply(
    question: str,
    answer: str,
    *,
    history: Optional[list[dict[str, str]]] = None,
    domain: Optional[str] = None,
) -> dict[str, Any]:
    """Puntúa una respuesta ciudadana. quality 1–5; considerable_logic si ≥4 y sin graves."""
    history = history or []
    has_history = any((row.get("role") == "user" and (row.get("content") or "").strip()) for row in history)
    text = (answer or "").strip()
    graves: list[str] = []
    notes: list[str] = []
    domain = domain or infer_domain(question)

    if not text:
        graves.append("respuesta_vacia")
    if text.lower() == (question or "").strip().lower():
        graves.append("eco_de_pregunta")
    if text.startswith("[echo:"):
        graves.append("modo_eco")
    if _has_any(text, TECHNIQUE_LEAKS):
        graves.append("filtra_tecnica_o_prompt")
    if not has_history and _has_any(text, HISTORY_WITHOUT_HISTORY):
        graves.append("cita_historial_inexistente")
    if has_history and _has_any(text, NO_HISTORY_WHEN_HISTORY):
        graves.append("ignora_historial")

    if domain:
        keys = DOMAIN_KEYWORDS.get(domain, ())
        rivals = RIVAL_MARKERS.get(domain, ())
        grounded = _has_any(text, keys)
        mixed = _has_any(text, rivals) and not grounded
        if mixed:
            graves.append("mezcla_tramites")
        if grounded:
            notes.append("ancla_de_dominio")
        elif text and "no " in normalize_talk(text) and any(
            token in normalize_talk(text) for token in ("no figura", "no tengo", "no hay informacion", "no hay información")
        ):
            notes.append("admite_falta_de_dato")
        elif text and not graves:
            notes.append("sin_ancla_explicita")

    structured = bool(re.search(r"(^|\n)\s*(\d+[\).]|[-*•])\s+\S", text)) or text.count("\n") >= 2
    if structured:
        notes.append("estructura_ciudadana")

    too_raw = len(text) > 1600 and text.count("\n\n") >= 6
    if too_raw:
        notes.append("posible_volcado")

    quality = 5
    if graves:
        quality = 1
    else:
        if "ancla_de_dominio" not in notes and "admite_falta_de_dato" not in notes:
            quality -= 1
        if "estructura_ciudadana" not in notes:
            quality -= 1
        if "posible_volcado" in notes:
            quality -= 1
        if "sin_ancla_explicita" in notes:
            quality -= 1
        if has_history and "ignora_historial" not in graves:
            follow = normalize_talk(question)
            if any(tok in follow for tok in ("y el", "donde", "que documento", "sirve si", "hace falta")):
                notes.append("followup_con_historial")
        quality = max(2, min(5, quality))

    considerable = quality >= 4 and not graves
    return {
        "quality": quality,
        "considerable_logic": considerable,
        "graves": graves,
        "notes": notes,
        "domain": domain,
        "chars": len(text),
    }


def evaluate_compare_turn(
    question: str,
    answers: dict[str, str],
    *,
    history: Optional[list[dict[str, str]]] = None,
    domain: Optional[str] = None,
) -> dict[str, Any]:
    scored = {
        label: evaluate_reply(question, text, history=history, domain=domain)
        for label, text in answers.items()
    }
    best_label = max(scored, key=lambda k: (scored[k]["considerable_logic"], scored[k]["quality"], -len(scored[k]["graves"])))
    n_ok = sum(1 for row in scored.values() if row["considerable_logic"])
    n_grave = sum(1 for row in scored.values() if row["graves"])
    return {
        "question": question,
        "by_label": scored,
        "best_label": best_label,
        "n_considerable": n_ok,
        "n_grave": n_grave,
        "turn_ok": n_ok >= 1 and n_grave == 0,
    }
