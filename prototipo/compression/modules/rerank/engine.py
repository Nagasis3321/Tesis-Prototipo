"""Re-ranking de documentos: elige cuáles chunks sobreviven (`top_n`).

Proceso técnico (nogueira2019passage / khattab2020colbert, unidad = chunk):
  1. Leer la query y cada pasaje ya recuperado (S4). No re-busca en FAISS.
  2. Asignar un score al par (consulta, chunk).
  3. Reordenar por score descendente (empate: índice original, estable).
  4. Recortar la cantidad a `top_n`. El texto interno de cada sobreviviente
     queda intacto — no es pruning ni LLMLingua.

GAP ElMisio: el paper usa cross-encoder BERT o ColBERT MaxSim. El default
`backend=offline` puntúa overlap léxico o coseno BoW. `backend=library`
(CrossEncoder HF) no está implementado: avisa y cae a offline.

Si top_n == k de S4, el ratio de tokens ≈ 1×: solo cambia el orden.
Por eso casi nunca va solo (C-RT, C-RP, coarse de LongLLMLingua).
"""

from __future__ import annotations

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_RERANK,
    UNIT_CHUNK,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import (
    bow_cosine,
    clone_chunk,
    count_tokens,
    overlap_score,
    tramite_score,
)

_SCORERS = {
    "overlap": overlap_score,
    "overlap_lexical": overlap_score,
    "bow": bow_cosine,
    "bow_cosine": bow_cosine,
    "tramite": tramite_score,
}

_SCORER_LABEL = {
    "overlap": "overlap_lexical",
    "overlap_lexical": "overlap_lexical",
    "bow": "bow_cosine",
    "bow_cosine": "bow_cosine",
    "tramite": "tramite",
}

_GAP = (
    "rerank: backend=offline (scorer léxico; no es BERT cross-encoder "
    "nogueira2019passage ni ColBERT khattab2020colbert)"
)


def _resolve_scorer(name: str) -> tuple[str, object, str | None]:
    key = (name or "overlap").strip().lower()
    if key not in _SCORERS:
        return "overlap", _SCORERS["overlap"], f"rerank: scorer '{name}' desconocido; se usa overlap"
    return key, _SCORERS[key], None


class RerankEngine:
    """Selección de documentos. No recorta texto interno (nogueira2019passage)."""

    method_id = "rerank"
    family = FAMILY_RERANK
    unit = UNIT_CHUNK
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        top_n = max(0, inp.param_int("top_n", 7))
        scorer_key, score_fn, scorer_warning = _resolve_scorer(inp.param_str("scorer", "overlap"))
        requested_backend = inp.param_str("backend", BACKEND_OFFLINE).strip().lower()
        q = inp.query_text
        warnings: list[str] = [_GAP]
        if scorer_warning:
            warnings.append(scorer_warning)
        if requested_backend == BACKEND_LIBRARY:
            warnings.append(
                "rerank: backend=library (CrossEncoder HF) no está implementado; "
                "se usa offline. No se descarga el modelo."
            )
        if not q:
            warnings.append(
                "rerank: query vacía; scores en 0 y se conserva el orden original al recortar"
            )

        # 1–2. Score del par (query, pasaje). Default: |Q ∩ T| / |Q| sin stopwords.
        scored = [
            (float(score_fn(q, chunk.text)), index, chunk)
            for index, chunk in enumerate(inp.chunks)
        ]
        # 3. Más relevante primero; índice original desempata (sort estable).
        scored.sort(key=lambda item: (-item[0], item[1]))
        # 4. Recorte de *cantidad* de documentos. Texto interno no se toca.
        kept = scored[:top_n] if top_n else []
        chunks = [
            clone_chunk(
                chunk,
                score=score,
                metadata={**dict(chunk.metadata), "rerank_score": score},
            )
            for score, _, chunk in kept
        ]
        if top_n and top_n < len(inp.chunks):
            dropped = len(inp.chunks) - len(chunks)
            warnings.append(f"rerank: se descartaron {dropped} chunks (top_n={top_n})")

        out = TechniqueOutput(
            chunks=chunks,
            warnings=warnings,
            extras={
                "tokens_in": count_tokens(inp.origin_text),
                "top_n": top_n,
                "scorer": _SCORER_LABEL[scorer_key],
                "backend": BACKEND_OFFLINE,
            },
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )
