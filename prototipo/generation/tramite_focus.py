"""Foco de trámite: banda de extensión, campos, filtro de contexto y extractive."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Iterable, Optional

from prototipo.core.chitchat import normalize_talk
from prototipo.core.context import (
    ChatTurn,
    ReducedContext,
    RepresentationKind,
    UserMessage,
)
from prototipo.core.message_filter import is_followup
from prototipo.evaluation.answer_logic import (
    DOMAIN_KEYWORDS,
    RIVAL_MARKERS,
    infer_domain,
)

FIELDS = ("sede", "horario", "documentos", "costo", "canal")

BANDS: dict[str, int] = {
    "ultracorta": 50,
    "corta": 80,
    "mediana": 100,
    "extendida": 140,
    "completa": 180,
}

FIELD_HINTS: dict[str, tuple[str, ...]] = {
    "sede": (
        "sede",
        "donde",
        "dónde",
        "direccion",
        "dirección",
        "posadas",
        "obera",
        "madariaga",
        "centro",
        "comisaria",
        "hospital",
        "av.",
        "avenida",
        "calle",
    ),
    "horario": (
        "horario",
        "lunes",
        "viernes",
        "sabado",
        "sábado",
        "atiende",
        "abre",
        "hs",
        "hora",
    ),
    "documentos": (
        "dni",
        "documento",
        "partida",
        "constancia",
        "fotocopia",
        "derivacion",
        "derivación",
        "requisito",
    ),
    "costo": ("costo", "precio", "gratis", "pesos", "$", "arancel"),
    "canal": (
        "whatsapp",
        "telefono",
        "teléfono",
        "http",
        "www",
        "online",
        "turno",
        "alegramed",
        "web",
        "mail",
        "correo",
    ),
}

DEFAULT_ORGANISM: dict[str, tuple[str, str]] = {
    "salud": ("madariaga", "Hospital Madariaga"),
    "dni": ("renaper", "RENAPER"),
    "boleto": ("boleto estudiantil", "Boleto Estudiantil Misionero"),
    "domicilio": ("comisaria", "comisaría de tu domicilio"),
    "cuil": ("anses", "ANSES"),
    "emsa": ("emsa", "Energía de Misiones (EMSA)"),
    "atm": ("atm", "ATM Misiones"),
    "licencia": ("municipalidad", "Municipalidad"),
}

_WORD_RE = re.compile(r"\S+")


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def clip_words(text: str, limit: int) -> str:
    words = _WORD_RE.findall(text or "")
    if len(words) <= limit:
        return (text or "").strip()
    clipped = " ".join(words[:limit]).rstrip(" ,;:")
    if clipped and clipped[-1] not in ".!?":
        clipped += "."
    return clipped


def history_blob(history: Optional[Iterable[ChatTurn | dict]]) -> str:
    parts: list[str] = []
    for row in history or []:
        if isinstance(row, ChatTurn):
            parts.append(row.content or "")
        elif isinstance(row, dict):
            parts.append(str(row.get("content") or ""))
        else:
            parts.append(str(row))
    return " ".join(parts)


def resolve_domain(question: str, history: Optional[Iterable] = None) -> Optional[str]:
    """Dominio de la pregunta actual. El historial solo cubre follow-ups sin trámite propio."""
    domain = infer_domain(question)
    if domain:
        return domain
    if is_followup(question):
        return infer_domain(history_blob(history))
    return None


def required_fields(question: str) -> list[str]:
    compact = normalize_talk(question)
    asked: list[str] = []
    if any(k in compact for k in ("horario", "hora", "atiende", "abre", "cuando")):
        asked.append("horario")
    if any(k in compact for k in ("documento", "que llevo", "qué llevo", "requisito", "papeles")):
        asked.append("documentos")
    if any(k in compact for k in ("donde", "dónde", "sede", "lugar", "direccion", "dirección")):
        asked.append("sede")
    if any(k in compact for k in ("costo", "precio", "cuanto sale", "cuánto sale", "gratis")):
        asked.append("costo")
    if any(k in compact for k in ("online", "whatsapp", "telefono", "teléfono", "web", "mail")):
        asked.append("canal")
    if any(k in compact for k in ("como", "cómo", "tramito", "pasos", "sacar turno", "renovar")):
        for field in ("sede", "documentos", "canal"):
            if field not in asked:
                asked.append(field)
    if not asked:
        if any(k in compact for k in ("que es", "qué es", "que significa")):
            asked = ["sede", "canal"]
        else:
            asked = list(FIELDS)
    ordered = [field for field in FIELDS if field in asked]
    return ordered or list(FIELDS)


def select_band(question: str, context: str = "") -> str:
    fields = required_fields(question)
    compact = normalize_talk(question)
    ctx_words = word_count(context)
    if compact.startswith("sirve") or "hace falta" in compact or compact.startswith("si "):
        return "ultracorta"
    if fields == ["horario"] or fields == ["costo"]:
        return "ultracorta"
    if len(fields) == 1:
        return "corta"
    if set(fields) <= {"sede", "horario"}:
        return "mediana"
    if "documentos" in fields and "sede" in fields:
        return "completa" if ctx_words > 80 else "extendida"
    if any(k in compact for k in ("como", "cómo", "tramito")):
        return "completa"
    if ctx_words < 40:
        return "corta"
    return "mediana"


def _has_hints(text: str, hints: tuple[str, ...]) -> bool:
    compact = normalize_talk(text)
    return any(normalize_talk(h) in compact for h in hints if h)


def _question_overlap(text: str, question: str) -> bool:
    q_tokens = [tok for tok in normalize_talk(question or "").split() if len(tok) > 3]
    if not q_tokens:
        return False
    compact = normalize_talk(text)
    return any(tok in compact for tok in q_tokens)


def _unit_keep(text: str, domain: Optional[str], question: str = "") -> bool:
    if not (text or "").strip():
        return False
    if not domain:
        return True
    keys = DOMAIN_KEYWORDS.get(domain, ())
    rivals = RIVAL_MARKERS.get(domain, ())
    hit = _has_hints(text, keys) if keys else True
    rival = _has_hints(text, rivals) if rivals else False
    if hit:
        return True
    if rival:
        return False
    if _question_overlap(text, question):
        return True
    return False


def _split_units(text: str) -> list[str]:
    parts = re.split(r"\n\s*\n+", text or "")
    units = [p.strip() for p in parts if p.strip()]
    if len(units) <= 1:
        units = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text or "") if p.strip()]
    return units or ([text.strip()] if (text or "").strip() else [])


def focus_text(text: str, question: str, history: Optional[Iterable] = None) -> str:
    """Filtra unidades rivales. Nunca deja vacío si el original tenía texto."""
    original = (text or "").strip()
    domain = resolve_domain(question, history)
    units = _split_units(original)
    if not units:
        return ""
    kept = [u for u in units if _unit_keep(u, domain, question)]
    if kept:
        return "\n\n".join(kept)
    # Regla dura: no wipe total → conservar original (el caller marca warning).
    return original


def focus_reduced_context(reduced: ReducedContext, query: UserMessage) -> ReducedContext:
    history = list(query.history or [])
    question = query.text or ""
    if reduced.kind == RepresentationKind.CHUNKS and reduced.chunks:
        domain = resolve_domain(question, history)
        original_chunks = list(reduced.chunks)
        kept = [
            chunk
            for chunk in original_chunks
            if _unit_keep(chunk.text, domain, question)
        ]
        if not kept and original_chunks:
            warnings = list(reduced.warnings)
            if "tramite_focus_kept_original" not in warnings:
                warnings.append("tramite_focus_kept_original")
            if "tramite_focus" not in warnings:
                warnings.append("tramite_focus")
            return replace(reduced, chunks=original_chunks, warnings=warnings)
        if kept == original_chunks:
            return reduced
        warnings = list(reduced.warnings)
        if "tramite_focus" not in warnings:
            warnings.append("tramite_focus")
        return replace(reduced, chunks=kept, warnings=warnings)
    try:
        original = reduced.as_text("tramite_focus")
    except Exception:
        original = reduced.text or ""
    domain = resolve_domain(question, history)
    units = _split_units(original)
    any_kept = any(_unit_keep(u, domain, question) for u in units) if units else False
    focused = focus_text(original, question, history)
    if focused.strip() == (original or "").strip():
        if (original or "").strip() and not any_kept:
            warnings = list(reduced.warnings)
            if "tramite_focus_kept_original" not in warnings:
                warnings.append("tramite_focus_kept_original")
            if "tramite_focus" not in warnings:
                warnings.append("tramite_focus")
            return replace(reduced, warnings=warnings)
        return reduced
    warnings = list(reduced.warnings)
    if "tramite_focus" not in warnings:
        warnings.append("tramite_focus")
    return replace(reduced, text=focused, warnings=warnings)


def _as_text_safe(reduced: ReducedContext) -> str:
    try:
        return reduced.as_text("prepare_context_for_llm") or ""
    except Exception:
        return reduced.text or ""


@dataclass(frozen=True)
class PreparedContext:
    """Texto de una sola técnica hacia su PackedPrompt. No mezcla el S4 de las otras."""

    reduced: ReducedContext
    context_raw: str
    context_sent: str
    warnings: list[str]


def prepare_context_for_llm(
    reduced: ReducedContext,
    query: UserMessage,
    *,
    technique_id: str = "",
    skip_focus: bool | None = None,
) -> PreparedContext:
    """Prepara el texto de documentos de esta técnica para su PackedPrompt.

    - `context_raw`: salida S5 de esta técnica, antes del foco.
    - `context_sent`: ese mismo texto (con foco de rivales). Nunca el S4 de las otras.
    """
    warnings: list[str] = list(reduced.warnings or [])
    context_raw = _as_text_safe(reduced)
    control = (technique_id or "").strip().lower() == "identity"
    do_skip = control if skip_focus is None else bool(skip_focus)

    if do_skip:
        return PreparedContext(
            reduced=reduced,
            context_raw=context_raw,
            context_sent=context_raw,
            warnings=warnings,
        )

    focused = focus_reduced_context(reduced, query)
    for w in focused.warnings or []:
        if w not in warnings:
            warnings.append(w)
    sent = _as_text_safe(focused)
    out_reduced = focused

    if context_raw.strip() and not sent.strip():
        sent = context_raw
        out_reduced = reduced
        if "tramite_focus_kept_original" not in warnings:
            warnings.append("tramite_focus_kept_original")

    if list(out_reduced.warnings or []) != warnings:
        out_reduced = replace(out_reduced, warnings=list(warnings))

    return PreparedContext(
        reduced=out_reduced,
        context_raw=context_raw,
        context_sent=sent,
        warnings=warnings,
    )


def default_organism_line(question: str, context: str, history: Optional[Iterable] = None) -> Optional[str]:
    domain = resolve_domain(question, history)
    if not domain or domain not in DEFAULT_ORGANISM:
        return None
    marker, label = DEFAULT_ORGANISM[domain]
    if normalize_talk(marker) not in normalize_talk(context):
        return None
    if domain == "salud":
        return f"Si es otro hospital, decime cuál. Respondo con {label}."
    return None


def _pick_lines(context: str, question: str, fields: list[str], limit: int) -> list[str]:
    units = _split_units(context)
    scored: list[tuple[int, str]] = []
    q_tokens = set(normalize_talk(question).split())
    for unit in units:
        compact = normalize_talk(unit)
        score = sum(1 for tok in q_tokens if len(tok) > 3 and tok in compact)
        for field in fields:
            if _has_hints(unit, FIELD_HINTS[field]):
                score += 3
        if score:
            scored.append((score, unit))
    scored.sort(key=lambda item: -item[0])
    picked: list[str] = []
    for _score, unit in scored:
        if unit not in picked:
            picked.append(unit)
        if len(picked) >= limit:
            break
    return picked


def extractive_citizen_answer(
    question: str,
    context: str,
    history: Optional[Iterable] = None,
) -> str:
    """Sintetiza 4–8 líneas con campos. No pega el documento crudo."""
    ctx = focus_text((context or "").strip(), question, history)
    fields = required_fields(question)
    band = select_band(question, ctx)
    budget = BANDS[band]
    if not ctx:
        missing = ", ".join(fields)
        return f"No figura en la información disponible: {missing}."

    lines: list[str] = []
    domain = resolve_domain(question, history)
    if domain == "salud" and "madariaga" in normalize_talk(ctx):
        lines.append("Hospital Madariaga (Posadas).")
    elif domain == "dni" and "renaper" in normalize_talk(ctx):
        lines.append("RENAPER en Misiones.")
    elif domain == "boleto" and "boleto" in normalize_talk(ctx):
        lines.append("Boleto estudiantil provincial.")
    elif domain == "emsa" and "emsa" in normalize_talk(ctx):
        lines.append("Energía de Misiones (EMSA).")
    elif domain == "atm" and "atm" in normalize_talk(ctx):
        lines.append("ATM Misiones.")

    facts = _pick_lines(ctx, question, fields, 8)
    for field in fields:
        hints = FIELD_HINTS[field]
        hit = next((fact for fact in facts if _has_hints(fact, hints)), None)
        if hit:
            snippet = hit if len(hit) < 220 else hit[:217].rstrip() + "…"
            lines.append(f"- {field.capitalize()}: {snippet}")
        else:
            lines.append(f"- {field.capitalize()}: no figura en la información disponible.")

    offer = default_organism_line(question, ctx, history)
    if offer and domain == "salud" and "otro hospital" not in normalize_talk(question):
        lines.append("Si es otro hospital, decime cuál.")

    text = "\n".join(lines).strip()
    return clip_words(text, budget)
