"""Calidad minuciosa del retrieve S4 (scores RRF / ranks / distribución)."""

from __future__ import annotations

from collections import Counter
from typing import Any, Optional

from prototipo.core.context import CandidateSet, Chunk


def summarize_s4_quality(
    candidates: Any,
    *,
    route: Optional[str] = None,
    from_cache: bool = False,
    fallback: bool = False,
    soft_route_mode: Optional[str] = None,
    s4_intent: Optional[str] = None,
    s4_domain: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Resumen persistible de calidad S4 a partir de chunks con metadata."""
    chunks = _chunks_of(candidates)
    scores = [_chunk_score(c) for c in chunks]
    scores_f = [s for s in scores if s is not None]
    cats = [_category(c) for c in chunks]
    cat_counts = Counter(c for c in cats if c)
    details = [_chunk_detail(c, i) for i, c in enumerate(chunks)]
    top = scores_f[0] if scores_f else None
    second = scores_f[1] if len(scores_f) > 1 else None
    gap = round(top - second, 6) if top is not None and second is not None else None
    mean = round(sum(scores_f) / len(scores_f), 6) if scores_f else None
    mode = soft_route_mode
    if not mode and chunks:
        meta0 = getattr(chunks[0], "metadata", None) or {}
        mode = meta0.get("soft_route_mode")
    out: dict[str, Any] = {
        "n": len(chunks),
        "route": route or _route_of(candidates),
        "from_cache": bool(from_cache),
        "fallback": bool(fallback),
        "score_max": round(top, 6) if top is not None else None,
        "score_min": round(min(scores_f), 6) if scores_f else None,
        "score_mean": mean,
        "score_gap_12": gap,
        "n_categories": len(cat_counts),
        "top_category": cat_counts.most_common(1)[0][0] if cat_counts else None,
        "categories": dict(cat_counts),
        "has_rrf": any(d.get("rrf_score") is not None for d in details),
        "has_lex": any(d.get("lex_rank") is not None for d in details),
        "has_vec": any(d.get("vec_rank") is not None for d in details),
        "chunks": details,
        "soft_route_mode": mode,
        "s4_intent": s4_intent,
        "s4_domain": s4_domain,
    }
    if extra:
        out.update(extra)
    return out


def attach_rrf_to_chunks(
    chunks: list[Chunk],
    details: list[dict[str, Any]],
) -> list[Chunk]:
    """Escribe rrf/lex/vec en metadata y score = rrf_score (o score ya presente)."""
    by_id = {
        str(row.get("chunk_id") or ""): row
        for row in (details or [])
        if row.get("chunk_id") is not None
    }
    out: list[Chunk] = []
    for chunk in chunks:
        meta = dict(chunk.metadata or {})
        row = by_id.get(str(chunk.id))
        if row:
            if row.get("rrf_score") is not None:
                meta["rrf_score"] = float(row["rrf_score"])
                meta["score"] = float(row["rrf_score"])
            if row.get("lex_rank") is not None:
                meta["lex_rank"] = int(row["lex_rank"])
            if row.get("vec_rank") is not None:
                meta["vec_rank"] = int(row["vec_rank"])
            if row.get("lex_score") is not None:
                meta["lex_score"] = float(row["lex_score"])
            if row.get("vec_score") is not None:
                meta["vec_score"] = float(row["vec_score"])
            if row.get("catn"):
                meta.setdefault("category_norm", row["catn"])
            score = float(row.get("rrf_score") or chunk.score or 0.0)
        else:
            score = float(meta.get("score") or chunk.score or 0.0)
        out.append(
            Chunk(id=chunk.id, text=chunk.text, score=score, metadata=meta)
        )
    return out


def flatten_s4_for_export(s4_quality: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Columnas planas para CSV admin."""
    q = s4_quality or {}
    return {
        "s4_n": q.get("n"),
        "s4_score_max": q.get("score_max"),
        "s4_score_mean": q.get("score_mean"),
        "s4_score_gap_12": q.get("score_gap_12"),
        "s4_n_categories": q.get("n_categories"),
        "s4_top_category": q.get("top_category"),
        "s4_has_rrf": q.get("has_rrf"),
        "s4_from_cache": q.get("from_cache"),
        "s4_fallback_flag": q.get("fallback"),
    }


def _chunks_of(candidates: Any) -> list[Chunk]:
    if isinstance(candidates, CandidateSet):
        return list(candidates.chunks or [])
    if isinstance(candidates, list):
        out: list[Chunk] = []
        for item in candidates:
            if isinstance(item, Chunk):
                out.append(item)
            elif isinstance(item, dict):
                out.append(
                    Chunk(
                        id=str(item.get("id") or ""),
                        text=str(item.get("text") or ""),
                        score=float(item.get("score") or 0.0),
                        metadata=dict(item.get("metadata") or {}),
                    )
                )
        return out
    chunks = getattr(candidates, "chunks", None)
    return list(chunks or []) if chunks is not None else []


def _route_of(candidates: Any) -> Optional[str]:
    route = getattr(candidates, "route", None)
    if route is None:
        return None
    return getattr(route, "value", str(route))


def _chunk_score(chunk: Chunk) -> Optional[float]:
    meta = chunk.metadata or {}
    for key in ("rrf_score", "score", "lex_score", "vec_score", "rerank_score"):
        if meta.get(key) is not None:
            try:
                return float(meta[key])
            except (TypeError, ValueError):
                continue
    try:
        return float(chunk.score)
    except (TypeError, ValueError):
        return None


def _category(chunk: Chunk) -> Optional[str]:
    meta = chunk.metadata or {}
    for key in ("category_norm", "category", "categoria", "catn"):
        raw = meta.get(key)
        if raw:
            return str(raw)
    return None


def _chunk_detail(chunk: Chunk, index: int) -> dict[str, Any]:
    meta = chunk.metadata or {}
    return {
        "rank": index + 1,
        "chunk_id": chunk.id,
        "score": _chunk_score(chunk),
        "rrf_score": _opt_float(meta.get("rrf_score")),
        "lex_rank": _opt_int(meta.get("lex_rank")),
        "vec_rank": _opt_int(meta.get("vec_rank")),
        "lex_score": _opt_float(meta.get("lex_score")),
        "vec_score": _opt_float(meta.get("vec_score")),
        "category": _category(chunk),
        "origin": meta.get("origin"),
        "source": meta.get("s4_source") or meta.get("category"),
        "source_chunk_id": meta.get("s4_source_chunk_id"),
        "section_title": meta.get("s4_section_title"),
        "section_score": _opt_float(meta.get("s4_section_score")),
        "matched_terms": list(meta.get("s4_matched_terms") or []),
        "doc_rank": _opt_int(meta.get("s4_doc_rank")),
        "truncated": bool(
            meta.get("s4_section_truncated") or meta.get("s4_budget_truncated")
        ),
        "text": chunk.text or "",
    }


def _opt_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _opt_int(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
