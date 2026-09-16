"""FAISS + BM25 de ElMisio sin instanciar ChatGroq.

`rag_engine_chat` carga Groq y recarga la KB al importar. Este módulo replica
`reload_knowledge_base` para que S4 se pueda testear in-process, local, sin API.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from prototipo.adapters.elmisio.backend import BACKEND_ROOT, ensure_backend_on_path
from prototipo.core.exceptions import KnowledgeBaseMissingError

KB_DIRNAME = "base_conocimiento_resumido"
INDEX_DIRNAME = "faiss_index"

_STACK: Optional["ElMisioRetrievalStack"] = None


def knowledge_base_root() -> Path:
    return BACKEND_ROOT / KB_DIRNAME


def faiss_index_root() -> Path:
    return BACKEND_ROOT / "App" / INDEX_DIRNAME


def require_knowledge_base() -> Path:
    root = knowledge_base_root()
    if not root.is_dir():
        raise KnowledgeBaseMissingError(root)
    has_files = any(path.is_file() for path in root.rglob("*"))
    if not has_files:
        raise KnowledgeBaseMissingError(root)
    return root


def compute_kb_fingerprint(root: Path | None = None) -> str:
    """Huella estable: ruta relativa + bytes. Sin mtime (Docker COPY la cambia)."""
    kb = root or require_knowledge_base()
    digest = hashlib.sha256()
    files = sorted(path for path in kb.rglob("*") if path.is_file())
    if not files:
        raise KnowledgeBaseMissingError(kb)
    for path in files:
        relative = path.relative_to(kb).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _enrich_text_for_lex(doc) -> str:
    from App.services.alias import get_category_aliases
    from App.services.retrieval import norm, tokenize

    meta = getattr(doc, "metadata", {}) or {}
    category = meta.get("category_norm", "")
    aliases = get_category_aliases().get(category, [])
    base = doc.page_content or ""
    extra = " ".join([category] + [norm(alias) for alias in aliases])
    return f"{base}\n{extra}"


def _build_bm25(all_documents):
    from App.services.retrieval import tokenize
    from rank_bm25 import BM25Okapi

    corpus = [tokenize(_enrich_text_for_lex(doc)) for doc in all_documents]
    bm25 = BM25Okapi(corpus)
    idx2doc = {index: doc for index, doc in enumerate(all_documents)}
    return bm25, idx2doc


def merge_and_dedup_context(current_docs, previous_docs, final_k=10):
    """Misma política que `rag_engine_chat.merge_and_dedup_context` (sin importar Groq)."""
    merged_documents = []
    index_by_chunk = {}

    def get_cid(doc, fallback_prefix):
        meta = getattr(doc, "metadata", {}) or {}
        cid = meta.get("chunk_id")
        if not cid:
            cid = f"{fallback_prefix}_{abs(hash(doc.page_content))}"
            meta["chunk_id"] = cid
            doc.metadata = meta
        return cid

    def get_origin(doc, default):
        meta = getattr(doc, "metadata", {}) or {}
        if "origin" not in meta:
            meta["origin"] = default
            doc.metadata = meta
        return meta["origin"]

    def get_mod_date(doc):
        return (getattr(doc, "metadata", {}) or {}).get("mod_date", "")

    def logic_replace(existing_doc, new_doc):
        existing_origin = get_origin(existing_doc, "unknown")
        new_origin = get_origin(new_doc, "unknown")
        if existing_origin == "previous" and new_origin == "current":
            return True
        if existing_origin == new_origin:
            if get_mod_date(existing_doc) < get_mod_date(new_doc):
                return True
        return False

    for doc in current_docs:
        get_origin(doc, "current")
        cid = get_cid(doc, "current")
        if cid in index_by_chunk:
            index = index_by_chunk[cid]
            if logic_replace(merged_documents[index], doc):
                merged_documents[index] = doc
        else:
            index_by_chunk[cid] = len(merged_documents)
            merged_documents.append(doc)

    for doc in previous_docs:
        get_origin(doc, "previous")
        cid = get_cid(doc, "previous")
        if cid in index_by_chunk:
            index = index_by_chunk[cid]
            if logic_replace(merged_documents[index], doc):
                merged_documents[index] = doc
        else:
            index_by_chunk[cid] = len(merged_documents)
            merged_documents.append(doc)

    if final_k is not None and final_k > 0:
        merged_documents = merged_documents[:final_k]
    return merged_documents


@dataclass
class ElMisioRetrievalStack:
    kb_root: Path
    index_directory: Path
    category_names: list[str]
    all_documents: list
    bm25: Any
    idx2doc: dict
    indices_por_categoria: dict
    global_faiss: Any
    fingerprint: str


def load_retrieval_stack(*, force: bool = False) -> ElMisioRetrievalStack:
    """Carga (o reusa) MiniLM + FAISS + BM25. Un solo hit de índice por proceso."""
    global _STACK
    kb = require_knowledge_base()
    fingerprint = compute_kb_fingerprint(kb)
    if _STACK is not None and not force and _STACK.fingerprint == fingerprint:
        return _STACK

    ensure_backend_on_path()
    try:
        from App.embeddings.hf_embeddings import embeddings
        from App.services.retrieval import norm
        from App.utils.faiss_utils import (
            create_faiss_indices,
            create_global_faiss,
            load_faiss_indices,
            load_global_faiss,
        )
        from App.utils.pdf_utils import read_pdf_with_category
    except ImportError as exc:
        raise ImportError(
            "S4 ElMisio necesita las deps del backend (sentence-transformers / "
            "langchain-huggingface / faiss). Activá el venv de "
            "ChatBot_ElMisio-GitLab/backend y `pip install -r Requirements.txt`. "
            f"Import original: {exc}"
        ) from exc

    category_names = sorted(
        name for name in kb.iterdir() if name.is_dir()
    )
    categories = [path.name for path in category_names]

    all_documents = []
    for category in categories:
        pdf_dir = kb / category
        for file in pdf_dir.iterdir():
            if not file.is_file():
                continue
            docs = read_pdf_with_category(str(file), category)
            all_documents.extend(docs)

    for index, doc in enumerate(all_documents):
        meta = getattr(doc, "metadata", {}) or {}
        if "chunk_id" not in meta:
            meta["chunk_id"] = f"chunk_{index}"
        cat_raw = meta.get("category") or meta.get("categoria") or ""
        meta["category_norm"] = norm(cat_raw)
        doc.metadata = meta

    bm25, idx2doc = _build_bm25(all_documents)
    index_directory = faiss_index_root()
    index_directory.mkdir(parents=True, exist_ok=True)

    indices_por_categoria = load_faiss_indices(categories, embeddings, str(index_directory))
    if not indices_por_categoria or len(indices_por_categoria) < len(categories):
        indices_por_categoria = create_faiss_indices(
            categories, all_documents, embeddings, str(index_directory)
        )

    global_faiss = load_global_faiss(embeddings, str(index_directory))
    if global_faiss is None:
        if not all_documents:
            raise KnowledgeBaseMissingError(kb)
        global_faiss = create_global_faiss(all_documents, embeddings, str(index_directory))

    _STACK = ElMisioRetrievalStack(
        kb_root=kb,
        index_directory=index_directory,
        category_names=categories,
        all_documents=all_documents,
        bm25=bm25,
        idx2doc=idx2doc,
        indices_por_categoria=indices_por_categoria,
        global_faiss=global_faiss,
        fingerprint=fingerprint,
    )
    return _STACK


def reset_retrieval_stack() -> None:
    global _STACK
    _STACK = None
