"""truncate_chars — tijera ciega a presupuesto de caracteres (baseline de producto).

Teoría (tecnica-truncate.md): cuenta caracteres desde el **inicio** del
concatenado `chunk1 + "\\n\\n" + chunk2 + …` y corta al llegar a `max_chars`.
No lee la pregunta. No puntúa relevancia. Sin modelo. Complejidad O(n).

Proceso (pasos 1–6):
  1. Leer `max_chars` (default 1 200 ≈ ~300 tokens S2) y `cut` (solo `char` activo).
  2. Concatenar chunks en orden con delimitador `\\n\\n` (solo para medir / comparar).
  3. Si len(concat) <= max_chars → devolver clones intactos.
  4. Si excede: conservar chunks enteros que caben; cortar intra-chunk al límite; tirar cola.
  5. No usar la query. No puntuar relevancia.
  6. Warnings si `cut=word` (fallback a char) u otros params inválidos.

GAP de calidad: pierde cola (horarios, excepciones, anexos). Por eso C-RT
(rerank-then-truncate) ordena antes; esta tijera solo aplica el presupuesto.
"""

from __future__ import annotations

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
# Params reconocidos; cualquier otra clave genera warning (no aborta).
_KNOWN_PARAMS = frozenset({"max_chars", "cut", "backend"})


class TruncateEngine:
    """Tijera O(n) sobre el string concatenado. Unidad chunk, extractivo, query-agnostic."""

    method_id = "truncate_chars"
    family = FAMILY_TRUNCATE
    unit = UNIT_CHUNK
    extractive = True
    requires_query = False

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        # --- Paso 1. Leer presupuesto y modo de corte ---
        # cut=word está declarado en catálogo para un futuro borde de palabra;
        # hoy solo cut=char está activo (tijera ciega por caracteres).
        max_chars = inp.param_int("max_chars", _DEFAULT_MAX_CHARS)
        cut = inp.param_str("cut", _DEFAULT_CUT).strip().lower() or _DEFAULT_CUT
        warnings: list[str] = []

        # --- Paso 6. Warnings de params inválidos / no activos ---
        if cut != _DEFAULT_CUT:
            warnings.append(
                f"truncate_chars: cut={cut} no está activo; se usa cut=char"
            )
            cut = _DEFAULT_CUT
        for key in inp.params:
            if key not in _KNOWN_PARAMS:
                warnings.append(
                    f"truncate_chars: param '{key}' ignorado (no reconocido)"
                )

        # --- Paso 5. Query-agnostic: inp.query no se lee en ningún paso ---
        origin_tokens = count_tokens(inp.origin_text)
        extras: dict = {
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

        # --- Paso 2. Concatenar en orden con delimitador \n\n ---
        # Misma fórmula que joined_text cuando no hay vacíos; aquí no se omiten
        # chunks vacíos al medir, para que el separador cuente en el presupuesto.
        concat = _SEP.join((chunk.text or "") for chunk in inp.chunks)

        # --- Paso 3. Cabe entero → clones intactos (sin truncated=true) ---
        if len(concat) <= max_chars:
            clones = [clone_chunk(chunk) for chunk in inp.chunks]
            extras["tokens_out"] = count_tokens(joined_text(clones))
            out = TechniqueOutput(chunks=clones, warnings=warnings, extras=extras)
            return self._stamp(out, inp.method_id)

        # --- Paso 4. Excede: enteros que caben + corte intra-chunk + descartar cola ---
        # No muta inp.chunks (solo clone_chunk). No reordena (eso es rerank).
        out_chunks = []
        used = 0
        for index, chunk in enumerate(inp.chunks):
            prefix = 0 if index == 0 else _SEP_LEN
            if used + prefix >= max_chars:
                # Ni el separador entra: omitir este chunk y toda la cola.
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
            # Corte ciego a mitad del chunk (sin ellipsis: el presupuesto es exacto).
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
