"""Retrieve léxico sobre los PDFs de trámites.

Se usa si FAISS/MiniLM no está disponible: igual hay contexto real para S5/S6.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from prototipo.compression.offline.text import overlap_score
from prototipo.core.context import CandidateSet, ChatTurn, Chunk, RetrievalRoute, TurnS4Result

_CORPUS: Optional[list[Chunk]] = None
_MAX_CHUNK = 900


def retrieve_lexical(
    question: str,
    history: list[ChatTurn] | None = None,
    *,
    k: int = 7,
) -> list[Chunk]:
    corpus = _load_corpus()
    if not corpus:
        return []
    query = question or ""
    for turn in history or []:
        if getattr(turn, "role", "") == "user" and getattr(turn, "content", ""):
            query = f"{query} {turn.content}"
    scored: list[Chunk] = []
    for item in corpus:
        score = overlap_score(query, item.text)
        if score <= 0:
            continue
        scored.append(
            Chunk(
                id=item.id,
                text=item.text,
                score=score,
                metadata=dict(item.metadata),
            )
        )
    scored.sort(key=lambda chunk: chunk.score, reverse=True)
    return scored[: max(1, k)]


def fill_empty_candidates(result: TurnS4Result, *, k: int = 7) -> TurnS4Result:
    if result.candidates.chunks:
        return result
    chunks = retrieve_lexical(result.user_message.text, result.conversation, k=k)
    if not chunks:
        return result
    result.candidates = CandidateSet(chunks=chunks, route=RetrievalRoute.ONCE)
    result.extras["retriever"] = "lexical_pdf"
    return result


def _load_corpus() -> list[Chunk]:
    global _CORPUS
    if _CORPUS is not None:
        return _CORPUS
    chunks: list[Chunk] = []
    try:
        from prototipo.adapters.elmisio.retrieval_stack import knowledge_base_root

        root = knowledge_base_root()
    except Exception:
        _CORPUS = []
        return _CORPUS
    if not root.is_dir():
        _CORPUS = []
        return _CORPUS
    for pdf in sorted(root.rglob("*.pdf")):
        text = _pdf_text(pdf)
        if not text.strip():
            continue
        category = pdf.parent.name
        for index, piece in enumerate(_split_text(text)):
            chunks.append(
                Chunk(
                    id=f"{pdf.stem}-{index}",
                    text=piece,
                    score=0.0,
                    metadata={"category": category, "source": pdf.name},
                )
            )
    _CORPUS = chunks
    return _CORPUS


def _pdf_text(path: Path) -> str:
    reader_cls = None
    try:
        from pypdf import PdfReader as reader_cls  # type: ignore
    except ImportError:
        try:
            from PyPDF2 import PdfReader as reader_cls  # type: ignore
        except ImportError:
            return ""
    try:
        reader = reader_cls(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    except Exception:
        return ""


def _split_text(text: str) -> list[str]:
    compact = " ".join((text or "").split())
    if not compact:
        return []
    pieces: list[str] = []
    start = 0
    while start < len(compact):
        pieces.append(compact[start : start + _MAX_CHUNK].strip())
        start += _MAX_CHUNK
    return [item for item in pieces if item]
