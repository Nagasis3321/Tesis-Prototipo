# Familias S5 (y vecinas) → puerto del prototipo

Alineado a [`pipeline-rag-tokens.mmd`](../../Bibliografia/Anteproyecto/diagramas/pipeline-rag-tokens.mmd).
Una familia del diagrama **no** es un módulo nuevo de chat: cae en un puerto ya existente.

## S1 Entrada (caja negra)

| Nodo | Puerto / tipo | Notas |
|------|---------------|--------|
| Consulta del usuario (frontend) | `IncomingUserPayload` | Shape ElMisio (`question`) o genérico (`text` + `history`) |
| Normalización | `QuerySource.load` | Identity usa el historial del payload; ElMisio lo carga del store si falta |
| Mensaje del usuario | `UserMessage` (`Query` es alias) | Texto + historial. Se concatena en S6 con cualquier `ReducedContext` |

El módulo **no** conoce reducers ni el LLM. Cambiar de truncate a LLMLingua no toca S1.

## S3 Indexación (offline, no es el hot path)

| Nodo del diagrama | Puerto | Notas |
|-------------------|--------|--------|
| Chunking (Gao 2023) | `Chunker` | ElMisio hoy: split `\n\n` |
| Late Chunking | `Chunker` | Otra Strategy; mismo I/O |
| RAPTOR | `Chunker` + `IndexWriter` | Árbol hojas+resúmenes |
| Embeddings E5 | `Embedder` | ElMisio hoy: MiniLM |
| FAISS + HNSW | `IndexWriter` / índice del `Retriever` | |

## S4 Recuperación

| Nodo | Puerto | Notas |
|------|--------|--------|
| Embedding de la consulta | interno al `Retriever` | |
| Retriever bi-encoder / REALM / RAG | `Retriever` | Adapter: `elmisio_hybrid` |
| Adaptive-RAG, Self-RAG | `RetrievalRouter` | `none` / `once` / `iterative` |
| Chunks top-k | `CandidateSet` | Tipo, no módulo |

## S5 Reducción de tokens

| Nodo del diagrama | Puerto | Representación | `requires_query` |
|-------------------|--------|----------------|------------------|
| Summarization (RECOMP, BART) | `ContextReducer` | `TEXT` (abstractivo) | RECOMP: sí |
| Semantic pruning (Selective Context, LLMLingua) | `ContextReducer` | `CHUNKS` / spans | suele sí |
| Re-ranking (Humeau, Nogueira, ColBERT) | **Decorator** de `Retriever` (`Reranker`) | sigue `CandidateSet` | sí |
| Compresión extrema (xRAG, ICAE) | `ContextReducer` | `EMBEDDINGS` | depende |
| Long context (LongRAG, Xu 2024) | `Retriever` y/o `Chunker` | reducer = `identity` | no |
| Compresión prompts (LongLLMLingua, LLMLingua-2) | `ContextReducer` | `TEXT` o `CHUNKS` | sí si question-aware |

Baseline ElMisio:

- `truncate_chars` (1200) → `ContextReducer` (lo que hoy está mezclado en el prompt)
- `identity` → control \(C_0\) sin truncar

## S6 Generación

| Nodo | Puerto |
|------|--------|
| Armado del prompt (in-context / REPLUG) | `PromptBuilder` |
| LLM vía API (Groq / OpenAI) | `LlmClient` |
| Respuesta | `LlmResult` → `RunRecord` |

## S7 Evaluación

| Nodo | Puerto |
|------|--------|
| RAGAS, ARES, BERTScore, RAGChecker | `Observer` |

## Producto (no está en el diagrama teórico)

| Preocupación ElMisio | Puerto |
|----------------------|--------|
| JWT, indebidos, cupo 20 000, suspensión | `Gate` (delante de S1) |

## Patrones por problema

| Problema | Patrón | Dónde |
|----------|--------|--------|
| Técnicas intercambiables | Strategy | cada puerto |
| Combinar rerank + compress | Decorator | `RerankingRetriever`, `CompressingRetriever` |
| Adoptar una lib | Adapter | `prototipo/adapters/*` |
| Métricas / RAGAS / persistencia | Observer | bus de `Pipeline` |
| Elegir el grafo | Registry / Factory | YAML `method_id` |
| ElMisio actual | Facade | `adapters/elmisio/facade.py` (no montado en `/answer/`) |
