"""Identity — control C0. No es un compresor: es el contrafactual experimental.

Proceso técnico (Null Object de S5):
  1. Ignorar query y params (C0 es query-agnostic y no tiene presupuesto).
  2. Clonar cada chunk (nunca mutar la entrada).
  3. Medir tokens del concatenado: tokens_in == tokens_out, ratio 1.0.
  4. Sellar metadata s5_* con familia `control`, unidad `chunk`.

Ancla de evaluación: Jha / PCToolkit — baseline sin compresor. No hay paper
de poda: la no-reducción *es* la especificación.
"""

from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_CONTROL,
    UNIT_CHUNK,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import clone_chunk, count_tokens


class IdentityEngine:
    """C0: misma concatenación, mismos tokens. El decorator la trata como cualquier técnica."""

    method_id = "identity"
    family = FAMILY_CONTROL
    unit = UNIT_CHUNK
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        # 1–2. Control: no recorta, no reordena, no resume. Solo clona.
        clones = [clone_chunk(chunk) for chunk in inp.chunks]

        # 3. ΔC vs C0 exige tokens_in = tokens_out. count_tokens ≈ 4 chars (mismo S2).
        tokens = count_tokens(inp.origin_text)
        out = TechniqueOutput(
            chunks=clones,
            warnings=[],
            extras={"tokens_in": tokens, "tokens_out": tokens, "ratio": 1.0},
        )

        # 4. Sello s5_*: family=control para que una cadena YAML no la confunda con truncate.
        stamped = out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=self.extractive,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
        stamped.extras["tokens_in"] = tokens
        stamped.extras["tokens_out"] = tokens
        stamped.extras["ratio"] = 1.0
        return stamped
