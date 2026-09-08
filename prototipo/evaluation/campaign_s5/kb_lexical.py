"""Retrieve léxico sobre PDFs resumidos de ElMisio (sin MiniLM ni Groq)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from prototipo.adapters.elmisio.retrieval_stack import knowledge_base_root
from prototipo.compression.offline.text import overlap_score

PAGE_MIN_CHARS = 80
TOP_K = 7


@lru_cache(maxsize=1)
def load_kb_pages(root: str | None = None) -> tuple[dict[str, Any], ...]:
    from pypdf import PdfReader

    kb = Path(root) if root else knowledge_base_root()
    pages: list[dict[str, Any]] = []
    if not kb.is_dir():
        return tuple()
    for folder in sorted(p for p in kb.iterdir() if p.is_dir()):
        for pdf in sorted(folder.glob("*.pdf")):
            try:
                reader = PdfReader(str(pdf))
            except Exception:
                continue
            for index, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if len(text) < PAGE_MIN_CHARS:
                    continue
                pages.append(
                    {
                        "id": f"{folder.name}::p{index}",
                        "text": text,
                        "score": 0.0,
                        "metadata": {
                            "category": folder.name,
                            "source": pdf.name,
                            "page": index,
                        },
                    }
                )
    return tuple(pages)


def retrieve_kb_pages(question: str, *, top_k: int = TOP_K) -> list[dict[str, Any]]:
    pages = load_kb_pages()
    if not pages:
        return []
    ranked = sorted(
        pages,
        key=lambda item: (-overlap_score(question, item["text"]), item["id"]),
    )
    out: list[dict[str, Any]] = []
    for item in ranked[: max(1, top_k)]:
        chunk = dict(item)
        chunk["score"] = overlap_score(question, item["text"])
        out.append(chunk)
    return out
