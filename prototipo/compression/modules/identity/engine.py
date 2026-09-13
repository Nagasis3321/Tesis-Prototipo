"""Identity — control C0. No es un compresor: es el contrafactual experimental.

Teoría (TFC): mantiene intactos los fragmentos recuperados en su totalidad.
Establece el techo máximo de referencia para fidelidad fáctica y consumo base
de tokens (ratio 1.0). Ancla de evaluación Jha / PCToolkit.

Proceso verificable (cero transformación del contenido):
  1. Ignorar query y params de compresión (no aplican a C0).
  2. Clonar cada chunk recuperado sin alterar `text` ni orden.
  3. Conservar tokens_in == tokens_out (ratio 1.0).
  4. Sellar metadata familia `control`, unit `chunk`, extractive=true,
     method=`identity` (claves s5_* vía TechniqueOutput.stamped).
  5. Warnings vacíos (salvo edge: lista vacía de chunks).
"""

from __future__ import annotations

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
        # ------------------------------------------------------------------
        # Paso 1. Ignorar query y params.
        # C0 es query-agnostic y no tiene presupuesto: no leemos inp.query,
        # inp.query_text ni inp.params. Cualquier max_chars / keep_ratio /
        # top_n que llegue del compare o del YAML se descarta aquí.
        # ------------------------------------------------------------------
        _ = (inp.query, inp.params)  # explícito: recibidos y no usados

        # ------------------------------------------------------------------
        # Paso 2. Clonar cada chunk sin alterar text ni orden.
        # Nunca mutar inp.chunks (el CandidateSet de S4 / copia de rama del
        # compare debe quedar intacto). clone_chunk copia id, text, score y
        # un dict nuevo de metadata. El orden del iterable se preserva.
        # ------------------------------------------------------------------
        clones = [clone_chunk(chunk) for chunk in inp.chunks]

        # ------------------------------------------------------------------
        # Paso 3. tokens_in == tokens_out → ratio 1.0.
        # Misma heurística ~4 chars/token que S2 (count_tokens / approx_tokens).
        # Se mide sobre el concatenado de entrada (origin_text = join \n\n);
        # como el texto no cambia, tokens_out copia tokens_in.
        # ------------------------------------------------------------------
        tokens_in = count_tokens(inp.origin_text)
        tokens_out = tokens_in
        ratio = 1.0

        # ------------------------------------------------------------------
        # Paso 5 (parcial). Warnings: vacíos en el camino feliz.
        # Edge: lista vacía → aviso verificable (no es stub; C0 sin evidencia).
        # ------------------------------------------------------------------
        warnings: list[str] = []
        if not inp.chunks:
            warnings.append("identity: lista vacía de chunks; C0 sin evidencia")

        out = TechniqueOutput(
            chunks=clones,
            warnings=warnings,
            extras={
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "ratio": ratio,
            },
        )

        # ------------------------------------------------------------------
        # Paso 4. Sellar metadata s5_* (familia control, unit chunk).
        # stamped() clona de nuevo con META_FAMILY / META_UNIT / META_BACKEND /
        # META_EXTRACTIVE / META_METHOD. method_id del input (catálogo) gana
        # sobre self.method_id por si el YAML usa un alias futuro.
        # ------------------------------------------------------------------
        stamped = out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=self.extractive,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
        # Reafirmar extras de ratio tras stamped (setdefault no pisa; dejamos
        # el contrato C0 explícito y verificable en extras).
        stamped.extras["tokens_in"] = tokens_in
        stamped.extras["tokens_out"] = tokens_out
        stamped.extras["ratio"] = ratio
        return stamped
