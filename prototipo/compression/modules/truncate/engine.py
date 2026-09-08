"""truncate_chars — tijera ciega a presupuesto de caracteres (baseline de producto).

Proceso técnico (no es un paper; es el corte de ElMisio hoy):
  1. Leer presupuesto global `max_chars` (default 1 200 ≈ ~300 tokens).
  2. Recorrer chunks en el orden recibido (S4 o un rerank previo).
  3. Contar len(chunk1 + "\\n\\n" + chunk2 + …); no mira la query.
  4. Conservar chunks enteros mientras quepan; cortar a mitad del que no entra.
  5. Tirar la cola. Extra: `truncated=true` si el corte cae intra-chunk.

GAP: ciego a la pregunta y al final del PDF (horarios, excepciones, anexos).
Por eso existe rerank-then-truncate (C-RT): el rerank pone el trámite útil
adelante; esta tijera solo aplica el presupuesto.
"""

from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_TRUNCATE,
    UNIT_CHUNK,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import clone_chunk, count_tokens, joined_text

# Presupuesto ElMisio: 1 200 caracteres sobre el concatenado.
# ~4 chars/token = ApproxTokenCounter de S2 → ~300 tokens en tablas.
_DEFAULT_MAX_CHARS = 1200
_DEFAULT_CUT = "char"
_SEP = "\n\n"
_SEP_LEN = len(_SEP)


class TruncateEngine:
    """Tijera O(n) sobre el string concatenado. Unidad chunk, extractivo, query-agnostic."""

    method_id = "truncate_chars"
    family = FAMILY_TRUNCATE
    unit = UNIT_CHUNK
    extractive = True
    requires_query = False

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        # 1. Presupuesto de producto. cut=word está declarado; no está activo.
        max_chars = inp.param_int("max_chars", _DEFAULT_MAX_CHARS)
        cut = inp.param_str("cut", _DEFAULT_CUT).strip().lower() or _DEFAULT_CUT
        warnings: list[str] = []
        if cut != _DEFAULT_CUT:
            warnings.append(
                f"truncate_chars: cut={cut} no está activo; se usa cut=char"
            )
            cut = _DEFAULT_CUT

        origin_tokens = count_tokens(inp.origin_text)
        extras = {
            "tokens_in": origin_tokens,
            "max_chars": max_chars,
            "cut": cut,
        }

        if max_chars <= 0:
            extras["tokens_out"] = 0
            out = TechniqueOutput(
                chunks=[],
                warnings=warnings
                + [f"truncate_chars: max_chars={max_chars}; contexto vacío"],
                extras=extras,
            )
            return self._stamp(out, inp.method_id)

        # 2–4. Recorre en orden; el presupuesto es len(c1 + \n\n + c2 + ...).
        # No muta inp.chunks: solo clone_chunk. No reordena (eso es rerank).
        out_chunks = []
        used = 0
        for index, chunk in enumerate(inp.chunks):
            prefix = 0 if index == 0 else _SEP_LEN
            if used + prefix >= max_chars:
                # 5. La cola no entra ni como separador.
                warnings.append(
                    f"truncate_chars: se omitieron chunks desde '{chunk.id}'"
                )
                break
            used += prefix
            room = max_chars - used
            text = chunk.text or ""
            if len(text) <= room:
                out_chunks.append(clone_chunk(chunk))
                used += len(text)
                continue
            piece = text[:room]
            meta = dict(chunk.metadata)
            meta["truncated"] = True
            out_chunks.append(clone_chunk(chunk, text=piece, metadata=meta))
            warnings.append(
                f"truncate_chars: corte a mitad del chunk '{chunk.id}'"
            )
            break

        extras["tokens_out"] = count_tokens(joined_text(out_chunks))
        out = TechniqueOutput(
            chunks=out_chunks,
            warnings=warnings,
            extras=extras,
        )
        return self._stamp(out, inp.method_id)

    def _stamp(self, out: TechniqueOutput, method_id: str) -> TechniqueOutput:
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=self.extractive,
            method_id=method_id,
            backend=BACKEND_OFFLINE,
        )
