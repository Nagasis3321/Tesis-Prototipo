"""S4 por secciones: cada PDF ElMisio es un chunk entero; se elige la sección que responde.

El retrieve (BM25 + FAISS + RRF) decide *qué documentos*; acá se decide *qué secciones*
de esos documentos pasan a S5, puntuadas por el tema de la pregunta (no solo por intent).
Cada pasaje conserva procedencia: documento, título de sección, términos que matchearon.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from prototipo.core.chitchat import normalize_talk
from prototipo.core.context import Chunk

_NUMBERED = re.compile(r"^(\d{1,2})\.\s+(\S.*)$")
_BULLETS = ("•", "o ", "▪", "-", "·", "*")
_URL_GAP = re.compile(r"(https?://\S*?) +-(?=[A-Za-z0-9])")
_URL_WRAP = re.compile(r"(https?://\S*?)\s*-\s*\n\s*(?=[A-Za-z0-9])")
_SPACE_COLON = re.compile(r"[ \t]+:")

# Verbos / muletillas de pregunta: no localizan nada dentro de un documento.
_GENERIC = frozenset(
    {
        "necesito", "necesita", "sacar", "saco", "hacer", "hace", "hago", "falta",
        "puedo", "quiero", "cuales", "cual", "cuanto", "cuanta", "sale", "vale",
        "para", "como", "donde", "tengo", "tiene", "tienen", "saber", "sobre",
        "consulto", "consultar", "consulta", "tramito", "tramitar", "tramite",
        "tramites", "doy", "esta", "este", "estos", "esas", "eso", "algun", "alguna",
        "misiones", "posadas", "oficina", "organismo", "servicio", "relacionados",
        "realizar", "pueden", "ofrece", "mejor", "favor", "quisiera", "hola",
    }
)
_INTENT_WORDS = frozenset(
    {
        "requisito", "requisitos", "documentacion", "papeles", "horario", "horarios",
        "costo", "costos", "precio", "arancel", "tarifa", "contacto", "telefono",
        "pago", "pagar",
    }
)
# Nombran el documento, no la sección: el retrieve ya los usó para elegir el PDF.
_ORG_WORDS = frozenset(
    {
        "renaper", "emsa", "atm", "hospital", "hospitales", "madariaga", "anses",
        "municipalidad", "policia", "agencia", "tributaria", "energia", "publico",
        "publica", "registro", "nacional", "personas",
    }
)
ORG_FACTOR = 0.15
_SYNONYMS: dict[str, tuple[str, ...]] = {
    "nene": ("nino", "bebe"),
    "nena": ("nino", "bebe"),
    "hijo": ("nino", "menor"),
    "hija": ("nino", "menor"),
    "chico": ("nino", "menor"),
    "bebe": ("bebe", "nino"),
    "luz": ("energia", "suministro"),
    "plata": ("costo",),
    "papeles": ("requisito", "documentacion"),
    "arancel": ("costo",),
    "precio": ("costo",),
    "vacunar": ("vacuna",),
    "baja": ("baja",),
    "alta": ("alta",),
}

# Señal del tipo de dato pedido: una pregunta de costo prefiere secciones con montos.
_INTENT_EVIDENCE: dict[str, tuple[str, ...]] = {
    "costo": ("$", "costo", "gratis", "arancel"),
    "horario": ("horario", " hs", "lunes"),
    "requisitos": ("requisito", "presentar", "documentacion"),
    "contacto": ("telefono", "whatsapp", "email", "@", "0800"),
    "pago": ("pago", "boleta", "debito", "credito"),
}
INTENT_BONUS = 1.5
FLOOR_RATIO = 0.2

TITLE_WEIGHT = 4.0
BODY_WEIGHT = 1.0
GENERIC_FACTOR = 0.4
SECTION_MAX_CHARS = 2000


@dataclass(frozen=True)
class Section:
    index: int
    title: str
    text: str


def clean_pdf_text(text: str) -> str:
    """Quita artefactos de PyPDF2: espacios colgantes, ' :' y URLs partidas por ' -'."""
    lines = [line.rstrip() for line in (text or "").replace("\r", "").split("\n")]
    joined = _SPACE_COLON.sub(":", "\n".join(lines))
    prev = None
    while prev != joined:
        prev = joined
        joined = _URL_WRAP.sub(r"\1-", _URL_GAP.sub(r"\1-", joined))
    return joined.strip()


def _looks_title(line: str) -> bool:
    if len(line) > 70 or not line[0].isalpha() or not line[0].isupper():
        return False
    if line.startswith(_BULLETS) or "http" in line or ":" in line or "@" in line:
        return False
    if line.endswith((":", ",", ";", ".")):
        return False
    return len(line.split()) <= 9


def split_sections(text: str) -> list[Section]:
    """Secciones por títulos numerados (monótonos, no pasos) o encabezados cortos."""
    raw = clean_pdf_text(text)
    if not raw:
        return []
    heads: list[tuple[int, str]] = []
    lines = raw.split("\n")
    last_num = 0
    prev_blank = True
    prev_head = False
    prev_step = False
    prev_line = ""
    for i, line in enumerate(lines):
        s = line.strip()
        if not s:
            prev_blank, prev_step = True, False
            continue
        is_head = False
        m = _NUMBERED.match(s)
        if m:
            n = int(m.group(1))
            if n == last_num + 1 and not prev_step and not prev_line.endswith(":"):
                is_head = True
                last_num = n
            else:
                prev_step = True
        else:
            prev_step = False
            after_break = prev_blank or prev_head or not heads or prev_line.endswith((".", ")"))
            if after_break and _looks_title(s):
                is_head = True
        if is_head:
            title = s.split("•", 1)[0].strip()
            heads.append((i, title))
        prev_head = is_head
        prev_blank = False
        prev_line = s

    if not heads:
        return [Section(index=0, title="", text=raw)]
    sections: list[Section] = []
    bounds = [h[0] for h in heads] + [len(lines)]
    if heads[0][0] > 0:
        pre = "\n".join(lines[: heads[0][0]]).strip()
        if pre:
            sections.append(Section(index=0, title="", text=pre))
    for k, (line_i, title) in enumerate(heads):
        body = "\n".join(lines[line_i : bounds[k + 1]]).strip()
        if body == title or not body:
            continue
        for sub_title, sub_text in _split_long_by_bullets(title, body):
            sections.append(Section(index=len(sections), title=sub_title, text=sub_text))
    return sections


def _split_long_by_bullets(title: str, body: str) -> list[tuple[str, str]]:
    """Sección demasiado larga → una subsección por viñeta de primer nivel (• Etiqueta:)."""
    if len(body) <= SECTION_MAX_CHARS:
        return [(title, body)]
    lines = body.split("\n")
    starts = [i for i, line in enumerate(lines) if line.lstrip().startswith("•")]
    if len(starts) < 2:
        return [(title, body)]
    out: list[tuple[str, str]] = []
    if starts[0] > 1:
        head = "\n".join(lines[1 : starts[0]]).strip()
        if head:
            out.append((title, f"{title}\n{head}"))
    for k, start in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        chunk = "\n".join(lines[start:end]).strip()
        label = chunk.lstrip("• ").split(":", 1)[0].split("\n", 1)[0].strip()[:60]
        sub_title = f"{title} › {label}" if title else label
        out.append((sub_title, f"{title}\n{chunk}" if title else chunk))
    return out


def _stem(token: str) -> str:
    if len(token) > 6:
        return token[:6]
    return token[:-1] if len(token) > 4 and token.endswith("s") else token


def topic_terms(question: str) -> list[tuple[str, float]]:
    """(stem, peso). Tema pesa 1; palabras de intent (requisitos, horario…) pesan menos."""
    out: dict[str, float] = {}
    for tok in normalize_talk(question or "").split():
        if len(tok) < 3 or tok in _GENERIC:
            continue
        if len(tok) == 3 and tok not in {"dni", "luz", "atm", "iva"}:
            continue
        if tok in _ORG_WORDS:
            weight = ORG_FACTOR
        elif tok in _INTENT_WORDS:
            weight = GENERIC_FACTOR
        else:
            weight = 1.0
        for cand in (tok, *_SYNONYMS.get(tok, ())):
            stem = _stem(cand)
            out[stem] = max(out.get(stem, 0.0), weight if cand == tok else weight * 0.7)
    return list(out.items())


def _word_hits(words: list[str], stem: str) -> int:
    return sum(1 for w in words if w.startswith(stem))


def score_section(
    section: Section, terms: list[tuple[str, float]]
) -> tuple[float, list[str]]:
    title_words = normalize_talk(section.title).split()
    body_words = normalize_talk(section.text).split()
    score = 0.0
    matched: list[str] = []
    for stem, weight in terms:
        in_title = _word_hits(title_words, stem) > 0
        body = min(3, _word_hits(body_words, stem))
        if not in_title and not body:
            continue
        matched.append(stem)
        score += weight * ((TITLE_WEIGHT if in_title else 0.0) + BODY_WEIGHT * body)
    if len(matched) > 1:
        score += 0.5 * (len(matched) - 1)
    return round(score, 3), matched


def _fold(text: str) -> str:
    """Minúsculas sin tildes, mismo largo que `text` (índices 1:1)."""
    return "".join(
        (unicodedata.normalize("NFKD", ch)[:1] or ch).lower() for ch in text
    )


def _trim(text: str, limit: int, anchors: list[str]) -> tuple[str, bool]:
    """Recorta a `limit` centrado en el primer término que matcheó (o desde el título)."""
    if len(text) <= limit:
        return text, False
    folded = _fold(text)
    hit = next((h for h in (folded.find(a) for a in anchors if a) if h >= 0), -1)
    start = 0
    if hit > limit // 2:
        start = max(0, hit - limit // 4)
        line = text.rfind("\n", 0, hit + 1)
        dot = text.rfind(". ", 0, hit + 1)
        snap = max(line + 1, dot + 2 if dot >= 0 else 0)
        if start <= snap <= hit:
            start = snap
    end = min(len(text), start + limit)
    if end < len(text):
        cut = text.rfind("\n", start, end)
        if cut > start + limit // 2:
            end = cut
    piece = text[start:end].strip()
    if start > 0:
        piece = "…" + piece
    if end < len(text):
        piece = piece + "…"
    return piece, True


def _source_label(chunk: Chunk) -> str:
    meta = chunk.metadata or {}
    return str(meta.get("category") or meta.get("categoria") or meta.get("category_norm") or "")


def select_sections(
    chunks: list[Chunk],
    question: str,
    *,
    intent: str,
    budget: int,
    max_n: int,
) -> tuple[list[Chunk], dict[str, Any]]:
    """Top secciones de los documentos recuperados, enteras y con procedencia."""
    terms = topic_terms(question)
    weights = dict(terms)
    evidence = _INTENT_EVIDENCE.get(intent, ())
    scored: list[tuple[float, int, int, Section, list[str], Chunk]] = []
    docs: list[dict[str, Any]] = []
    for doc_rank, ch in enumerate(chunks, start=1):
        sections = split_sections(ch.text or "")
        meta = ch.metadata or {}
        docs.append(
            {
                "doc_rank": doc_rank,
                "chunk_id": ch.id,
                "source": _source_label(ch),
                "rrf_score": meta.get("rrf_score"),
                "lex_rank": meta.get("lex_rank"),
                "vec_rank": meta.get("vec_rank"),
                "chars": len(ch.text or ""),
                "n_sections": len(sections),
                "picked": [],
            }
        )
        for sec in sections:
            s, matched = score_section(sec, terms)
            if matched and evidence and any(e in _fold(sec.text) for e in evidence):
                s += INTENT_BONUS
            s += max(0.0, 0.3 - 0.1 * (doc_rank - 1))
            scored.append((s, doc_rank, sec.index, sec, matched, ch))
    scored.sort(key=lambda row: (-row[0], row[1], row[2]))

    top = scored[0][0] if scored else 0.0
    topic_miss = not scored or not scored[0][4]
    floor = max(1.0, FLOOR_RATIO * top)
    picked: list[Chunk] = []
    used = 0
    for s, doc_rank, sec_index, sec, matched, ch in scored:
        if len(picked) >= max_n:
            break
        if picked and (s < floor or not matched):
            break
        room = budget - used
        if picked and room < 200:
            break
        anchors = sorted(matched, key=lambda stem: -weights.get(stem, 0.0))
        text, truncated = _trim(sec.text, min(SECTION_MAX_CHARS, max(room, 200)), anchors)
        meta = dict(ch.metadata or {})
        meta.update(
            {
                "s4_passage_focus": True,
                "s4_passage_intent": intent,
                "s4_source_chunk_id": ch.id,
                "s4_source": _source_label(ch),
                "s4_section_title": sec.title,
                "s4_section_index": sec_index,
                "s4_section_score": s,
                "s4_matched_terms": matched,
                "s4_doc_rank": doc_rank,
                "s4_section_truncated": truncated,
            }
        )
        whole_doc = docs[doc_rank - 1]["n_sections"] == 1
        picked.append(
            Chunk(
                id=ch.id if whole_doc else f"{ch.id}#s{sec_index}",
                text=text,
                score=s,
                metadata=meta,
            )
        )
        used += len(text)
        docs[doc_rank - 1]["picked"].append(sec.title or f"sección {sec_index}")

    info = {
        "s4_topic_terms": [t for t, _ in terms],
        "s4_sections_considered": len(scored),
        "s4_top_section_score": top,
        "s4_topic_miss": topic_miss,
        "s4_docs": docs,
    }
    return picked, info
