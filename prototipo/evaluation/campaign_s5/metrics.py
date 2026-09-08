"""Métricas puras de la campaña S5: cobertura, hechos, dígitos, validez, reducción.

Definiciones canónicas (qué miden y qué no): prototipo/evaluation/METRICAS.md.
No son Likert, ARES ni RAGAS. No evalúan la respuesta del LLM.
"""

from __future__ import annotations

from typing import Iterable, Optional

from prototipo.compression.offline.text import STOPWORDS, count_tokens, fold, tokenize

__all__ = [
    "STOPWORDS",
    "count_tokens",
    "digit_recall",
    "fact_recall",
    "fold",
    "query_coverage",
    "reduction",
    "tokenize",
    "validity",
]


def _content_query_tokens(query: str) -> set[str]:
    tokens = {tok for tok in tokenize(query) if tok not in STOPWORDS}
    return tokens or set(tokenize(query))


def query_coverage(query: str, compressed: str) -> float:
    """Cobertura léxica |Q ∩ T| / |Q| sin stopwords. Rango 0..1.

    Concepto canónico: prototipo/evaluation/METRICAS.md (`query_coverage`).
    No es relevancia semántica ni answer relevancy de RAGAS.
    """
    qset = _content_query_tokens(query)
    tset = set(tokenize(compressed))
    if not qset:
        return 0.0
    return len(qset & tset) / len(qset)


def _keyword_hits(text: str, keyword: str) -> bool:
    folded_kw = fold(str(keyword or "")).strip()
    if not folded_kw:
        return False
    if folded_kw in fold(text):
        return True
    as_text = str(keyword or "")
    kw_tokens = [tok for tok in tokenize(as_text) if tok not in STOPWORDS] or tokenize(as_text)
    if not kw_tokens:
        return False
    text_tokens = set(tokenize(text))
    return all(tok in text_tokens for tok in kw_tokens)


def fact_recall(
    must_keep: Iterable[str],
    original: str,
    compressed: str,
) -> Optional[float]:
    """Fracción de keywords de must_keep que estaban en original y sobreviven.

    Solo cuenta keywords que aparecen en original (fold). Si ninguna está
    en original, devuelve None (no se interpreta como 0).
    Concepto: prototipo/evaluation/METRICAS.md (`fact_recall`). No es faithfulness.
    """
    present = [key for key in must_keep if _keyword_hits(original, key)]
    if not present:
        return None
    hits = sum(1 for key in present if _keyword_hits(compressed, key))
    return hits / len(present)


def _digit_tokens(text: str) -> set[str]:
    return {tok for tok in tokenize(text) if tok.isdigit()}


def digit_recall(original: str, compressed: str) -> float:
    """Recall del conjunto de tokens dígitos. 1.0 si original no tiene dígitos (vacuidad).

    Concepto: prototipo/evaluation/METRICAS.md (`digit_recall`). No es fact_recall.
    """
    orig = _digit_tokens(original)
    if not orig:
        return 1.0
    return len(orig & _digit_tokens(compressed)) / len(orig)


def validity(query_cov: float, fact: Optional[float]) -> float:
    """Promedio de query_coverage y fact_recall; si fact es None, solo cobertura.

    Concepto: prototipo/evaluation/METRICAS.md (`validity`). No es Likert ni accuracy.
    """
    if fact is None:
        return float(query_cov)
    return (float(query_cov) + float(fact)) / 2.0


def reduction(tokens_in: int, tokens_out: int) -> float:
    """1 - tokens_out/tokens_in. 0 si tokens_in=0.

    Concepto: prototipo/evaluation/METRICAS.md (`reduction`). No es tokens_cut ni ahorro USD.
    """
    if not tokens_in:
        return 0.0
    return 1.0 - (float(tokens_out) / float(tokens_in))
