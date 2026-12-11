"""Poda semántica extractiva a nivel oración (familia `prune`, unidad `sentence`).

Proceso teórico (Selective Context / poda extractiva del anteproyecto):
  1. Partir el top-k en oraciones (`SentenceUnit`).
  2. Puntuar cada unidad por similitud con la consulta.
  3. Conservar las más informativas hasta `keep_ratio` de tokens (default 0.5).
  4. Reconstruir en **orden original** (extractivo: subcadenas del original).

Señal de score (tesis / anteproyecto):
  - Default: coseno de embeddings MiniLM (`scorer=semantic`, `backend=library`).
    Mismo checkpoint que ElMisio S3/S4: all-MiniLM-L6-v2.
  - Fallback offline determinista: overlap léxico (`overlap_lexical`) cuando
    no hay pesos, o si se pide `backend=offline` / `scorer=overlap`.

Ancla paper Selective Context (li2023selective): borrado extractivo por
informatividad. El paper usa I(u)=-log P_LM(u); el anteproyecto ElMisio
formula la poda como similitud semántica con la query — ver NOTES.md.
Jha 2024: preferir oración completa en trámites (UNIT_SENTENCE).
"""

from __future__ import annotations

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_PRUNE,
    UNIT_SENTENCE,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.modules.pruning.semantic import (
    DEFAULT_MODEL,
    SCORER_FALLBACK,
    SCORER_SEMANTIC,
    score_sentences_semantic,
    try_semantic_available,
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

# Id canónico del camino paper-faithful (embeddings + coseno).
SCORER_ID = SCORER_SEMANTIC

_SEMANTIC_ALIASES = frozenset({"semantic", "semantic_cosine", "minilm", "cosine"})
_LEXICAL_ALIASES = frozenset(
    {"overlap", "overlap_lexical", "bow", "bow_cosine", "tramite"}
)


def _wants_semantic(scorer_key: str, backend_key: str) -> bool:
    """True si el contrato pide similitud densa (default de tesis)."""
    if scorer_key in _LEXICAL_ALIASES:
        return False
    if scorer_key in _SEMANTIC_ALIASES:
        return True
    # scorer desconocido + library → intentar semántico; offline → léxico.
    return backend_key == BACKEND_LIBRARY


class PruningEngine:
    """Poda extractiva query-aware: split → score → keep_ratio → orden original."""

    method_id = "pruning"
    family = FAMILY_PRUNE
    unit = UNIT_SENTENCE
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        # --- Params (contrato catálogo) ---
        keep_ratio = inp.param_float("keep_ratio", 0.75)
        scorer_param = inp.param_str("scorer", "semantic")
        backend_param = inp.param_str("backend", BACKEND_LIBRARY).strip().lower()
        model_name = inp.param_str("model_name", DEFAULT_MODEL)
        scorer_key = (scorer_param or "semantic").strip().lower()

        # No mutar la entrada: clonar antes de puntuar/reconstruir.
        source = [clone_chunk(chunk) for chunk in inp.chunks]
        origin_tokens = count_tokens(inp.origin_text)
        warnings: list[str] = []

        # --- Resolver scorer: semántico (MiniLM) vs léxico offline ---
        scorer_id, backend_used, items, resolve_warnings = self._score_units(
            source,
            inp.query_text,
            scorer_key=scorer_key,
            backend_key=backend_param,
            model_name=model_name,
        )
        warnings.extend(resolve_warnings)

        extras = {
            "tokens_in": origin_tokens,
            "keep_ratio": keep_ratio,
            "sentences_in": len(items),
            "sentences_out": 0,
            "scorer": scorer_id,
            "scorer_requested": scorer_key,
            "model_name": model_name if backend_used == BACKEND_LIBRARY else None,
        }
        if not items:
            out = TechniqueOutput(chunks=[], warnings=warnings, extras=extras)
            return out.stamped(
                family=self.family,
                unit=self.unit,
                extractive=True,
                method_id=inp.method_id,
                backend=backend_used,
            )

        # 3. Presupuesto = fracción de tokens aproximados, no “mitad de chunks”.
        kept = keep_sentences_by_ratio(items, keep_ratio)
        # 4. Orden original: cláusulas legales no se reordenan por score.
        chunks = rebuild_chunks(kept, source)
        extras["sentences_out"] = len(kept)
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
            backend=backend_used,
        )

    def _score_units(
        self,
        source: list,
        query: str,
        *,
        scorer_key: str,
        backend_key: str,
        model_name: str,
    ):
        """Pasos 1–2: split + score. Devuelve (scorer_id, backend, items, warnings)."""
        warnings: list[str] = []

        # Camino léxico explícito (tests deterministas / ablaciones).
        if scorer_key in _LEXICAL_ALIASES:
            score_fn = resolve_scorer(scorer_key)
            scorer_id = resolved_scorer_name(scorer_key)
            items = sentences_from_chunks(source, query, score_fn)
            return scorer_id, BACKEND_OFFLINE, items, warnings

        # Camino semántico: embeddings + coseno (default de tesis).
        if _wants_semantic(scorer_key, backend_key):
            # backend=offline + scorer=semantic → proxy léxico sin cargar pesos.
            if backend_key == BACKEND_OFFLINE and scorer_key in _SEMANTIC_ALIASES:
                warnings.append(
                    "pruning: backend=offline con scorer=semantic → proxy "
                    f"{SCORER_FALLBACK} (sin MiniLM); ver NOTES.md"
                )
                items = sentences_from_chunks(source, query, resolve_scorer("overlap"))
                return SCORER_FALLBACK, BACKEND_OFFLINE, items, warnings

            ok, err = try_semantic_available(model_name=model_name)
            if ok:
                items = score_sentences_semantic(
                    source, query, model_name=model_name
                )
                return SCORER_SEMANTIC, BACKEND_LIBRARY, items, warnings

            warnings.append(
                "pruning: MiniLM no disponible; fallback "
                f"{SCORER_FALLBACK}. Detalle: {err}"
            )
            items = sentences_from_chunks(source, query, resolve_scorer("overlap"))
            return SCORER_FALLBACK, BACKEND_OFFLINE, items, warnings

        # Scorer desconocido en offline: overlap documentado.
        warnings.append(
            f"pruning: scorer={scorer_key!r} desconocido; se usa {SCORER_FALLBACK}"
        )
        items = sentences_from_chunks(source, query, resolve_scorer("overlap"))
        return SCORER_FALLBACK, BACKEND_OFFLINE, items, warnings
