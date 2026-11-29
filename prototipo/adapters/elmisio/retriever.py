"""S4 Retriever: BM25+FAISS de ElMisio vía stack (sin importar rag_engine_chat)."""

from __future__ import annotations

from typing import Any, Optional

from prototipo.adapters.elmisio.documents import document_to_chunk
from prototipo.adapters.elmisio.retrieval_stack import (
    ElMisioRetrievalStack,
    load_retrieval_stack,
    merge_and_dedup_context,
)
from prototipo.core.context import CandidateSet, Query, RetrievalRoute
from prototipo.core.message_filter import should_search_history_questions
from prototipo.data.s4_quality import attach_rrf_to_chunks


class ElMisioHybridRetriever:
    def __init__(
        self,
        *,
        max_history_questions: int = 3,
        documents_per_history_question: int = 4,
        documents_per_current_question: int = 5,
        max_final_context_documents: int = 7,
        stack: Optional[ElMisioRetrievalStack] = None,
    ):
        self.max_history_questions = max_history_questions
        self.documents_per_history_question = documents_per_history_question
        self.documents_per_current_question = documents_per_current_question
        self.max_final_context_documents = max_final_context_documents
        self._stack = stack

    def _stack_or_load(self) -> ElMisioRetrievalStack:
        if self._stack is not None:
            return self._stack
        self._stack = load_retrieval_stack()
        return self._stack

    def kb_fingerprint(self) -> str:
        return self._stack_or_load().fingerprint

    def retrieve(self, query: Query, k: int) -> CandidateSet:
        from prototipo.adapters.elmisio.backend import ensure_backend_on_path

        ensure_backend_on_path()
        from App.services.retrieval import get_context_docs_with_soft_routing

        stack = self._stack_or_load()
        previous_docs = []
        final_k = k or self.max_final_context_documents
        # Pregunta nueva: chunks solo de la KB. Follow-up corto: el historial suma.
        if should_search_history_questions(query.text):
            pairs = query.history_pairs()
            for previous_question, _answer in pairs[-self.max_history_questions :]:
                docs, _dbg = self._retrieve_docs(
                    get_context_docs_with_soft_routing,
                    previous_question,
                    stack=stack,
                    topk_lex=40,
                    topk_vec=40,
                    final_k=self.documents_per_history_question,
                )
                previous_docs.extend(docs)

        current_k = (
            self.documents_per_current_question if previous_docs else final_k
        )
        current_docs, dbg = self._retrieve_docs(
            get_context_docs_with_soft_routing,
            query.text,
            stack=stack,
            topk_lex=80,
            topk_vec=80,
            final_k=current_k,
        )
        merged = merge_and_dedup_context(
            current_docs,
            previous_docs,
            final_k=final_k,
        )
        chunks = [
            document_to_chunk(doc, fallback_id=str(i)) for i, doc in enumerate(merged)
        ]
        details = list((dbg or {}).get("details") or [])
        if details:
            chunks = attach_rrf_to_chunks(chunks, details)
        return CandidateSet(chunks=chunks, route=RetrievalRoute.ONCE)

    @staticmethod
    def _retrieve_docs(
        fn,
        question: str,
        *,
        stack: ElMisioRetrievalStack,
        topk_lex: int,
        topk_vec: int,
        final_k: int,
    ) -> tuple[list[Any], dict[str, Any]]:
        raw = fn(
            question,
            bm25=stack.bm25,
            idx2doc=stack.idx2doc,
            global_faiss=stack.global_faiss,
            indices_por_categoria=stack.indices_por_categoria,
            topk_lex=topk_lex,
            topk_vec=topk_vec,
            final_k=final_k,
            print_debug=False,
            return_debug=True,
        )
        if isinstance(raw, tuple) and len(raw) == 2:
            docs, dbg = raw
            return list(docs or []), dict(dbg or {})
        return list(raw or []), {}
