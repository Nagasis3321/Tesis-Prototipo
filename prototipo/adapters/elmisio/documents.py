"""Conversión Document LangChain ↔ Chunk del núcleo."""

from __future__ import annotations

from prototipo.core.context import Chunk


def document_to_chunk(doc, fallback_id: str = "0") -> Chunk:
    meta = dict(getattr(doc, "metadata", {}) or {})
    chunk_id = str(meta.get("chunk_id") or meta.get("id") or fallback_id)
    return Chunk(
        id=chunk_id,
        text=getattr(doc, "page_content", None) or "",
        score=float(meta.get("score") or 0.0),
        metadata=meta,
    )


def chunk_to_document(chunk: Chunk):
    from langchain_core.documents import Document

    meta = dict(chunk.metadata)
    meta["chunk_id"] = chunk.id
    meta["score"] = chunk.score
    return Document(page_content=chunk.text, metadata=meta)
