"""Registra nombres elmisio_* en el Registry. Lazy: no importa App hasta create()."""

from __future__ import annotations


def register_elmisio(reg) -> None:
    from prototipo.adapters.elmisio.backend import load_system_template
    from prototipo.adapters.elmisio.chunker import ElMisioParagraphChunker
    from prototipo.adapters.elmisio.conversation import ElMisioConversationSource
    from prototipo.adapters.elmisio.gate import ElMisioSecurityGate
    from prototipo.adapters.elmisio.llm import ElMisioGroqClient
    from prototipo.adapters.elmisio.observers import ElMisioPersistObserver
    from prototipo.adapters.elmisio.prompt_builder import ElMisioPromptBuilder
    from prototipo.adapters.elmisio.query_source import ElMisioQuerySource
    from prototipo.adapters.elmisio.retriever import ElMisioHybridRetriever

    reg.register("gate", "elmisio", ElMisioSecurityGate)
    reg.register("query_source", "elmisio", ElMisioQuerySource)
    reg.register("conversation_source", "elmisio", ElMisioConversationSource)
    reg.register("retriever", "elmisio_hybrid", ElMisioHybridRetriever)
    reg.register("chunker", "elmisio_paragraphs", ElMisioParagraphChunker)
    reg.register("prompt_builder", "elmisio", ElMisioPromptBuilder)
    reg.register("llm", "groq_llama70b", ElMisioGroqClient)
    reg.register("observer", "elmisio_persist", ElMisioPersistObserver)

    def _elmisio_prompt_with_template():
        return ElMisioPromptBuilder(template=load_system_template())

    reg.register("prompt_builder", "elmisio_template", _elmisio_prompt_with_template)
