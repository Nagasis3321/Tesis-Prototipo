"""S3 Chunker: split por párrafos, igual que pdf_utils.read_pdf_with_category."""

from __future__ import annotations

from typing import Optional

from prototipo.core.context import Chunk


class ElMisioParagraphChunker:
    def chunk(self, text: str, metadata: Optional[dict] = None) -> list[Chunk]:
        parts = [p.strip() for p in (text or "").split("\n\n") if p.strip()]
        meta = dict(metadata or {})
        return [
            Chunk(id=f"{meta.get('category', 'doc')}_{i}", text=p, metadata=dict(meta))
            for i, p in enumerate(parts)
        ]
