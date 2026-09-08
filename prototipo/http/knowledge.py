"""Inventario de la fuente de verdad ElMisio (PDFs resumidos + FAISS).

No carga MiniLM ni Groq. Sirve para el build de Docker y para GET /v1/knowledge.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from prototipo.adapters.elmisio.retrieval_stack import (
    compute_kb_fingerprint,
    faiss_index_root,
    knowledge_base_root,
)

MIN_CATEGORIES = 9
MIN_PDFS = 9


def probe_knowledge_base() -> dict[str, Any]:
    kb = knowledge_base_root()
    index = faiss_index_root()
    if not kb.is_dir():
        return {
            "ok": False,
            "error": f"No está la carpeta de trámites: {kb}",
            "root": str(kb),
            "categories": [],
            "documents": 0,
        }

    categories: list[dict[str, Any]] = []
    pdfs = 0
    for folder in sorted(path for path in kb.iterdir() if path.is_dir()):
        files = sorted(
            path.name
            for path in folder.iterdir()
            if path.is_file() and path.suffix.lower() == ".pdf"
        )
        pdfs += len(files)
        categories.append({"name": folder.name, "pdfs": files, "count": len(files)})

    fingerprint = None
    try:
        fingerprint = compute_kb_fingerprint(kb)
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "root": str(kb),
            "categories": categories,
            "documents": pdfs,
        }

    faiss_files = 0
    if index.is_dir():
        faiss_files = sum(1 for path in index.rglob("*") if path.is_file())

    aliases = Path(kb).parent / "data" / "aliases.json"
    ok = pdfs >= MIN_PDFS and len(categories) >= MIN_CATEGORIES and faiss_files > 0
    return {
        "ok": ok,
        "source": "elmisio_base_conocimiento_resumido",
        "root": str(kb),
        "index_root": str(index),
        "categories": categories,
        "documents": pdfs,
        "faiss_files": faiss_files,
        "kb_fingerprint": fingerprint,
        "aliases": aliases.is_file(),
        "in_image": True,
    }


def require_knowledge_in_image() -> None:
    report = probe_knowledge_base()
    if not report.get("ok"):
        raise SystemExit(
            "La imagen no tiene la fuente de verdad ElMisio "
            f"(PDFs en base_conocimiento_resumido + faiss_index): {report}"
        )
    print(
        f"KB ElMisio: {report['documents']} PDFs en "
        f"{len(report['categories'])} categorías; FAISS={report['faiss_files']}"
    )


if __name__ == "__main__":
    require_knowledge_in_image()
