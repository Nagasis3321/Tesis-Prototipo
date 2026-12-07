"""Filtro rivales + intent + pasajes enfocado sobre C_ret S4 (antes de S5).

Objetivo FASE1.5:
- Menos ruido cross-org (rival filter).
- Reordenar / recortar por intent (horario, costo, contacto, …).
- De chunks PDF gigantes → ventanas cortas con la señal útil.
- Tope de chars hacia S5 (baja tokens_in → menos wall en LLMLingua/summarization).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional

from prototipo.core.chitchat import normalize_talk
from prototipo.core.context import CandidateSet, Chunk, UserMessage
from prototipo.evaluation.answer_logic import DOMAIN_KEYWORDS, RIVAL_MARKERS, infer_domain
from prototipo.generation.s4_sections import select_sections
from prototipo.generation.tramite_focus import resolve_domain

_INTENT_HORARIO = (
    "horario",
    "atiende",
    "abre",
    "cierra",
    "lunes",
    "viernes",
    "hs",
    "horas",
)
_INTENT_COSTO = (
    "arancel",
    "costo",
    "precio",
    "cuanto",
    "cuánto",
    "sale",
    "tarifa",
    "pesos",
    "gratis",
    "$",
    "abonar",
    "paga",
)
_INTENT_REQUISITOS = (
    "requisito",
    "requisitos",
    "documentacion",
    "documentación",
    "dni",
    "tramite",
    "trámite",
    "necesito",
    "papeles",
)
_INTENT_CONTACTO = (
    "telefono",
    "teléfono",
    "contacto",
    "email",
    "whatsapp",
    "llamar",
    "0800",
    "url",
    "web",
)
_INTENT_PAGO = (
    "pago",
    "pagar",
    "boleta",
    "clave fiscal",
    "abonar",
    "transferencia",
)

# Dominio tesis → substrings típicos de category_norm ElMisio.
_DOMAIN_CATEGORY_HINTS: dict[str, tuple[str, ...]] = {
    "emsa": ("energia", "emsa", "misiones sa"),
    "atm": ("tributaria", "atm", "agencia tributaria"),
    "salud": ("madariaga", "salud", "vacun", "hospital"),
    "dni": ("renaper", "registro nacional", "personas"),
    "boleto": ("boleto", "estudiantil", "beeg"),
    "domicilio": ("policia", "policía"),
    "licencia": ("municipalidad", "posadas"),
    "cuil": ("anses",),
}

_INTENT_NEEDLES: dict[str, tuple[str, ...]] = {
    "horario": _INTENT_HORARIO,
    "costo": _INTENT_COSTO,
    "contacto": _INTENT_CONTACTO,
    "requisitos": _INTENT_REQUISITOS,
    "pago": _INTENT_PAGO,
}


def _env_flag(name: str, default: bool = True) -> bool:
    raw = (os.environ.get(name) or "").strip().lower()
    if not raw:
        return default
    return raw not in {"0", "false", "no", "off"}


def _env_int(name: str, default: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def resolve_intent(question: str) -> str:
    compact = normalize_talk(question or "")
    # Costo antes que requisitos: "cuánto sale el arancel del DNI" no es solo requisitos.
    if any(k in compact for k in ("arancel", "precio", "cuanto sale", "cuánto sale", "tarifa")):
        return "costo"
    if any(k in compact for k in ("costo", "gratis", "pesos")) and any(
        k in compact for k in ("cuanto", "cuánto", "sale", "vale", "sale el")
    ):
        return "costo"
    if any(k in compact for k in _INTENT_HORARIO):
        return "horario"
    if any(k in compact for k in ("pagar", "pago el", "como pago", "cómo pago", "boleta")):
        return "pago"
    if any(k in compact for k in _INTENT_CONTACTO):
        return "contacto"
    if any(k in compact for k in _INTENT_REQUISITOS):
        return "requisitos"
    if any(k in compact for k in _INTENT_COSTO):
        return "costo"
    return "general"


def _intent_score(text: str, intent: str) -> int:
    compact = normalize_talk(text or "")
    needles = _INTENT_NEEDLES.get(intent) or ()
    if not needles:
        return 0
    return sum(1 for n in needles if normalize_talk(n) in compact)


def _category_of(chunk: Chunk) -> str:
    meta = chunk.metadata or {}
    raw = (
        meta.get("category_norm")
        or meta.get("category")
        or meta.get("categoria")
        or ""
    )
    return normalize_talk(str(raw))


def _category_matches_domain(cat: str, domain: str) -> bool:
    if not cat or not domain:
        return False
    hints = _DOMAIN_CATEGORY_HINTS.get(domain, ())
    return any(h in cat for h in hints if h)


def _has_hints(text: str, hints: tuple[str, ...]) -> bool:
    compact = normalize_talk(text)
    return any(normalize_talk(h) in compact for h in hints if h)


def _chunk_keep(chunk: Chunk, domain: Optional[str], question: str) -> bool:
    text = chunk.text or ""
    if not text.strip():
        return False
    if not domain:
        return True
    cat = _category_of(chunk)
    if cat and _category_matches_domain(cat, domain):
        return True
    if cat:
        for other, hints in _DOMAIN_CATEGORY_HINTS.items():
            if other == domain:
                continue
            if any(h in cat for h in hints if h):
                return False
    keys = DOMAIN_KEYWORDS.get(domain, ())
    rivals = RIVAL_MARKERS.get(domain, ())
    if keys and _has_hints(text, keys):
        return True
    if rivals and _has_hints(text, rivals):
        return False
    q_tokens = [tok for tok in normalize_talk(question or "").split() if len(tok) > 3]
    compact = normalize_talk(text)
    if q_tokens and any(tok in compact for tok in q_tokens):
        return True
    return False


# Tokens de org/lugar que saturan el PDF entero y no localizan el intent.
_NOISE_QUESTION_TOKENS = frozenset(
    {
        "emsa",
        "posadas",
        "misiones",
        "renaper",
        "anses",
        "oficina",
        "oficinas",
        "organismo",
        "municipalidad",
        "hospital",
        "madariaga",
        "atm",
        "agencia",
        "tributaria",
        "servicio",
        "tramite",
        "tramites",
        "consulta",
        "necesito",
        "saber",
        "donde",
        "como",
        "cual",
        "tiene",
        "sobre",
    }
)


def _dedupe_needles(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for n in items:
        raw = (n or "").strip()
        if not raw:
            continue
        # "$" y similares: normalize_talk los vacía; conservar literal.
        key = normalize_talk(raw) or raw.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(raw)
    return out


def _question_needles(question: str, intent: str) -> tuple[list[str], list[str]]:
    """Primarias = intent/anclas; secundarias = tokens de pregunta sin ruido de org."""
    primary: list[str] = []
    for n in _INTENT_NEEDLES.get(intent) or ():
        if n:
            primary.append(n)
    if intent == "costo":
        primary.extend(["costo:", "costo", "$", "7,500", "7500", "29,500", "gratis", "arancel"])
    elif intent == "horario":
        primary.extend(["horario:", "horario", "lunes", "viernes", "07:00", "13:45", "8 a 14", "hs"])
    elif intent == "pago":
        primary.extend(["pago", "boleta", "web", "atmisiones", "débito", "debito", "crédito", "credito"])
    elif intent == "contacto":
        primary.extend(["teléfono", "telefono", "0800", "@", "www"])
    elif intent == "requisitos":
        primary.extend(["requisito", "documentacion", "documentación", "presentar"])

    secondary: list[str] = []
    for tok in normalize_talk(question or "").split():
        if len(tok) < 4 or tok in _NOISE_QUESTION_TOKENS:
            continue
        secondary.append(tok)
    return _dedupe_needles(primary)[:20], _dedupe_needles(secondary)[:12]


_BOUNDARY_NEEDLES = frozenset(
    {
        "paga",
        "pago",
        "sale",
        "hs",
        "web",
        "url",
        "dni",
        "atm",
        "vale",
        "abre",
        "cierra",
        "costo",  # no matchear dentro de "costos" del padding
        "precio",
        "tarifa",
        "arancel",
        "horario",
        "gratis",
        "pesos",
    }
)


def _is_boundary_hit(text: str, start: int, length: int) -> bool:
    """Evita que 'paga' matchee dentro de 'pago'/'pagar' a medias o prefijos."""
    before = text[start - 1] if start > 0 else " "
    after = text[start + length] if start + length < len(text) else " "
    return not (before.isalnum()) and not (after.isalnum())


def _collect_hits(lower: str, needles: list[str]) -> list[tuple[int, int]]:
    """Lista (posición, peso dummy); el caller asigna el peso real."""
    hits: list[tuple[int, int]] = []
    for n in needles:
        needle = (n or "").lower()
        if not needle:
            continue
        need_boundary = needle in _BOUNDARY_NEEDLES or (
            len(needle) <= 3 and needle.isalnum()
        )
        start = 0
        while True:
            i = lower.find(needle, start)
            if i < 0:
                break
            if not need_boundary or _is_boundary_hit(lower, i, len(needle)):
                hits.append((i, 1))
            start = i + max(1, len(needle))
    return hits


def _find_windows(
    text: str,
    primary: list[str],
    secondary: list[str],
    window: int,
) -> list[tuple[int, int, int]]:
    """Ventanas (start, end, score). Prioriza agujas de intent sobre tokens de org."""
    if not text:
        return []
    lower = text.lower()
    primary_hits = [(i, 3) for i, _ in _collect_hits(lower, primary)]
    # Solo usar secundarias si no hay señal de intent (evita EMSA×N en el padding).
    if primary_hits:
        hits = primary_hits
    else:
        hits = [(i, 1) for i, _ in _collect_hits(lower, secondary)]
    if not hits:
        return []
    hits.sort(key=lambda h: h[0])
    windows: list[tuple[int, int, int]] = []
    for h, _w in hits:
        # Ventana compacta: no expandir por una línea de padding kilométrica.
        a = max(0, h - window // 4)
        b = min(len(text), h + (3 * window) // 4)
        line_start = text.rfind("\n", a, h + 1)
        if line_start >= a:
            a = line_start + 1
        elif a > 0:
            # Cortar en fin de oración cercano si no hay salto de línea.
            dot = text.rfind(". ", a, h)
            if dot >= a and h - (dot + 2) <= window // 3:
                a = dot + 2
        line_end = text.find("\n", h, b)
        if line_end > h and line_end < b:
            # incluir 1–2 líneas más si entran en la ventana
            nxt = text.find("\n", line_end + 1, b)
            b = (nxt if nxt > 0 else line_end) + 1
            b = min(b, len(text), a + window)
        b = min(len(text), max(b, min(len(text), h + 80)), a + window)
        score = sum(w for x, w in hits if a <= x < b)
        windows.append((a, b, score))
    windows.sort(key=lambda w: (w[0], -w[2]))
    merged: list[tuple[int, int, int]] = []
    for a, b, s in windows:
        if not merged:
            merged.append((a, b, s))
            continue
        pa, pb, ps = merged[-1]
        if a <= pb + 40:
            merged[-1] = (pa, max(pb, b), max(ps, s) + 1)
        else:
            merged.append((a, b, s))
    merged.sort(key=lambda w: (-w[2], w[0]))
    return merged


def extract_passages_for_intent(
    text: str,
    *,
    intent: str,
    question: str,
    window: int | None = None,
    max_passages: int | None = None,
    max_chars: int | None = None,
) -> list[str]:
    """Recorta un chunk largo a 1..N pasajes centrados en el intent."""
    raw = (text or "").strip()
    if not raw:
        return []
    window = window if window is not None else _env_int("TESIS_S4_PASSAGE_WINDOW", 900)
    max_passages = (
        max_passages
        if max_passages is not None
        else _env_int("TESIS_S4_MAX_PASSAGES", 3)
    )
    max_chars = (
        max_chars if max_chars is not None else _env_int("TESIS_S4_CHUNK_MAX_CHARS", 1600)
    )
    max_passages = max(1, min(6, max_passages))
    window = max(300, min(2000, window))
    max_chars = max(400, min(8000, max_chars))

    if len(raw) <= max_chars and _intent_score(raw, intent) > 0:
        return [raw]
    if len(raw) <= max_chars and intent == "general":
        return [raw]

    primary, secondary = _question_needles(question, intent)
    wins = _find_windows(raw, primary, secondary, window)
    passages: list[str] = []
    used = 0
    for a, b, _s in wins[:max_passages]:
        snippet = raw[a:b].strip()
        if not snippet:
            continue
        if a > 0 and not snippet.startswith("…"):
            snippet = "…" + snippet
        if b < len(raw) and not snippet.endswith("…"):
            snippet = snippet + "…"
        # Evitar duplicar el mismo tramo casi idéntico.
        if any(snippet in p or p in snippet for p in passages):
            continue
        passages.append(snippet)
        used += len(snippet)
        if used >= max_chars:
            break
    if passages:
        return passages

    # Fallback: si hay intent score en cola/medio, no devolver solo la cabeza.
    if intent != "general":
        mid = max(0, len(raw) // 3)
        for start in (mid, max(0, len(raw) - max_chars), 0):
            piece = raw[start : start + max_chars].rstrip()
            if _intent_score(piece, intent) > 0:
                if start > 0:
                    piece = "…" + piece
                if start + max_chars < len(raw):
                    piece = piece + "…"
                return [piece]

    head = raw[:max_chars].rstrip()
    if len(raw) > max_chars:
        head = head + "…"
    return [head]


def _apply_char_budget(chunks: list[Chunk], budget: int) -> list[Chunk]:
    if budget <= 0 or not chunks:
        return chunks
    kept: list[Chunk] = []
    used = 0
    for ch in chunks:
        text = (ch.text or "").strip()
        if not text:
            continue
        if used >= budget:
            break
        room = budget - used
        if len(text) <= room:
            kept.append(ch)
            used += len(text)
            continue
        # último trozo: recortar
        cut = text[:room].rstrip() + "…"
        meta = dict(ch.metadata or {})
        meta["s4_budget_truncated"] = True
        kept.append(
            Chunk(id=ch.id, text=cut, score=ch.score, metadata=meta)
        )
        used = budget
        break
    return kept or chunks[:1]


def _focus_chunks(
    chunks: list[Chunk],
    *,
    intent: str,
    question: str,
) -> tuple[list[Chunk], list[str]]:
    """Pasa chunks largos a pasajes; devuelve (chunks, warnings)."""
    if not _env_flag("TESIS_S4_PASSAGE_FOCUS", default=True):
        return chunks, []
    warnings: list[str] = []
    out: list[Chunk] = []
    for ch in chunks:
        text = ch.text or ""
        passages = extract_passages_for_intent(text, intent=intent, question=question)
        if not passages:
            out.append(ch)
            continue
        if len(passages) == 1 and passages[0] == text.strip():
            out.append(ch)
            continue
        warnings.append("s4_passage_focus")
        meta_base = dict(ch.metadata or {})
        meta_base["s4_passage_focus"] = True
        meta_base["s4_passage_intent"] = intent
        meta_base["s4_source_chunk_id"] = ch.id
        for i, passage in enumerate(passages):
            cid = ch.id if len(passages) == 1 else f"{ch.id}#p{i}"
            out.append(
                Chunk(
                    id=cid,
                    text=passage,
                    score=float(ch.score or 0.0) + (0.01 * (len(passages) - i)),
                    metadata=dict(meta_base),
                )
            )
    # Reordenar por intent score tras el foco
    out = sorted(
        out,
        key=lambda c: (-_intent_score(c.text or "", intent), -(c.score or 0.0)),
    )
    return out, warnings


@dataclass(frozen=True)
class FilteredS4Context:
    candidates: CandidateSet
    retrieved_texts: list[str]
    intent: str
    domain: Optional[str]
    soft_route_mode: str
    warnings: list[str]
    extras: dict[str, Any]


def filter_candidates_for_query(
    candidates: CandidateSet | None,
    question: str,
    history: Optional[Iterable] = None,
    *,
    soft_route_mode: str = "",
) -> FilteredS4Context:
    """Filtra rivales, enfoca pasajes por intent y aplica presupuesto pre-S5."""
    enabled = _env_flag("TESIS_S4_RIVAL_FILTER", default=True)
    intent = resolve_intent(question)
    domain = resolve_domain(question, history) or infer_domain(question)
    chunks = list(getattr(candidates, "chunks", None) or [])
    warnings: list[str] = []
    mode = (soft_route_mode or "").strip() or "unknown"
    n_pre = len(chunks)
    chars_pre = sum(len(c.text or "") for c in chunks)

    if not chunks:
        empty = candidates or CandidateSet(chunks=[])
        return FilteredS4Context(
            candidates=empty,
            retrieved_texts=[],
            intent=intent,
            domain=domain,
            soft_route_mode=mode,
            warnings=warnings,
            extras={
                "s4_intent": intent,
                "s4_domain": domain,
                "soft_route_mode": mode,
                "rival_filter": False,
            },
        )

    kept = chunks
    if enabled and domain:
        filtered = [c for c in chunks if _chunk_keep(c, domain, question)]
        if filtered:
            kept = filtered
            if len(filtered) < len(chunks):
                warnings.append("s4_rival_filter")
        else:
            warnings.append("s4_rival_filter_kept_original")
            kept = chunks

    scored = sorted(
        enumerate(kept),
        key=lambda pair: (-_intent_score(pair[1].text or "", intent), pair[0]),
    )
    ordered = [c for _, c in scored]
    if ordered != kept:
        warnings.append("s4_intent_reorder")
        kept = ordered

    budget = _env_int("TESIS_S4_MAX_CHARS_PRE_S5", 2800)
    max_n = _env_int("TESIS_S4_FINAL_K_FOCUSED", 4)
    max_n = max(1, min(8, max_n))
    section_info: dict[str, Any] = {}
    sections_on = _env_flag("TESIS_S4_SECTION_FOCUS", default=True) and _env_flag(
        "TESIS_S4_PASSAGE_FOCUS", default=True
    )
    picked: list[Chunk] = []
    if sections_on:
        picked, section_info = select_sections(
            kept, question, intent=intent, budget=budget, max_n=max_n
        )
    if picked:
        warnings.append("s4_section_focus")
        if section_info.get("s4_topic_miss"):
            warnings.append("s4_topic_miss")
        kept = picked
    else:
        focused, focus_warns = _focus_chunks(kept, intent=intent, question=question)
        for w in focus_warns:
            if w not in warnings:
                warnings.append(w)
        kept = focused

    before_budget = sum(len(c.text or "") for c in kept)
    kept = _apply_char_budget(kept, budget)
    after_budget = sum(len(c.text or "") for c in kept)
    if after_budget < before_budget:
        warnings.append("s4_char_budget")

    if len(kept) > max_n:
        kept = kept[:max_n]
        warnings.append("s4_final_k_cap")

    route = getattr(candidates, "route", None) if candidates else None
    out_set = (
        CandidateSet(chunks=kept, route=route)
        if route is not None
        else CandidateSet(chunks=kept)
    )
    texts = [c.text for c in kept if (c.text or "").strip()]
    extras = {
        "s4_intent": intent,
        "s4_domain": domain,
        "soft_route_mode": mode,
        "rival_filter": enabled,
        "n_pre_filter": n_pre,
        "n_post_filter": len(kept),
        "chars_pre_filter": chars_pre,
        "chars_post_filter": sum(len(t) for t in texts),
        "passage_focus": _env_flag("TESIS_S4_PASSAGE_FOCUS", default=True),
        "section_focus": bool(picked),
        "max_chars_pre_s5": budget,
        **section_info,
    }
    return FilteredS4Context(
        candidates=out_set,
        retrieved_texts=texts,
        intent=intent,
        domain=domain,
        soft_route_mode=mode,
        warnings=warnings,
        extras=extras,
    )
