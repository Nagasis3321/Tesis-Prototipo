# Tabla de inclusión / descarte — bibliotecas C2

Autor conceptual: Isaac. 2026-08-15.  
URLs verificadas por WebSearch/WebFetch (ver [`fuentes.md`](fuentes.md)).  
Núcleo del prototipo **no** importa estas libs (`core/` queda limpio).

## Criterio aplicado (una línea)

¿Se enchufa con Adapter + registry sobre ElMisio (FAISS + Groq caja negra) **sin** tocar S1/S6 ni reescribir `process_chain`?

## Resumen

| # | Nombre | Tipo | Encaje | Decisión | Puerto |
|---|--------|------|--------|----------|--------|
| 1 | LangChain Context Compressors | compresión prompt | Alto | **Incluir experimento** | `ContextReducer` |
| 2 | LlamaIndex | orquestador | Bajo | **Relevar no implementar** | — (no se instala) |
| 3 | DSPy | orquestador | Bajo | **Relevar no implementar** | — |
| 4 | AutoRAG (Python legacy) | orquestador | Bajo | **Relevar no implementar** | — |
| 5 | LLMLingua / LLMLingua-2 | compresión prompt | Alto | **Incluir experimento** | `ContextReducer` |
| 6 | sentence-transformers | rerank / embeddings | Alto | **Incluir experimento** | `Reranker` (+ apoyo `Embedder`) |
| 7 | FAISS | (índice; no es S5) | Alto | **Incluir con matiz** | `Retriever` / índice S3–S4 |
| 8 | RAGAS | evaluación | Alto | **Incluir experimento** | `Observer` |
| 9 | ARES | evaluación | Medio | **Relevar no implementar** | `Observer` (solo si C9 lo pide) |
| 10 | BART + Hugging Face `transformers` | summarization | Alto | **Incluir experimento** | `ContextReducer` |
| 11 | Cross-encoder BERT | rerank | Alto | **Incluir experimento** | `Reranker` |
| 12 | ColBERT / RAGatouille | rerank / retrieval | Medio | **Incluir con matiz** | `Reranker` (no sustituir FAISS) |

---

## 1. LangChain Context Compressors

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | LangChain `BaseDocumentCompressor` / `ContextualCompressionRetriever`. API: <https://reference.langchain.com/python/langchain-core/documents/compressor/BaseDocumentCompressor>. Guía rerank+compressor: <https://docs.langchain.com/oss/python/integrations/document_transformers/cross_encoder_reranker>. Repo: <https://github.com/langchain-ai/langchain>. |
| **Tipo** | Compresión prompt (post-retrieve). El *orquestador* LangChain completo **no** es esta fila. |
| **Licencia** | MIT (langchain-ai/langchain). |
| **¿Plug-and-play sobre Groq?** | **Sí, en el extractor LLM** (`LLMChainExtractor` / `LLMChainFilter`): el compressor llama a un chat model (Groq vía `langchain-groq`, extra `elmisio`). `EmbeddingsFilter` **no** usa Groq: carga un embedder local. No hay fine-tune del LLM target. |
| **Encaje ElMisio** | **Alto.** El prototipo ya tiene Adapter `LangChainCompressorReducer` (`compress_documents(docs, query) → chunks`). No reescribe `process_chain`: S4 sigue `elmisio_hybrid`, S5 consume el compressor. |
| **Decisión** | **Incluir experimento** |
| **Puerto prototipo** | `ContextReducer`. Si se usa `ContextualCompressionRetriever` como Decorator, dejar el reducer S5 en `identity` para no comprimir dos veces (receta). |
| **Dependencia pip** | Extra actual: `langchain-core`. En C7 verificar si el extractor concreto vive en `langchain-classic` (docs 2026 importan desde ahí). **No** implica `llama-index`. |

---

## 2. LlamaIndex

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | LlamaIndex OSS. Docs: <https://developers.llamaindex.ai/python/framework/>. Repo: <https://github.com/run-llama/llama_index> (MIT). Postprocessors: <https://developers.llamaindex.ai/python/framework/module_guides/querying/node_postprocessors/node_postprocessors/>. |
| **Tipo** | Orquestador (índice + query engine + node postprocessors). |
| **Licencia** | MIT. |
| **¿Plug-and-play sobre Groq?** | Puede hablar APIs caja negra, pero el valor del framework es **reemplazar** el grafo de retrieval/query, no un Adapter de un solo puerto. |
| **Encaje ElMisio** | **Bajo.** ElMisio ya indexa y recupera en producción; montar LlamaIndex sería un segundo orquestador. El PDF lo cita como estado del arte a **relevar**, no como dependencia del prototipo. |
| **Decisión** | **Relevar no implementar** |
| **Puerto prototipo** | Ninguno en C7. Un `SentenceTransformerRerank` de LlamaIndex se reimplementa más barato con `sentence-transformers` directo → `Reranker`. |
| **Dependencia pip** | `llama-index` — **no se agrega**. El PDF no promete instalarlo. |

---

## 3. DSPy

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | DSPy (Stanford NLP). Docs: <https://dspy.ai/>. Repo: <https://github.com/stanfordnlp/dspy> (MIT). |
| **Tipo** | Orquestador (programar + optimizar prompts/pesos). |
| **Licencia** | MIT. |
| **¿Plug-and-play sobre Groq?** | Puede usar un LM remoto, pero el núcleo es **optimizar** prompts o pesos. Eso empuja a tocar S6 (`PromptBuilder` / plantilla ElMisio) o a fine-tune, fuera del criterio Adapter-sobre-S5. |
| **Encaje ElMisio** | **Bajo.** Optimizar la plantilla institucional o el generador contradice “no reescribir `process_chain`” y “Groq caja negra”. Sirve como contraste teórico (compilar vs comprimir). |
| **Decisión** | **Relevar no implementar** |
| **Puerto prototipo** | — (un compilador DSPy no es `ContextReducer`). |
| **Dependencia pip** | `dspy` — no se agrega. |

---

## 4. AutoRAG (Python AutoML / legacy)

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | AutoRAG (Marker-Inc-Korea). Docs Python: <https://marker-inc-korea.github.io/AutoRAG/>. Repo: <https://github.com/Marker-Inc-Korea/AutoRAG>. PyPI: <https://pypi.org/project/AutoRAG/>. |
| **Tipo** | Orquestador (AutoML de pipelines RAG). |
| **Licencia** | Apache-2.0 el paquete Python `AutoRAG`. El monorepo (2026) hospeda **AutoRAG 2.0** (agente Node/Bun); el AutoML Python está en `legacy/` en mantenimiento. |
| **¿Plug-and-play sobre Groq?** | El AutoML evalúa **combinaciones enteras** (parse → retrieve → generate). No es un compressor enchufable. AutoRAG 2.0 ni siquiera es el stack Python del prototipo. |
| **Encaje ElMisio** | **Bajo.** Buscar “el mejor pipeline” implica no congelar S4 ElMisio. El caso de tesis compara **S5** sobre el mismo `CandidateSet`. |
| **Decisión** | **Relevar no implementar** |
| **Puerto prototipo** | — (un orquestador AutoML no mapea a un puerto). |
| **Dependencia pip** | `AutoRAG` — no se agrega. |

---

## 5. LLMLingua / LLMLingua-2

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | Microsoft LLMLingua (LLMLingua, LongLLMLingua, LLMLingua-2). Repo: <https://github.com/microsoft/LLMLingua> (MIT). Sitio: <https://llmlingua.com/>. LLMLingua-2: <https://llmlingua.com/llmlingua2.html>. Paper LLMLingua-2: ACL Findings 2024 <https://aclanthology.org/2024.findings-acl.57/> (publicado; no preprint). |
| **Tipo** | Compresión prompt (token classification / entropy; question-aware). |
| **Licencia** | MIT (código). Modelos Hub `microsoft/llmlingua-2-*` (pesos locales, no el LLM Groq). |
| **¿Plug-and-play sobre Groq?** | **Sí respecto del generador:** comprime texto **antes** de S6; Groq sigue caja negra. **Requiere pesos locales** del compressor (p. ej. `microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank`). No fine-tune del Llama de Groq. |
| **Encaje ElMisio** | **Alto.** Extra `llmlingua` y Adapter `LLMLingua2Reducer` ya existen; stub `llmlingua2` en `methods.yaml`. Multilingüe encaja con normativa ciudadana. LongLLMLingua es el mismo `pip`, otro `method_id`. |
| **Decisión** | **Incluir experimento** |
| **Puerto prototipo** | `ContextReducer` (`kind=TEXT`, `requires_query=True`). |
| **Dependencia pip** | `llmlingua` (extra del prototipo). |

---

## 6. sentence-transformers

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | Sentence Transformers. Docs: <https://www.sbert.net/docs/quickstart.html>. Repo: <https://github.com/huggingface/sentence-transformers> (Apache-2.0). |
| **Tipo** | Rerank (CrossEncoder) y embeddings (bi-encoder). No es compressor de prompt. |
| **Licencia** | Apache-2.0. |
| **¿Plug-and-play sobre Groq?** | **Pesos locales**, sin tocar Groq. Inferencia pretrained; fine-tune **opcional** y fuera de C7. |
| **Encaje ElMisio** | **Alto.** ElMisio ya usa MiniLM + FAISS (S3). La lib **no** se usa para reescribir el índice; se usa para el **cross-encoder** (fila 11) y, si hace falta, para `EmbeddingsFilter` de LangChain. |
| **Decisión** | **Incluir experimento** (vehículo del rerank; no reindexar). |
| **Puerto prototipo** | `Reranker`. Apoyo opcional a `Embedder` (offline S3, ya cubierto por ElMisio). |
| **Dependencia pip** | `sentence-transformers` (no está en extras hoy). |

---

## 7. FAISS

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | Faiss (Meta FAIR). Docs: <https://faiss.ai/>. Repo: <https://github.com/facebookresearch/faiss> (MIT). |
| **Tipo** | Índice / retrieval (S3–S4). **No** es técnica S5. |
| **Licencia** | MIT. |
| **¿Plug-and-play sobre Groq?** | Irrelevante: no habla con el LLM. CPU (`faiss-cpu`) basta para ~8 PDFs. |
| **Encaje ElMisio** | **Alto.** Ya está en producción (híbrido BM25+FAISS). Reimplementarlo rompería C6 (“misma pasada S4 a las tres ramas S5”). |
| **Decisión** | **Incluir con matiz** — se **mantiene**; no se reinstala como experimento S5 ni se cambia el índice a mitad de C9. |
| **Puerto prototipo** | `Retriever` / `IndexWriter` (S3–S4). No es `ContextReducer`. |
| **Dependencia pip** | `faiss-cpu` (producto ElMisio; no extra S5). |

---

## 8. RAGAS

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | Ragas. Docs: <https://docs.ragas.io/en/stable/>. Métricas RAG: <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/>. Repo: <https://github.com/vibrantlabsai/ragas> (Apache-2.0). Sitio: <https://www.ragas.io/>. |
| **Tipo** | Evaluación (S7). |
| **Licencia** | Apache-2.0. |
| **¿Plug-and-play sobre Groq?** | **Sí como juez LLM:** faithfulness / answer relevancy / context precision pueden ir contra Groq u OpenAI. No exige pesos del generador ElMisio ni fine-tune. |
| **Encaje ElMisio** | **Alto.** El PDF lo pone en el stack. Adapter `RagasObserver` ya reserva el gancho (`RUN_FINISHED`) sin acoplar S6. Reference-free encaja con no tener gold labels masivas. |
| **Decisión** | **Incluir experimento** |
| **Puerto prototipo** | `Observer` (S7). |
| **Dependencia pip** | `ragas` (extra del prototipo). |

---

## 9. ARES

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | ARES (Stanford FutureData). Código: <https://github.com/stanford-futuredata/ARES> (Apache-2.0). Docs: <https://ares-ai.vercel.app/>. Install: <https://ares-ai.vercel.app/installation.html>. PyPI: <https://pypi.org/project/ares-ai/>. Paper **publicado** NAACL 2024: <https://doi.org/10.18653/v1/2024.naacl-long.20>. Versión preprint (marcar): <https://arxiv.org/abs/2311.09476>. |
| **Tipo** | Evaluación. |
| **Licencia** | Apache-2.0. |
| **¿Plug-and-play sobre Groq?** | **No.** Genera datos sintéticos y **fine-tunea jueces** LM; PPI pide anotación humana. PyPI clava `transformers==4.40.1` y un árbol pesado. Groq no sustituye ese fine-tune. |
| **Encaje ElMisio** | **Medio.** Hay código (`pip install ares-ai`); el glosario lo nombra en S7. Operativamente es otro pipeline de entrenamiento, no un Observer de una tarde. RAGAS cubre el mismo rol con menos fricción. |
| **Decisión** | **Relevar no implementar** (código existe; no entra a C7). |
| **Puerto prototipo** | `Observer` en teoría. En C9, Likert + RAGAS bastan. |
| **Dependencia pip** | `ares-ai` — no se agrega. |

---

## 10. BART / Hugging Face `transformers` (summarization)

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | Hugging Face Transformers + `facebook/bart-large-cnn`. Lib: <https://huggingface.co/docs/transformers/tasks/summarization>. Repo lib: <https://github.com/huggingface/transformers> (Apache-2.0). Modelo: <https://huggingface.co/facebook/bart-large-cnn> (licencia del card: MIT). Paper BART ACL 2020; arXiv preprint: <https://arxiv.org/abs/1910.13461>. |
| **Tipo** | Summarization (abstractiva; familia RECOMP/BART del diagrama). |
| **Licencia** | Lib Apache-2.0; checkpoint BART-CNN MIT (card HF). |
| **¿Plug-and-play sobre Groq?** | **Pesos locales** del summarizer. Groq no se fine-tunea. BART-CNN es **inglés/noticias**: matiz de dominio (normativa AR); se documenta, no se descarta. |
| **Encaje ElMisio** | **Alto.** Stub `summarization` en `methods.yaml` apunta a este puerto. Adapter = `pipeline("summarization")` → `ReducedContext` texto. No toca S1/S6. |
| **Decisión** | **Incluir experimento** |
| **Puerto prototipo** | `ContextReducer` (`requires_query` según variante: BART genérico no; RECOMP-query sí). |
| **Dependencia pip** | `transformers`, `torch` (no están en extras hoy). |

---

## 11. Cross-encoder BERT

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | Cross-encoder vía Sentence Transformers. Uso: <https://www.sbert.net/docs/quickstart.html> (sección Cross Encoder). Familia típica: `cross-encoder/ms-marco-MiniLM-L6-v2` en el Hub. Guía LangChain (mismo patrón, otro wrapper): <https://docs.langchain.com/oss/python/integrations/document_transformers/cross_encoder_reranker>. |
| **Tipo** | Rerank (nodo RR). |
| **Licencia** | Lib Apache-2.0; checkpoints MS MARCO suelen Apache-2.0 (verificar card del modelo elegido en C7). |
| **¿Plug-and-play sobre Groq?** | **Pesos locales.** Un score `(query, chunk)` por candidato; Groq no interviene. Sin fine-tune. |
| **Encaje ElMisio** | **Alto.** Receta: `RerankingRetriever(elmisio_hybrid, CrossEncoderReranker(), top_n=7)`. Reduce tokens **indirectamente** (menos chunks a S5/S6) sin reescribir retrieval. MiniLM-L6 es viable en CPU. |
| **Decisión** | **Incluir experimento** |
| **Puerto prototipo** | `Reranker` (Decorator de `Retriever`). No es `ContextReducer`. |
| **Dependencia pip** | `sentence-transformers` (misma que fila 6). |

---

## 12. ColBERT (matiz)

| Campo | Valor |
|-------|--------|
| **Nombre + URL** | ColBERT (Stanford). Repo: <https://github.com/stanford-futuredata/ColBERT> (MIT). Wrapper de aplicación: RAGatouille <https://github.com/AnswerDotAI/RAGatouille> (Apache-2.0). Checkpoint: <https://huggingface.co/colbert-ir/colbertv2.0>. |
| **Tipo** | Rerank / retrieval (late interaction). En el diagrama del prototipo el nodo ColBERT cae en **Decorator `Reranker`**, no en un índice nuevo. |
| **Licencia** | ColBERT MIT; RAGatouille Apache-2.0. |
| **¿Plug-and-play sobre Groq?** | Pesos locales. **No** fine-tune de Groq. En la práctica pide **su propio índice** PLAID/FAISS de token-embeddings, distinto del FAISS de MiniLM de ElMisio. |
| **Encaje ElMisio** | **Medio.** Como retriever reemplazaría S4 (rompe “misma pasada `elmisio_hybrid`”). Como reranker sobre chunks ya recuperados es posible pero más pesado que un cross-encoder BERT, con poco beneficio en ~5–7 chunks. |
| **Decisión** | **Incluir con matiz** — se documenta; **no** entra a la lista corta C7 salvo que C3 exija late-interaction. Si se prueba: solo `Reranker` sobre `CandidateSet`, sin reindexar. |
| **Puerto prototipo** | `Reranker` (matiz). **No** `RetrievalRouter` ni nuevo `Retriever`. |
| **Dependencia pip** | `colbert-ai` y/o `ragatouille` — no se agrega en C7 base. |

---

## Fuera de tabla (explícito)

| Tema | Nota |
|------|------|
| LangChain **como orquestador** del chat | El extra `elmisio` ya usa `langchain-groq` en el `LlmClient`. Eso no autoriza reescribir S1–S6 con LCEL. |
| xRAG / ICAE | No son libs de esta tabla. El puerto `EMBEDDINGS` + `accepts_embeddings=False` (Groq) las descarta en C3 por incompatibilidad de representación. |
| `llama-index` en `pyproject.toml` | **No está.** No inventar que el PDF lo instala. |
