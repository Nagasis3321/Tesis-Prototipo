"""CompAct offline (yoon2024compact): compresión activa e iterativa.

Proceso técnico del paper: un LM compacta segmentos *mientras* el contexto
siga excediendo el presupuesto, condicionado a la pregunta.

Proceso técnico de este motor (adaptación extractiva, sin pesos):
  1. Partir el top-k en oraciones y puntuar overlap con la query.
  2. Mientras quede más de una oración y tokens > `max_tokens`:
     descartar la de menor score (drop de la más débil).
  3. Parar al entrar al presupuesto o al quedar una sola oración.
  4. Reconstruir en orden original.

Contrasta con RECOMP (un shot: rankea y elige). Aquí el criterio de parada
es un presupuesto de tokens, no `keep_ratio`. `local_lm` documenta un
backend=library futuro; no se descarga SmolLM2.
"""

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_COMPACT,
    UNIT_SENTENCE,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import count_tokens, overlap_score
from prototipo.compression.offline.units import (
    SentenceUnit,
    rebuild_chunks,
    sentences_from_chunks,
)

_DEFAULT_LM = "HuggingFaceTB/SmolLM2-360M-Instruct"


def _token_sum(units: list[SentenceUnit]) -> int:
    return sum(count_tokens(unit.text) for unit in units)


def _drop_weakest(remaining: list[SentenceUnit]) -> SentenceUnit:
    """Una iteración CompAct offline: saca la oración menos alineada a la query."""
    weakest = min(remaining, key=lambda unit: (unit.score, -unit.order))
    remaining.remove(weakest)
    return weakest


def _offline_warnings(inp: TechniqueInput) -> list[str]:
    lm = inp.param_str("local_lm", _DEFAULT_LM)
    warnings = [
        f"compact: no se cargó el LM local ({lm}); drop extractivo iterativo de oraciones"
    ]
    if inp.param_str("backend", BACKEND_OFFLINE) == BACKEND_LIBRARY:
        warnings.append(
            "compact: backend=library reservado; no se descargó ni instanció ningún peso"
        )
    return warnings


class CompactEngine:
    """yoon2024compact: CompAct iterativo. Offline = drop de la oración más débil."""

    method_id = "compact"
    family = FAMILY_COMPACT
    unit = UNIT_SENTENCE
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        max_tokens = max(1, inp.param_int("max_tokens", 400))
        # 1. Misma unidad que pruning/RECOMP; cambia el *bucle* de parada.
        items = sentences_from_chunks(inp.chunks, inp.query_text, overlap_score)
        warnings = _offline_warnings(inp)
        lm = inp.param_str("local_lm", _DEFAULT_LM)
        extras = {
            "tokens_in": count_tokens(inp.origin_text),
            "max_tokens": max_tokens,
            "local_lm": lm,
            "mode": "extractive_iterative",
            "scorer": "overlap_lexical",
            "paper": "yoon2024compact",
            "sentences_in": len(items),
        }
        if not items:
            extras.update({"sentences_out": 0, "dropped": 0})
            out = TechniqueOutput(chunks=[], warnings=warnings, extras=extras)
            return out.stamped(
                family=self.family,
                unit=self.unit,
                extractive=True,
                method_id=inp.method_id,
                backend=BACKEND_OFFLINE,
            )
        remaining = list(items)
        dropped = 0
        # 2–3. Itera: no rankea una vez y corta. Cada drop vuelve a medir el total.
        while len(remaining) > 1 and _token_sum(remaining) > max_tokens:
            _drop_weakest(remaining)
            dropped += 1
        extras["sentences_out"] = len(remaining)
        extras["dropped"] = dropped
        # 4. Extractivo: substrings del original, orden legal intacto.
        chunks = rebuild_chunks(remaining, inp.chunks)
        out = TechniqueOutput(chunks=chunks, warnings=warnings, extras=extras)
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
