"""Generador de contextos comprimidos etiquetados por técnica.

Recibe el mensaje del usuario y como máximo 3 técnicas. Cada una corre en
paralelo (mismo mensaje, mismos candidatos) a través de `TechniqueDecorator`
o de una secuencia nombrada. No inventa DTOs: reutiliza los de `core.trials`.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.core.context import CandidateSet, Chunk, ReducedContext, RepresentationKind, UserMessage
from prototipo.core.trials import (
    LabeledContext,
    LabeledContextBundle,
    TechniqueRequest,
    normalize_technique_requests,
)

MAX_WORKERS = 3


def warm_generation_catalog(catalog=None, method_ids=None) -> None:
    """Importa técnicas en este hilo antes de comprimir en paralelo.

    `method_ids` limita el warm a la terna del turno (y los pasos de secuencias).
    Sin eso se importan torch/transformers de técnicas que no se van a usar.
    """
    catalog = catalog or MethodCatalog.from_file()
    _warm_catalog(catalog, method_ids)


def generate_labeled_contexts(
    user_message,
    techniques,
    candidates=None,
    *,
    catalog=None,
    max_workers: int = MAX_WORKERS,
) -> LabeledContextBundle:
    """Aplica 1..3 técnicas en paralelo y etiqueta cada `ReducedContext`.

    `user_message` acepta `UserMessage`, str o dict de frontend
    (`question` / `history`). `techniques` acepta ids, dicts o
    `TechniqueRequest`. Si un hilo falla, se relanza la excepción original.
    """
    msg = as_user_message(user_message)
    reqs = normalize_technique_requests(techniques)
    cands = as_candidates(candidates)
    catalog = catalog or MethodCatalog.from_file()
    _warm_catalog(catalog, [req.technique_id for req in reqs])
    if len(reqs) == 1:
        contexts = [_apply_one(reqs[0], msg, cands, catalog)]
    else:
        workers = max(1, min(int(max_workers), MAX_WORKERS, len(reqs)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                pool.submit(_apply_one, req, msg, cands, catalog) for req in reqs
            ]
            contexts = [future.result() for future in futures]

    contexts.sort(key=lambda item: item.order)
    return LabeledContextBundle(
        user_message=msg,
        candidates=cands,
        contexts=contexts,
    )


_WARMED_METHODS: set[str] = set()


def _expand_method_ids(method_ids, catalog: MethodCatalog) -> list[str]:
    """Ids de catálogo a importar: técnicas sueltas + pasos de secuencias YAML."""
    wanted = list(method_ids) if method_ids is not None else list(catalog.known())
    out: list[str] = []
    seen: set[str] = set()
    for raw in wanted:
        tid = str(raw or "").strip()
        if not tid:
            continue
        names = [tid]
        if tid not in catalog.known():
            try:
                from prototipo.compression.sequence import load_sequence

                names = [step.method for step in load_sequence(tid).steps]
            except Exception:
                names = [tid]
        for name in names:
            if name in catalog.known() and name not in seen:
                seen.add(name)
                out.append(name)
    return out


def _warm_catalog(catalog: MethodCatalog, method_ids=None) -> None:
    """Importa las clases pedidas en este hilo.

    Evita un deadlock de importlib si varios `catalog.build` corren
    a la vez la primera vez (el paquete `techniques` se importa en paralelo).
    """
    for method_id in _expand_method_ids(method_ids, catalog):
        if method_id in _WARMED_METHODS:
            continue
        catalog.build(method_id)
        _WARMED_METHODS.add(method_id)


def _copy_candidates(candidates: CandidateSet) -> CandidateSet:
    """Copia chunks para no compartir estado mutable entre hilos."""
    isolated = [
        Chunk(
            id=chunk.id,
            text=chunk.text,
            score=chunk.score,
            metadata=dict(chunk.metadata),
        )
        for chunk in candidates.chunks
    ]
    return CandidateSet(chunks=isolated, route=candidates.route)


def _apply_one(
    req: TechniqueRequest,
    msg: UserMessage,
    cands: CandidateSet,
    catalog: MethodCatalog,
) -> LabeledContext:
    t0 = time.perf_counter()
    own_candidates = _copy_candidates(cands)
    cached = _recall_reduced(req, msg, own_candidates)
    if cached is not None:
        return LabeledContext(
            technique_id=req.technique_id,
            order=req.order,
            reduced=cached,
            user_message=msg,
        )
    with _inference_mode():
        if req.technique_id in catalog.known():
            reduced = _run_catalog_method(req, msg, own_candidates, catalog)
        else:
            reduced = run_compression_sequence(
                req.technique_id,
                user_message=msg,
                candidates=own_candidates,
                catalog=catalog,
            )
    reduced.latency_ms = max(int(reduced.latency_ms or 0), max(0, int((time.perf_counter() - t0) * 1000)))
    _remember_reduced(req, msg, own_candidates, reduced)
    return LabeledContext(
        technique_id=req.technique_id,
        order=req.order,
        reduced=reduced,
        user_message=msg,
    )


def _inference_mode():
    """Sin autograd en S5: menos RAM y pelea de threads en torch."""
    try:
        import torch

        return torch.inference_mode()
    except Exception:
        from contextlib import nullcontext

        return nullcontext()


def _s5_digest(req: TechniqueRequest, msg: UserMessage, candidates: CandidateSet) -> str:
    from prototipo.data.ledger import query_hash

    params = json.dumps(req.params or {}, sort_keys=True, default=str)
    blob = "\n".join(f"{chunk.id}\t{chunk.text}" for chunk in candidates.chunks)
    return query_hash(f"{msg.text}\n{req.technique_id}\n{params}\n{blob}")


def _reduced_to_payload(reduced: ReducedContext) -> dict:
    chunks = None
    if reduced.chunks:
        chunks = [
            {
                "id": chunk.id,
                "text": chunk.text,
                "score": chunk.score,
                "metadata": dict(chunk.metadata or {}),
            }
            for chunk in reduced.chunks
        ]
    kind = reduced.kind.value if hasattr(reduced.kind, "value") else str(reduced.kind)
    return {
        "kind": kind,
        "text": reduced.text,
        "chunks": chunks,
        "method_id": reduced.method_id,
        "params": dict(reduced.params or {}),
        "tokens_in": reduced.tokens_in,
        "tokens_out": reduced.tokens_out,
        "ratio": reduced.ratio,
        "latency_ms": reduced.latency_ms,
        "warnings": list(reduced.warnings or []),
    }


def _reduced_from_payload(payload: dict) -> ReducedContext:
    raw_chunks = payload.get("chunks") or []
    chunks = [
        Chunk(
            id=str(row.get("id") or ""),
            text=str(row.get("text") or ""),
            score=float(row.get("score") or 0.0),
            metadata=dict(row.get("metadata") or {}),
        )
        for row in raw_chunks
        if isinstance(row, dict)
    ]
    kind_raw = str(payload.get("kind") or "TEXT")
    try:
        kind = RepresentationKind(kind_raw)
    except ValueError:
        kind = RepresentationKind.TEXT
    params = dict(payload.get("params") or {})
    params["s5_from_cache"] = True
    params["s5_reduce_ms_orig"] = int(payload.get("latency_ms") or 0)
    return ReducedContext(
        kind=kind,
        text=payload.get("text"),
        chunks=chunks or None,
        method_id=str(payload.get("method_id") or "identity"),
        params=params,
        tokens_in=int(payload.get("tokens_in") or 0),
        tokens_out=int(payload.get("tokens_out") or 0),
        ratio=float(payload.get("ratio") or 1.0),
        latency_ms=0,
        warnings=list(payload.get("warnings") or []),
    )


def _recall_reduced(
    req: TechniqueRequest,
    msg: UserMessage,
    candidates: CandidateSet,
) -> ReducedContext | None:
    try:
        from prototipo.data.agent import data_agent

        payload = data_agent().recall_s5(_s5_digest(req, msg, candidates))
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None
    try:
        return _reduced_from_payload(payload)
    except Exception:
        return None


def _remember_reduced(
    req: TechniqueRequest,
    msg: UserMessage,
    candidates: CandidateSet,
    reduced: ReducedContext,
) -> None:
    try:
        from prototipo.data.agent import data_agent

        data_agent().remember_s5(_s5_digest(req, msg, candidates), _reduced_to_payload(reduced))
    except Exception:
        return


def _run_catalog_method(
    req: TechniqueRequest,
    msg: UserMessage,
    candidates: CandidateSet,
    catalog: MethodCatalog,
) -> ReducedContext:
    technique = catalog.build(req.technique_id)
    chain = TechniqueDecorator(identity_chain, technique, req.params)
    state = CompressionState(
        user_message=msg,
        candidates=as_candidates(list(candidates.chunks)),
        sequence_name=req.technique_id,
    )
    state = chain(state)
    return state.to_reduced_context()
