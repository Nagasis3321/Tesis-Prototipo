"""Utilidades de texto para motores S5 offline (sin modelos ni Docker)."""

from __future__ import annotations

import re
import unicodedata
from typing import Callable, Iterable

from prototipo.core.context import Chunk
from prototipo.core.identity import approx_tokens

_TOKEN_RE = re.compile(r"[0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…;:])\s+|\n+")
_DIGIT_SEQ_RE = re.compile(r"\d+")
FACT_TOKEN_RE = re.compile(
    r"(?:"
    r"\d{1,2}:\d{2}"
    r"|https?://"
    r"|www\."
    r"|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
    r"|\d{4,}"
    r"|\d"
    r")",
    re.IGNORECASE,
)

STOPWORDS = {
    "a",
    "al",
    "ante",
    "como",
    "con",
    "contra",
    "de",
    "del",
    "desde",
    "donde",
    "e",
    "el",
    "en",
    "entre",
    "es",
    "esa",
    "ese",
    "eso",
    "esta",
    "este",
    "esto",
    "ha",
    "hay",
    "la",
    "las",
    "le",
    "les",
    "lo",
    "los",
    "más",
    "mas",
    "me",
    "mi",
    "muy",
    "o",
    "para",
    "pero",
    "por",
    "que",
    "se",
    "si",
    "sin",
    "sobre",
    "su",
    "sus",
    "te",
    "tu",
    "un",
    "una",
    "unos",
    "unas",
    "y",
    "ya",
    "the",
    "of",
    "and",
    "or",
    "to",
    "in",
    "on",
    "for",
}


def query_text(query) -> str:
    if query is None:
        return ""
    return str(getattr(query, "text", query) or "").strip()


def param_int(params: dict, key: str, default: int) -> int:
    value = params.get(key, default)
    if value is None or value == "":
        return int(default)
    return int(value)


def param_float(params: dict, key: str, default: float) -> float:
    value = params.get(key, default)
    if value is None or value == "":
        return float(default)
    return float(value)


def fold(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text or "")
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").lower()


def tokenize(text: str) -> list[str]:
    return [fold(m.group(0)) for m in _TOKEN_RE.finditer(text or "")]


def token_spans(text: str) -> list[tuple[str, int, int]]:
    spans: list[tuple[str, int, int]] = []
    for match in _TOKEN_RE.finditer(text or ""):
        spans.append((fold(match.group(0)), match.start(), match.end()))
    return spans


def overlap_score(query: str, text: str) -> float:
    """Cobertura léxica |Q ∩ T| / |Q| (sin stopwords). Scorer de pruning, RECOMP, EXIT, rerank.

    No es autoinformación de LM (Selective Context) ni encoder in-domain (RECOMP).
    """
    qset = {tok for tok in tokenize(query) if tok not in STOPWORDS}
    tset = set(tokenize(text))
    if not qset:
        qset = set(tokenize(query))
    if not qset or not tset:
        return 0.0
    return len(qset & tset) / len(qset)


def bow_cosine(query: str, text: str) -> float:
    """Coseno de bolsa de palabras. Scorer de CPC (y rerank `scorer=bow`).

    No es el encoder contrastivo denso de Liskavets ni MiniLM de S4.
    """
    q_tokens = tokenize(query)
    t_tokens = tokenize(text)
    if not q_tokens or not t_tokens:
        return 0.0
    vocab = set(q_tokens) | set(t_tokens)
    q_vec = [q_tokens.count(tok) for tok in vocab]
    t_vec = [t_tokens.count(tok) for tok in vocab]
    dot = sum(a * b for a, b in zip(q_vec, t_vec))
    nq = sum(a * a for a in q_vec) ** 0.5
    nt = sum(b * b for b in t_vec) ** 0.5
    if nq == 0 or nt == 0:
        return 0.0
    return dot / (nq * nt)


def has_literal_fact(text: str) -> bool:
    """True si el texto trae dígitos, horario, URL, email o un token de 4+ dígitos."""
    return bool(FACT_TOKEN_RE.search(text or ""))


def _shared_query_digits(query: str, text: str) -> bool:
    q_digits = set(_DIGIT_SEQ_RE.findall(query or ""))
    if not q_digits:
        return False
    return bool(q_digits & set(_DIGIT_SEQ_RE.findall(text or "")))


def tramite_score(query: str, text: str) -> float:
    """Overlap léxico + bonus a hechos literales de trámite (puede superar 1)."""
    base = overlap_score(query, text)
    bonus = 0.0
    if has_literal_fact(text):
        bonus += 0.25
    if _shared_query_digits(query, text):
        bonus += 0.2
    return max(0.0, min(1.15, base + bonus))


_SCORER_FNS: dict[str, Callable[[str, str], float]] = {
    "overlap": overlap_score,
    "overlap_lexical": overlap_score,
    "bow": bow_cosine,
    "bow_cosine": bow_cosine,
    "tramite": tramite_score,
}

_SCORER_NAMES = {
    "overlap": "overlap_lexical",
    "overlap_lexical": "overlap_lexical",
    "bow": "bow_cosine",
    "bow_cosine": "bow_cosine",
    "tramite": "tramite",
}


def resolved_scorer_name(name: str) -> str:
    """Nombre canónico del scorer (unknown → overlap_lexical)."""
    key = (name or "overlap").strip().lower()
    return _SCORER_NAMES.get(key, "overlap_lexical")


def resolve_scorer(name: str) -> Callable[[str, str], float]:
    """Devuelve el callable del scorer. Unknown → overlap_score."""
    key = (name or "overlap").strip().lower()
    return _SCORER_FNS.get(key, overlap_score)


def tramite_token_keep_score(token: str, query_terms: set[str]) -> float:
    """Keep-score token-level que prioriza query, dígitos y literales de trámite."""
    folded = fold(token) if token else ""
    if token in query_terms or folded in query_terms:
        return 1.0
    if token in STOPWORDS or folded in STOPWORDS:
        return 0.05
    if token.isdigit() or any(ch.isdigit() for ch in token):
        return 0.95
    lowered = (token or "").lower()
    if "http" in lowered or "www" in lowered or "@" in token:
        return 0.9
    return 0.4


def split_sentences(text: str) -> list[str]:
    raw = (text or "").strip()
    if not raw:
        return []
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(raw) if p.strip()]
    return parts or [raw]


def clone_chunk(
    chunk: Chunk,
    *,
    text: str | None = None,
    score: float | None = None,
    metadata: dict | None = None,
) -> Chunk:
    meta = dict(chunk.metadata if metadata is None else metadata)
    return Chunk(
        id=chunk.id,
        text=chunk.text if text is None else text,
        score=chunk.score if score is None else score,
        metadata=meta,
    )


def joined_text(chunks: Iterable[Chunk]) -> str:
    return "\n\n".join(c.text for c in chunks if c.text)


def count_tokens(text: str) -> int:
    return approx_tokens(text)
