# Lista corta — candidatos a implementar en C7

Autor conceptual: Isaac. 2026-08-15.  
Orden: primero lo que ya tiene Adapter/extra y comprime S5; después rerank; después summarization; último S7.  
Criterio: Adapter + registry, ElMisio S4 fijo, Groq caja negra, **sin** tocar S1/S6.

| Orden | Biblioteca | Puerto | Extra / pip | Por qué va primero |
|-------|------------|--------|-------------|-------------------|
| 1 | **LLMLingua-2** (`llmlingua`) | `ContextReducer` | extra `llmlingua` | Adapter y stub YAML ya existen. Compresión question-aware sobre texto; Groq no se toca. Variante LongLLMLingua = mismo paquete, otro `method_id`. |
| 2 | **LangChain Context Compressors** (`BaseDocumentCompressor`: extractor/filtro LLM o `EmbeddingsFilter`) | `ContextReducer` | extra `langchain` (`langchain-core`; C7 confirma `langchain-classic` si el import de la receta lo exige) | Citado en el PDF. Adapter `LangChainCompressorReducer` ya traduce I/O. El extractor LLM es plug-and-play sobre Groq. |
| 3 | **Cross-encoder BERT** (`sentence-transformers`, p. ej. MiniLM MS MARCO) | `Reranker` | `sentence-transformers` | Nodo RR del diagrama. Decorator sobre `elmisio_hybrid`; no reindexa FAISS. CPU-viable. |
| 4 | **BART summarization** (`transformers` + `facebook/bart-large-cnn` u otro checkpoint documentado) | `ContextReducer` | `transformers`, `torch` | Stub `summarization` en `methods.yaml`. Familia abstractiva del marco. Matiz: BART-CNN es inglés/noticias — se mide, no se oculta. |
| 5 | **RAGAS** | `Observer` | extra `ragas` | Stack del PDF. Gancho `RagasObserver` ya reservado. Juez vía API; no fine-tune. |
| 6 | **sentence-transformers** (bi-encoder, solo apoyo) | apoyo a `EmbeddingsFilter` / consistencia MiniLM | mismo `sentence-transformers` que #3 | No se reescribe S3. Se usa si el compressor LangChain #2 necesita embedder local. El índice FAISS de ElMisio **no** se regenera aquí. |

## Explicitamente fuera de C7 (aunque se relevaron)

- LlamaIndex, DSPy, AutoRAG — orquestadores; el PDF pide relevarlos, no instalarlos.
- ARES — hay código (`ares-ai`); pide fine-tune de jueces + PPI.
- ColBERT / RAGatouille — matiz: no sustituir FAISS; el cross-encoder cubre RR con menos costo.
- FAISS — **ya está**; no es ítem de implementación S5.

Combinación prevista por la receta (no es otra lib): `rerank` (#3) **luego** `llmlingua2` (#1), YAML `rerank_then_llmlingua2`.
