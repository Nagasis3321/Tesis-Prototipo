"""Adapter LangChain BaseDocumentCompressor → ContextReducer."""

from __future__ import annotations

import time
from typing import Any, Optional

from prototipo.core.context import (
    CandidateSet,
    Chunk,
    Query,
    ReducedContext,
    RepresentationKind,
)
from prototipo.core.ports import TokenCounter


class LangChainCompressorReducer:
    method_id = "langchain_compressor"
    requires_query = True

    def __init__(self, compressor: Any | None = None):
        self.compressor = compressor

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[Query],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        if self.compressor is None:
            raise ImportError(
                "Pasá un BaseDocumentCompressor en el constructor. "
                "Ver prototipo/docs/receta-adopcion-biblioteca.md"
            )
        from langchain_core.documents import Document

        t0 = time.perf_counter()
        docs = [
            Document(page_content=c.text, metadata={**c.metadata, "chunk_id": c.id})
            for c in candidates.chunks
        ]
        origin = "\n\n".join(c.text for c in candidates.chunks)
        tokens_in = token_counter.count(origin)
        q = query.text if query else ""
        compressed_docs = self.compressor.compress_documents(docs, q)
        chunks = [
            Chunk(
                id=str((d.metadata or {}).get("chunk_id") or i),
                text=d.page_content or "",
                metadata=dict(d.metadata or {}),
            )
            for i, d in enumerate(compressed_docs)
        ]
        joined = "\n\n".join(c.text for c in chunks)
        tokens_out = token_counter.count(joined)
        ratio = (tokens_out / tokens_in) if tokens_in else 1.0
        return ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=chunks,
            text=joined,
            method_id=self.method_id,
            params={"budget": budget},
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            ratio=ratio,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
