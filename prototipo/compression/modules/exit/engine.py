"""EXIT — keep/drop de oraciones con ventana de vecinas (hwang2025exit).

Proceso técnico (Findings ACL 2025; plug-and-play sobre contexto RAG):
  1. Segmentar en oraciones.
  2. Puntuar cada oración *con* sus vecinas (contexto local), no aislada.
  3. Decidir keep/drop hasta `keep_ratio` de tokens.
  4. Concatenar las sobrevivientes en orden original (texto plano para Groq).

Eso la distingue de pruning (overlap sobre *una* oración) y de CPC (coseno
BoW de la oración sola). Mismo presupuesto y unidad; cambia **qué se puntúa**.

GAP: el paper entrena un clasificador keep/drop context-aware. Aquí
`score = overlap_score(query, ventana)`. `window=1` (default) es la hipótesis
de tesis: la excepción legal (“salvo que…”) vive en la oración de al lado.
`window=0` colapsa al scoring aislado; no es el default.
"""

from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_PRUNE,
    UNIT_SENTENCE,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import (
    count_tokens,
    resolve_scorer,
    resolved_scorer_name,
)
from prototipo.compression.offline.units import (
    SentenceUnit,
    keep_sentences_by_ratio,
    rebuild_chunks,
    sentences_from_chunks,
)


def _neighborhood(items: list[SentenceUnit], index: int, window: int) -> str:
    """Ventana [i-window, i+window]: la señal que el paper lee junto a la oración."""
    lo = max(0, index - window)
    hi = min(len(items), index + window + 1)
    return " ".join(item.text for item in items[lo:hi])


class ExitEngine:
    """hwang2025exit: keep/drop query-aware con ventana de oraciones vecinas."""

    method_id = "exit"
    family = FAMILY_PRUNE
    unit = UNIT_SENTENCE
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        keep_ratio = inp.param_float("keep_ratio", 0.5)
        window = max(0, inp.param_int("window", 1))
        scorer_param = inp.param_str("scorer", "overlap")
        score_fn = resolve_scorer(scorer_param)
        scorer_id = resolved_scorer_name(scorer_param)
        extras_scorer = (
            "overlap_window" if scorer_id == "overlap_lexical" else f"{scorer_id}_window"
        )
        # 1. Split inicial; el score de esta pasada se descarta (se vuelve a puntuar).
        items = sentences_from_chunks(inp.chunks, inp.query_text, score_fn)
        extras = {
            "tokens_in": count_tokens(inp.origin_text),
            "keep_ratio": keep_ratio,
            "window": window,
            "sentences_in": len(items),
            "scorer": extras_scorer,
        }
        if not items:
            extras["sentences_out"] = 0
            out = TechniqueOutput(chunks=[], extras=extras)
            return out.stamped(
                family=self.family,
                unit=self.unit,
                extractive=True,
                method_id=inp.method_id,
                backend=BACKEND_OFFLINE,
            )
        # 2. Re-score: la unidad de decisión es la oración, la evidencia es la ventana.
        windowed: list[SentenceUnit] = []
        for i, item in enumerate(items):
            windowed.append(
                SentenceUnit(
                    chunk_index=item.chunk_index,
                    chunk_id=item.chunk_id,
                    text=item.text,
                    score=score_fn(inp.query_text, _neighborhood(items, i, window)),
                    order=item.order,
                )
            )
        # 3–4. Misma política keep_ratio que pruning; otra señal.
        kept = keep_sentences_by_ratio(windowed, keep_ratio)
        extras["sentences_out"] = len(kept)
        chunks = rebuild_chunks(kept, inp.chunks)
        warnings = [
            f"exit: keep/drop con vecinas; keep_ratio={keep_ratio}; window={window}; "
            f"quedan {len(kept)}/{len(items)} oraciones"
        ]
        out = TechniqueOutput(chunks=chunks, warnings=warnings, extras=extras)
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
