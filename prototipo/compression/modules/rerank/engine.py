"""Re-ranking de documentos: elige cuáles chunks sobreviven (`top_n`).

Proceso técnico (nogueira2019passage / khattab2020colbert, unidad = chunk):
  1. Leer la query y cada pasaje ya recuperado (S4). No re-busca en FAISS.
  2. Asignar un score al par (consulta, chunk).
  3. Reordenar por score descendente (empate: índice original, estable).
  4. Recortar la cantidad a `top_n`. El texto interno de cada sobreviviente
     queda intacto — no es pruning ni LLMLingua.

Backends:
  - `library` (paper-faithful): CrossEncoder de sentence-transformers
    (default multilingual mMARCO). Si faltan deps/pesos → cae a offline
    con warning explícito (CI-safe).
  - `offline` (CI / fallback): overlap léxico o coseno BoW / tramite.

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
from prototipo.compression.modules.rerank.library import (
    DEFAULT_CROSS_ENCODER_MODEL,
    score_pairs_cross_encoder,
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

_GAP_OFFLINE = (
    "rerank: backend=offline (scorer léxico; no es BERT cross-encoder "
    "nogueira2019passage ni ColBERT khattab2020colbert)"
)


def _resolve_scorer(name: str) -> tuple[str, object, str | None]:
    key = (name or "overlap").strip().lower()
    if key not in _SCORERS:
        return "overlap", _SCORERS["overlap"], f"rerank: scorer '{name}' desconocido; se usa overlap"
    return key, _SCORERS[key], None


def _score_offline(
    query: str,
    chunks: tuple,
    score_fn,
) -> list[tuple[float, int, object]]:
    """Score léxico del par (query, pasaje). Determinista para CI."""
    return [
        (float(score_fn(query, chunk.text)), index, chunk)
        for index, chunk in enumerate(chunks)
    ]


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
        model_name = inp.param_str("model", "") or inp.param_str("model_name", "")
        q = inp.query_text

        from prototipo.compression.s5_share import (
            get_or_compute_shared,
            rerank_cache_key,
            share_id_from_query,
        )

        share_id = share_id_from_query(inp.query)
        cache_key = rerank_cache_key(
            query_text=q,
            chunk_ids=[c.id for c in inp.chunks],
            chunk_texts=[c.text for c in inp.chunks],
            top_n=top_n,
            backend=requested_backend,
            model=model_name or "",
            scorer=scorer_key,
        )

        def _compute() -> TechniqueOutput:
            return self._apply_uncached(
                inp,
                top_n=top_n,
                scorer_key=scorer_key,
                score_fn=score_fn,
                scorer_warning=scorer_warning,
                requested_backend=requested_backend,
                model_name=model_name,
                q=q,
            )

        out, from_share = get_or_compute_shared(share_id, f"rerank:{cache_key}", _compute)
        if from_share:
            # Copia superficial: mismos chunks, marca métrica de share.
            extras = dict(out.extras or {})
            extras["rerank_shared"] = True
            warnings = list(out.warnings or [])
            warnings.append("rerank: resultado reutilizado vía s5_share (terna BIBD)")
            shared = TechniqueOutput(
                chunks=list(out.chunks),
                warnings=warnings,
                extras=extras,
            )
            return shared.stamped(
                family=self.family,
                unit=self.unit,
                extractive=True,
                method_id=inp.method_id,
                backend=str(extras.get("backend") or requested_backend),
            )
        extras = dict(out.extras or {})
        extras["rerank_shared"] = False
        out.extras = extras
        return out

    def _apply_uncached(
        self,
        inp: TechniqueInput,
        *,
        top_n: int,
        scorer_key: str,
        score_fn,
        scorer_warning: str | None,
        requested_backend: str,
        model_name: str,
        q: str,
    ) -> TechniqueOutput:
        import time

        t0 = time.perf_counter()
        warnings: list[str] = []
        if scorer_warning:
            warnings.append(scorer_warning)

        used_backend = BACKEND_OFFLINE
        scorer_label = _SCORER_LABEL[scorer_key]
        model_used: str | None = None

        if not q:
            warnings.append(
                "rerank: query vacía; scores en 0 y se conserva el orden original al recortar"
            )
            scored = _score_offline(q, inp.chunks, score_fn)
            warnings.append(_GAP_OFFLINE)
        elif requested_backend == BACKEND_LIBRARY:
            # 1–2 paper: CrossEncoder score(query, chunk) conjunto.
            passages = [chunk.text for chunk in inp.chunks]
            ce_scores, ce_warning = score_pairs_cross_encoder(
                q, passages, model_name=model_name or None
            )
            if ce_scores is not None:
                used_backend = BACKEND_LIBRARY
                scorer_label = "cross_encoder"
                model_used = model_name.strip() or DEFAULT_CROSS_ENCODER_MODEL
                scored = [
                    (float(ce_scores[index]), index, chunk)
                    for index, chunk in enumerate(inp.chunks)
                ]
                warnings.append(
                    f"rerank: backend=library CrossEncoder '{model_used}' "
                    "(nogueira2019passage; texto de chunks intacto)"
                )
            else:
                from prototipo.compression.require_library import raise_if_library_required

                raise_if_library_required(
                    inp.method_id,
                    ce_warning or "CrossEncoder no disponible",
                )
                # Fallback offline determinista — no rompe CI.
                if ce_warning:
                    warnings.append(ce_warning)
                warnings.append(_GAP_OFFLINE)
                scored = _score_offline(q, inp.chunks, score_fn)
        else:
            warnings.append(_GAP_OFFLINE)
            scored = _score_offline(q, inp.chunks, score_fn)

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

        extras: dict = {
            "tokens_in": count_tokens(inp.origin_text),
            "top_n": top_n,
            "scorer": scorer_label,
            "backend": used_backend,
            "requested_backend": requested_backend,
            "rerank_ms": max(0, int((time.perf_counter() - t0) * 1000)),
        }
        if model_used:
            extras["model"] = model_used

        out = TechniqueOutput(
            chunks=chunks,
            warnings=warnings,
            extras=extras,
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=used_backend,
        )
