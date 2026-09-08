"""Poda extractiva de oraciones (familia `prune`, unidad `sentence`).

Proceso técnico — Selective Context (li2023selective, EMNLP 2023):
  1. Segmentar el top-k en oraciones (`SentenceUnit`).
  2. Estimar informatividad de cada unidad.
  3. Borrar las menos informativas hasta cumplir `keep_ratio` de tokens.
  4. Reconstruir el texto en orden original (no se reordenan las frases).

GAP ElMisio: el paper usa autoinformación I(u)=-log P_LM(u) de un LM auxiliar.
Este motor no carga ese LM. El paso 2 es overlap léxico query-aware
(`overlap_score`). Misma familia de *borrado extractivo*; otro scorer.
Jha 2024: el pruning a nivel token suele perder frente a oración completa
en trámites — por eso UNIT_SENTENCE, no spans.

No reescribe. Analogía: un marcador que tacha encabezados y deja fechas,
sedes y requisitos.
"""

from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_PRUNE,
    UNIT_SENTENCE,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import (
    clone_chunk,
    count_tokens,
    resolve_scorer,
    resolved_scorer_name,
)
from prototipo.compression.offline.units import (
    keep_sentences_by_ratio,
    rebuild_chunks,
    sentences_from_chunks,
)

# Scorer documentado (tesis). No es I(u)=-log P_LM(u) de Selective Context.
SCORER_ID = "overlap_lexical"


class PruningEngine:
    """Poda extractiva query-aware a nivel oración (`li2023selective` / overlap)."""

    method_id = "pruning"
    family = FAMILY_PRUNE
    unit = UNIT_SENTENCE
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        keep_ratio = inp.param_float("keep_ratio", 0.5)
        scorer_param = inp.param_str("scorer", "overlap")
        score_fn = resolve_scorer(scorer_param)
        scorer_id = resolved_scorer_name(scorer_param)
        # No mutar la entrada: clonar antes de puntuar/reconstruir.
        source = [clone_chunk(chunk) for chunk in inp.chunks]
        origin_tokens = count_tokens(inp.origin_text)

        # 1–2. Split + score. El paper es query-agnostic (informatividad intrínseca);
        # el catálogo ElMisio es query-aware (cobertura de términos de la pregunta).
        items = sentences_from_chunks(source, inp.query_text, score_fn)
        extras = {
            "tokens_in": origin_tokens,
            "keep_ratio": keep_ratio,
            "sentences_in": len(items),
            "sentences_out": 0,
            "scorer": scorer_id,
        }
        if not items:
            out = TechniqueOutput(chunks=[], extras=extras)
            return out.stamped(
                family=self.family,
                unit=self.unit,
                extractive=True,
                method_id=inp.method_id,
                backend=BACKEND_OFFLINE,
            )

        # 3. Presupuesto = fracción de tokens, no “la mitad de los chunks”.
        kept = keep_sentences_by_ratio(items, keep_ratio)
        # 4. Orden original: cláusulas legales no se reordenan por score.
        chunks = rebuild_chunks(kept, source)
        extras["sentences_out"] = len(kept)
        warnings: list[str] = []
        dropped = max(0, len(items) - len(kept))
        if dropped:
            warnings.append(
                f"pruning: se conservó keep_ratio={keep_ratio}; "
                f"oraciones descartadas={dropped}; scorer={scorer_id}"
            )
        out = TechniqueOutput(chunks=chunks, warnings=warnings, extras=extras)
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
