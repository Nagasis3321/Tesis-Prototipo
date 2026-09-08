"""CPC: ranking de oraciones por similitud con la query.

Proceso técnico — Context-aware Prompt Compression (liskavets2024cpc):
  1. Partir los chunks de S4 en oraciones.
  2. Puntuar cada oración contra la pregunta (similitud, no cobertura).
  3. Conservar `keep_ratio` de tokens.
  4. Pegar las sobrevivientes en orden original (no se reordenan por score).

El paper usa un encoder contrastivo denso (embedding oración–query).
GAP: S5 no acopla MiniLM (ya vive en S4). El scorer es coseno de bolsa de
palabras (`bow_cosine`). Misma forma puntuar → recortar → reconstruir.

Por eso hay dos ids en familia `prune`:
  pruning = overlap de cobertura (|Q ∩ T| / |Q|), ancla li2023selective
  cpc     = coseno BoW (vectores de conteos), ancla liskavets2024cpc

El anteproyecto cita `liskavets2025cpc`; esa key no está en catalogo.yaml.
"""

from prototipo.compression.offline.text import (
    count_tokens,
    resolve_scorer,
    resolved_scorer_name,
)
from prototipo.compression.offline.units import (
    keep_sentences_by_ratio,
    rebuild_chunks,
    sentences_from_chunks,
)
from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_PRUNE,
    UNIT_SENTENCE,
    TechniqueInput,
    TechniqueOutput,
)


class CpcEngine:
    """liskavets2024cpc: score oración–query por coseno BoW; keep_ratio; orden original."""

    method_id = "cpc"
    family = FAMILY_PRUNE
    unit = UNIT_SENTENCE
    extractive = True
    citation = "liskavets2024cpc"
    scorer_name = "bow_cosine"

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        keep_ratio = inp.param_float("keep_ratio", 0.5)
        scorer_param = inp.param_str("scorer", "bow_cosine")
        score_fn = resolve_scorer(scorer_param)
        scorer_id = resolved_scorer_name(scorer_param)
        # 1–2. Similitud de conteos, no cobertura de query terms (eso es pruning).
        items = sentences_from_chunks(inp.chunks, inp.query_text, score_fn)
        # 3. Mismo presupuesto keep_ratio que pruning/EXIT; otra geometría de score.
        kept = keep_sentences_by_ratio(items, keep_ratio)
        # 4. Extractivo: subcadena del original, orden de trámite intacto.
        chunks = rebuild_chunks(kept, inp.chunks)
        warnings = [
            "cpc: score oración-query (coseno BoW, no MiniLM); "
            f"keep_ratio={keep_ratio}; ancla {self.citation} (preprint arXiv:2409.01227)"
        ]
        out = TechniqueOutput(
            chunks=chunks,
            warnings=warnings,
            extras={
                "tokens_in": count_tokens(inp.origin_text),
                "keep_ratio": keep_ratio,
                "sentences_in": len(items),
                "sentences_out": len(kept),
                "scorer": scorer_id,
                "citation": self.citation,
            },
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
