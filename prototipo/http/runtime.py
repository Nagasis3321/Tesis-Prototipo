"""Sonda de imports: paquetes pip de S1–S7 en la imagen (sin cargar modelos)."""

from __future__ import annotations

import importlib
from typing import Any

from prototipo.http.knowledge import probe_knowledge_base

# módulo Python → etiqueta de inventario
IMAGE_IMPORTS: dict[str, str] = {
    "fastapi": "S1",
    "pydantic": "S1",
    "tiktoken": "S2",
    "tokenizers": "S2",
    "sentence_transformers": "S3",
    "langchain_huggingface": "S3",
    "faiss": "S3",
    "rank_bm25": "S3",
    "PyPDF2": "S3",
    "langchain": "S3",
    "langchain_community": "S3",
    "numpy": "S3",
    "torch": "S3",
    "transformers": "S3",
    "llmlingua": "S5",
    "nltk": "S5",
    "groq": "S6",
    "langchain_groq": "S6",
    "openai": "S6",
    "anthropic": "S6",
    "ragas": "S7",
    "pandas": "S7",
    "matplotlib": "S7",
    "bert_score": "S7",
    "redis": "S7",
    "sqlalchemy": "S7",
}


def probe_image_imports() -> dict[str, Any]:
    packages: dict[str, Any] = {}
    missing: list[str] = []
    for module, phase in IMAGE_IMPORTS.items():
        try:
            loaded = importlib.import_module(module)
            version = getattr(loaded, "__version__", None)
            packages[module] = {"ok": True, "phase": phase, "version": version}
        except Exception as exc:
            packages[module] = {"ok": False, "phase": phase, "error": str(exc)}
            missing.append(module)
    knowledge = probe_knowledge_base()
    return {
        "ok": not missing and bool(knowledge.get("ok")),
        "missing": missing,
        "packages": packages,
        "knowledge": knowledge,
    }
