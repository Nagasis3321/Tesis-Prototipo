"""Unidad de oración compartida (pruning, RECOMP, EXIT, CPC, CompAct).

No es una técnica. Es el vocabulario extractivo a nivel `sentence`:
  1. `sentences_from_chunks` — parte cada chunk y puntúa cada oración.
  2. La técnica elige un subconjunto (ratio, presupuesto o drop iterativo).
  3. `rebuild_chunks` — pega las sobrevivientes en orden original (`order`).

Así el split y el rebuild no se reinventan; cambia el scorer y el criterio
de parada. Extractivo: el texto que queda es subcadena del original.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from prototipo.compression.offline.text import clone_chunk, count_tokens, split_sentences
from prototipo.core.context import Chunk

Scorer = Callable[[str, str], float]


@dataclass(frozen=True)
class SentenceUnit:
    chunk_index: int
    chunk_id: str
    text: str
    score: float
    order: int


def sentences_from_chunks(chunks: list[Chunk] | tuple[Chunk, ...], query: str, scorer: Scorer) -> list[SentenceUnit]:
    """Paso 1 del pipeline de oración: split + score. `order` es la posición global."""
    items: list[SentenceUnit] = []
    order = 0
    for chunk_index, chunk in enumerate(chunks):
        for sentence in split_sentences(chunk.text):
            items.append(
                SentenceUnit(
                    chunk_index=chunk_index,
                    chunk_id=chunk.id,
                    text=sentence,
                    score=float(scorer(query, sentence)),
                    order=order,
                )
            )
            order += 1
    return items


def rebuild_chunks(selected: list[SentenceUnit], chunks: list[Chunk] | tuple[Chunk, ...]) -> list[Chunk]:
    """Paso final extractivo: reconstruye por chunk en orden original, no por score."""
    by_chunk: dict[int, list[str]] = {}
    for item in sorted(selected, key=lambda s: s.order):
        by_chunk.setdefault(item.chunk_index, []).append(item.text)
    out: list[Chunk] = []
    for index, chunk in enumerate(chunks):
        parts = by_chunk.get(index)
        if not parts:
            continue
        out.append(clone_chunk(chunk, text=" ".join(parts)))
    return out


def keep_sentences_by_ratio(
    items: list[SentenceUnit], keep_ratio: float, *, min_keep: int = 1
) -> list[SentenceUnit]:
    """Presupuesto por fracción de tokens (pruning, EXIT, CPC). No reordena la salida.

    Rankea por score, empaca hasta `round(tokens * keep_ratio)`, y deja que
    `rebuild_chunks` restaure `order`. `keep_ratio` no es “borrar la mitad
    de los chunks”: es tokens aproximados de oraciones.
    """
    if not items:
        return []
    ratio = min(1.0, max(0.0, keep_ratio))
    if ratio >= 1.0:
        return list(items)
    total_tokens = sum(count_tokens(item.text) for item in items) or 1
    target = max(min_keep, int(round(total_tokens * ratio)))
    ranked = sorted(items, key=lambda s: (-s.score, s.order))
    kept: list[SentenceUnit] = []
    used = 0
    for item in ranked:
        if kept and used >= target:
            break
        kept.append(item)
        used += count_tokens(item.text)
    if not kept:
        kept = [ranked[0]]
    return kept
