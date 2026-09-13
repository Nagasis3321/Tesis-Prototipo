"""Juez de contenido reference-free: puntúa la tripleta real (pregunta, contextos, respuesta).

No es el paper RAGAS con LLM-as-judge; sí produce notas distintas cuando
el texto comprimido o la respuesta cambian. Sirve cuando no hay API de juez
o ragas no está instalado. `source` = content_reference_free.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Optional

from prototipo.evaluation.non_human.contract import ready_ragas

_TOKEN = re.compile(r"[a-záéíóúüñ0-9]{3,}", re.IGNORECASE)
_SENTENCE = re.compile(r"[^.!?¡¿\n]+[.!?]?")

_STOP = frozenset(
    {
        "para",
        "como",
        "que",
        "los",
        "las",
        "del",
        "una",
        "uno",
        "unos",
        "unas",
        "por",
        "con",
        "sin",
        "sobre",
        "este",
        "esta",
        "estos",
        "estas",
        "eso",
        "esa",
        "hay",
        "ser",
        "son",
        "esta",
        "está",
        "estar",
        "tiene",
        "tienen",
        "debe",
        "deben",
        "puede",
        "pueden",
        "donde",
        "cuando",
        "cual",
        "cuál",
        "cuales",
        "cuáles",
        "quien",
        "quién",
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "are",
        "was",
        "were",
        "have",
        "has",
        "had",
        "not",
        "but",
        "you",
        "your",
    }
)


def _fold(text: str) -> str:
    raw = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in raw if not unicodedata.combining(ch)).lower()


def tokenize(text: str) -> list[str]:
    return [
        tok
        for tok in _TOKEN.findall(_fold(text))
        if tok not in _STOP and not tok.isdigit()
    ]


def _unique(tokens: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for tok in tokens:
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


def _sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE.findall(text or "") if p.strip()]
    if parts:
        return parts
    stripped = (text or "").strip()
    return [stripped] if stripped else []


def _overlap_ratio(needles: list[str], haystack: set[str]) -> float:
    if not needles:
        return 0.0
    hits = sum(1 for tok in needles if tok in haystack)
    return hits / len(needles)


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def score_faithfulness(answer: str, contexts: list[str]) -> float:
    """Fracción de oraciones/claims de la respuesta apoyados por el contexto."""
    ctx_text = " ".join(contexts)
    ctx_tokens = set(tokenize(ctx_text))
    ctx_digits = set(re.findall(r"\d+", _fold(ctx_text)))
    claims = _sentences(answer)
    if not claims:
        return 0.0
    if not ctx_tokens:
        return 0.05 if len(tokenize(answer)) > 3 else 0.2

    supported = 0.0
    for claim in claims:
        claim_toks = _unique(tokenize(claim))
        if not claim_toks:
            continue
        ratio = _overlap_ratio(claim_toks, ctx_tokens)
        claim_digits = set(re.findall(r"\d+", _fold(claim)))
        novel_digits = claim_digits - ctx_digits
        # Claim apoyada solo si hay solapamiento fuerte y sin cifras inventadas.
        if novel_digits:
            supported += 0.0
        elif ratio >= 0.55:
            supported += 1.0
        elif ratio >= 0.35:
            supported += 0.45
        else:
            supported += 0.0

    claim_score = supported / max(1, len(claims))
    ans_toks = _unique(tokenize(answer))
    if ans_toks:
        grounded = _overlap_ratio(ans_toks, ctx_tokens)
    else:
        grounded = 0.0
    # Media: claims + proporción de tokens de la respuesta anclados al contexto.
    return max(0.0, min(1.0, 0.65 * claim_score + 0.35 * grounded))


def score_answer_relevancy(question: str, answer: str) -> float:
    """Alineación léxica pregunta ↔ respuesta (proxy de answer relevancy)."""
    q = set(_unique(tokenize(question)))
    a = set(_unique(tokenize(answer)))
    if not q:
        return 0.0
    if not a:
        return 0.0
    coverage = _overlap_ratio(list(q), a)
    jac = _jaccard(q, a)
    # Penaliza respuestas muy cortas frente a preguntas ricas.
    length_factor = min(1.0, len(a) / max(3, len(q)))
    score = 0.55 * coverage + 0.30 * jac + 0.15 * length_factor
    return max(0.0, min(1.0, score))


def score_context_precision(question: str, contexts: list[str], answer: str) -> float:
    """Densidad de chunks útiles para la pregunta (y usados en la respuesta)."""
    if not contexts:
        return 0.0
    q = set(_unique(tokenize(question)))
    a = set(_unique(tokenize(answer)))
    if not q:
        return 0.0
    precisions: list[float] = []
    for index, chunk in enumerate(contexts):
        c = set(_unique(tokenize(chunk)))
        if not c:
            precisions.append(0.0)
            continue
        to_question = _overlap_ratio(list(q), c)
        used_in_answer = _jaccard(c, a) if a else 0.0
        relevant = 1.0 if (to_question >= 0.25 or used_in_answer >= 0.15) else 0.0
        # precision@k acumulada: media de relevantes en el prefijo.
        precisions.append(relevant)
        _ = index
    # Context precision ≈ media de precision@k.
    running = 0.0
    hits = 0
    acc = 0.0
    for k, flag in enumerate(precisions, start=1):
        hits += int(flag)
        running += hits / k
        acc = running / k
    # Mezcla con utilidad global del contexto para la respuesta.
    all_ctx = set(tokenize(" ".join(contexts)))
    utilization = _overlap_ratio(list(a), all_ctx) if a else 0.0
    return max(0.0, min(1.0, 0.7 * acc + 0.3 * utilization))


@dataclass
class ContentJudgeEngine:
    """Evalúa de verdad la tripleta; notas distintas si el texto cambia."""

    judge_model: str = "content_reference_free"

    def score(
        self,
        *,
        question: str,
        answer: str,
        contexts: list[str],
        reference: Optional[str] = None,
        retrieved_contexts: Optional[list[str]] = None,
        compressed_context: Optional[str] = None,
    ) -> dict[str, Any]:
        del reference, compressed_context
        cleaned = [str(c).strip() for c in (contexts or []) if str(c).strip()]
        cret = [str(c).strip() for c in (retrieved_contexts or []) if str(c).strip()]
        faith = score_faithfulness(answer or "", cleaned)
        relev = score_answer_relevancy(question or "", answer or "")
        prec = score_context_precision(question or "", cret or cleaned, answer or "")
        # Micro-variación estable por contenido para evitar empates exactos
        # cuando dos textos son casi iguales pero no idénticos.
        salt = _stable_salt(question, answer, "\n".join(cleaned))
        payload = ready_ragas(
            faithfulness=_nudge(faith, salt, 0.01),
            answer_relevancy=_nudge(relev, salt + 1, 0.01),
            context_precision=_nudge(prec, salt + 2, 0.01),
            judge_model=self.judge_model,
            extras={
                "engine": "content",
                "contexts_n": len(cleaned),
                "answer_tokens": len(tokenize(answer or "")),
                "question_tokens": len(tokenize(question or "")),
            },
        )
        payload["source"] = "content_reference_free"
        return payload


def _stable_salt(*parts: str) -> int:
    text = "||".join(parts)
    return sum(ord(ch) for ch in text) % 97


def _nudge(value: float, salt: int, amp: float) -> float:
    delta = ((salt % 7) - 3) * (amp / 3.0)
    return max(0.0, min(1.0, value + delta))
