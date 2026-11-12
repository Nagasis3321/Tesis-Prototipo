"""Decorator: apilar rerank / métricas sobre Retriever o LlmClient sin etapas nuevas."""

from __future__ import annotations

import time

from prototipo.core.context import CandidateSet, LlmResult, PackedPrompt, Query
from prototipo.core.identity import IdentityReranker
from prototipo.core.ports import LlmClient, Reranker, Retriever


class RerankingRetriever:
    """Decorator de Retriever. El nodo RR de S5 vive aquí, no en el orquestador."""

    def __init__(self, inner: Retriever, reranker: Reranker | None = None, top_n: int = 7):
        self.inner = inner
        self.reranker = reranker or IdentityReranker()
        self.top_n = top_n

    def retrieve(self, query: Query, k: int) -> CandidateSet:
        retrieved_k = max(k, self.top_n)
        candidates = self.inner.retrieve(query, retrieved_k)
        return self.reranker.rerank(query, candidates, self.top_n)


class MetricsRetriever:
    """Mide latencia de retrieve y la guarda en extras del CandidateSet via metadata dummy."""

    def __init__(self, inner: Retriever):
        self.inner = inner
        self.last_latency_ms = 0

    def retrieve(self, query: Query, k: int) -> CandidateSet:
        t0 = time.perf_counter()
        result = self.inner.retrieve(query, k)
        self.last_latency_ms = int((time.perf_counter() - t0) * 1000)
        return result


class CompressingRetriever:
    """Estilo LangChain ContextualCompressionRetriever: retrieve + reduce → CandidateSet.

    Si se usa, el reducer de S5 debería ser Identity para no comprimir dos veces.
    """

    def __init__(self, inner: Retriever, reducer, token_counter, budget=None):
        self.inner = inner
        self.reducer = reducer
        self.token_counter = token_counter
        self.budget = budget

    def retrieve(self, query: Query, k: int) -> CandidateSet:
        from prototipo.core.context import Chunk, RepresentationKind

        raw = self.inner.retrieve(query, k)
        reduced = self.reducer.reduce(raw, query, self.budget, self.token_counter)
        if reduced.kind == RepresentationKind.CHUNKS and reduced.chunks is not None:
            return CandidateSet(chunks=list(reduced.chunks), route=raw.route)
        text = reduced.text or ""
        return CandidateSet(
            chunks=[Chunk(id="compressed", text=text, metadata={"method": reduced.method_id})],
            route=raw.route,
        )


class MetricsLlmClient:
    def __init__(self, inner: LlmClient):
        self.inner = inner
        self.name = getattr(inner, "name", "decorated_llm")
        self.accepts_embeddings = getattr(inner, "accepts_embeddings", False)
        self.last_stream_result: LlmResult | None = None

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        t0 = time.perf_counter()
        result = self.inner.complete(prompt)
        if not result.latency_ms:
            result.latency_ms = int((time.perf_counter() - t0) * 1000)
        return result

    def stream(self, prompt: PackedPrompt):
        from prototipo.core.identity import text_stream_chunks

        t0 = time.perf_counter()
        inner_stream = getattr(self.inner, "stream", None)
        if callable(inner_stream):
            for delta in inner_stream(prompt):
                yield delta
            result = getattr(self.inner, "last_stream_result", None)
            if result is not None and not result.latency_ms:
                result.latency_ms = int((time.perf_counter() - t0) * 1000)
            self.last_stream_result = result
            return
        result = self.complete(prompt)
        self.last_stream_result = result
        for chunk in text_stream_chunks(result.text or ""):
            yield chunk
