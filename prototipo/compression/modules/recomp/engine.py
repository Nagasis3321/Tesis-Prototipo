"""RECOMP extractivo (xu2024recomp): resumen query-aware sobre el top-k.

Proceso técnico (inferencia, no reestructura el índice; no es RAPTOR/S3):
  1. Partir el top-k en oraciones.
  2. Puntuar cada oración contra la pregunta (utilidad para *esa* query).
  3. Selective augmentation: si NADA aporta (score=0 en todas), devolver vacío.
  4. Empaquetar oraciones útiles hasta `max_tokens` (default 256).
  5. Reescribir el contexto en orden original.

Xu entrena un encoder in-domain. GAP: el score es overlap léxico.
El paper también tiene rama abstractiva (BART, lewis2020bart): **no se
carga**. En trámites, parafrasear plazos/aranceles rompe faithfulness.
El id `summarization` es alias de este extractivo, no un segundo motor.
"""

from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_SUMMARIZE,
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
    rebuild_chunks,
    sentences_from_chunks,
)


class RecompEngine:
    """Elige oraciones útiles hasta `max_tokens` y las pega en orden original."""

    method_id = "recomp"
    family = FAMILY_SUMMARIZE
    unit = UNIT_SENTENCE
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        max_tokens = max(1, inp.param_int("max_tokens", 256))
        scorer_param = inp.param_str("scorer", "overlap")
        score_fn = resolve_scorer(scorer_param)
        # 1–2. Resumen *para esa pregunta*, no un abstract genérico del PDF.
        items = sentences_from_chunks(inp.chunks, inp.query_text, score_fn)
        extras_base = {
            "tokens_in": count_tokens(inp.origin_text),
            "max_tokens": max_tokens,
            "mode": "extractive",
            "scorer": resolved_scorer_name(scorer_param),
            "sentences_in": len(items),
        }

        if not items:
            return self._stamp(
                inp,
                chunks=[],
                warnings=[],
                extras={**extras_base, "selective_augmentation": False, "sentences_out": 0},
            )

        # 3. Selective augmentation (Xu ICLR 2024): resumen vacío solo si NADA aporta.
        # El fixture DNI de test_s5_techniques tiene overlap (DNI / horario / RENAPER)
        # → no entra acá. No usar umbral > 0: rompería ese fixture.
        if all(item.score <= 0.0 for item in items):
            warning = (
                f"{inp.method_id}: selective augmentation (resumen vacío); "
                f"score=0 en las {len(items)} oraciones; el top-k no aporta léxico a la query"
            )
            return self._stamp(
                inp,
                chunks=[],
                warnings=[warning],
                extras={**extras_base, "selective_augmentation": True, "sentences_out": 0},
            )

        # 4–5. Presupuesto de tokens (no keep_ratio). Familia summarize, no prune.
        kept = _pack_useful(items, max_tokens)
        chunks = rebuild_chunks(kept, inp.chunks)
        used = sum(count_tokens(item.text) for item in kept)
        warnings = [
            f"{inp.method_id}: extractivo query-aware; "
            f"oraciones={len(kept)}/{len(items)}; tokens≈{used} (tope {max_tokens})"
        ]
        return self._stamp(
            inp,
            chunks=chunks,
            warnings=warnings,
            extras={
                **extras_base,
                "selective_augmentation": False,
                "sentences_out": len(kept),
            },
        )

    def _stamp(
        self,
        inp: TechniqueInput,
        *,
        chunks,
        warnings: list[str],
        extras: dict,
    ) -> TechniqueOutput:
        out = TechniqueOutput(chunks=chunks, warnings=warnings, extras=extras)
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=self.extractive,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )


def _pack_useful(items: list[SentenceUnit], max_tokens: int) -> list[SentenceUnit]:
    """Empaqueta oraciones con score>0 hasta el presupuesto. La primera siempre entra.

    Si hay overlap (score>0 en alguna), nunca devolvemos vacío: una oración
    que sola exceda `max_tokens` se conserva igual. Así el fixture DNI no
    queda en blanco por un tope chico.
    """
    useful = [item for item in items if item.score > 0.0]
    ranked = sorted(useful, key=lambda s: (-s.score, s.order))
    kept: list[SentenceUnit] = []
    used = 0
    for item in ranked:
        cost = count_tokens(item.text)
        if kept and used + cost > max_tokens:
            continue
        kept.append(item)
        used += cost
        if used >= max_tokens:
            break
    if not kept:
        kept = [ranked[0]]
    return kept
