# Mapa: idea del marco → etapa S1–S7 y archivo del prototipo

Alineado al glosario [`../00-glosario-pipeline.md`](../00-glosario-pipeline.md) y a [`../../../prototipo/docs/familias-s5-a-puertos.md`](../../../prototipo/docs/familias-s5-a-puertos.md).

**Convención de estado en prototipo**

| Etiqueta | Significado |
|----------|-------------|
| **Contrato** | Puerto o tipo existe; se puede enchufar un adapter. |
| **Catálogo / stub** | Id en `methods.yaml`; la técnica aún no comprime de verdad. |
| **Adapter esbozado** | Hay clase que llama (o reservó) una lib; no implica experimento C9. |
| **No codeado** | Solo marco teórico; no hay archivo de técnica. |

---

## S1 — Recibir la pregunta

| Idea del marco | Etapa | Archivo / tipo | Estado |
|----------------|-------|----------------|--------|
| Mensaje + historial (caja negra) | S1 | `prototipo/core/ports/` (`QuerySource`) · `prototipo/adapters/elmisio/query_source.py` | Contrato |
| Payload frontend ElMisio (`question`) | S1 | `IncomingUserPayload` → `UserMessage` (`prototipo/README.md`) | Contrato |
| Comparación ≤3 técnicas sobre el **mismo** mensaje | S1→S5 | `prototipo/generation/` (`generate_labeled_contexts`) | Contrato (técnicas stub) |

El mensaje de S1 **no cambia** al cambiar de LLMLingua a truncate. S6 concatena el mismo `UserMessage` con distintos `ReducedContext`.

---

## S2 — Contar / cortar en tokens

**Marco teórico, no variable experimental.** Se investiga BPE / SentencePiece / tiktoken para saber *en qué unidad* se reporta el ahorro. No hay comparación de tokenizers ni cambio del tokenizer de Groq.

| Idea del marco | Etapa | Archivo / tipo | Estado |
|----------------|-------|----------------|--------|
| Token como unidad de costo (BPE; ~45 k tokens de la KB) | S2 | Puerto `TokenCounter` | Contrato (`approx` en YAML baseline) |
| Ventana de contexto / costo de contextos largos (`press2022alibi`, `liu2024lost`) | S2 / S6 | No hay módulo ALiBi; es argumento de **por qué** comprimir | Marco |

---

## S3 — Índice (offline)

| Idea del marco | Etapa | Archivo / tipo | Estado |
|----------------|-------|----------------|--------|
| Chunking de PDFs ElMisio | S3 | `prototipo/adapters/elmisio/chunker.py` · `documents.py` | Adapter ElMisio (split actual del producto) |
| Late Chunking (`gunther2024late`) | S3 | Puerto `Chunker` | Contrato; **no** hay strategy Late Chunking |
| RAPTOR (árbol de resúmenes) | S3 (+ retrieval multi-nivel) | `Chunker` + `IndexWriter` (mapa de familias) | **No codeado** (no confundir con stub `summarization` de S5) |
| Embeddings + FAISS | S3 | `Embedder` / `IndexWriter`; FAISS vive en el backend ElMisio | Adapter vía retriever |
| DataSet versionado (8 PDFs, C4) | S3 | Snapshot experimental (aún no es esta carpeta) | Fuera de C1 |

---

## S4 — Recuperar chunks

| Idea del marco | Etapa | Archivo / tipo | Estado |
|----------------|-------|----------------|--------|
| RAG in-context / prepend (`ram2023incontext`, `shi2024replug`) | S4→S6 | `Retriever` + `PromptBuilder` | Contrato; ElMisio: prepend a Groq (caja negra) |
| Retriever híbrido BM25+FAISS (ElMisio) | S4 | `prototipo/adapters/elmisio/retriever.py` | Adapter; **el flujo `compare` aún no lo llama** (candidatos a mano; ver glosario C6) |
| DPR / SBERT / E5 | S4 | Puerto `Retriever` / `Embedder` | Marco; encoder actual = MiniLM del producto |
| Adaptive-RAG (`jeong2024adaptive`) | S4 | Puerto `RetrievalRouter` (`none` / `once` / `iterative`) | Contrato; router Identity en YAML |
| Self-RAG (`asai2024selfrag`) | S4 | Mismo `RetrievalRouter` (política, no compresor) | Contrato; **no** hay tokens de crítica |
| CRAG (`yan2024crag`) | S4 | Filtrado/corrección de retrieval (preprint) | **No codeado** |
| LongRAG / retrieval vs long-context (`jiang2024longrag`, `xu2024retrievalmeets`) | S4 / S3 | Reducer = `identity`; chunks más grandes | Marco; **no** es S5 de poda |

---

## S5 — Reducir tokens (corazón del TFC)

Fuente de ids: [`../../../prototipo/compression/catalog/methods.yaml`](../../../prototipo/compression/catalog/methods.yaml).

| Idea del marco | Key | Etapa | Archivo / id | Estado |
|----------------|-----|-------|--------------|--------|
| Control sin comprimir (\(C_0\)) | — | S5 | `identity` · `techniques/identity.py` · `experiments/configs/elmisio_identity.yaml` | Catálogo |
| Truncado actual ElMisio | — | S5 | `truncate_chars` · `techniques/truncate.py` · `elmisio_baseline.yaml` (`max_chars: 1200`) | Catálogo (comportamiento de producto) |
| Re-ranking (Nogueira, ColBERT, Humeau) | `nogueira2019passage`, `khattab2020colbert`, `humeau2020poly` | S5 **decorator** de S4 (nodo RR) | `rerank` · `techniques/rerank.py` · puerto `Reranker` · secuencia `compression/sequences/rerank_then_truncate.yaml` | Catálogo / stub. **No es xRAG** |
| Summarization / RECOMP / BART | `xu2024recomp`, `lewis2020bart` | S5 | `summarization` · `techniques/summarization.py` | Catálogo / stub (comentario YAML: RECOMP / BART) |
| Selective Context / poda | `li2023selective` | S5 | `pruning` · `techniques/pruning.py` | Catálogo / stub (`keep_ratio`) |
| LLMLingua-2 (y familia) | `pan2024llmlingua2` | S5 | `llmlingua2` · `techniques/llmlingua2.py` (stub) · **adapter real** `adapters/llmlingua/reducer.py` | Stub en catálogo + adapter `PromptCompressor` |
| LongLLMLingua (question-aware, long context) | `jiang2024longllmlingua` | S5 | Mismo puerto `ContextReducer`; no hay `method_id` distinto aún | Adapter familia LLMLingua; variante Long **no** parametrizada |
| LLMLingua-1 | `jiang2023llmlingua` | S5 | Mismo adapter `llmlingua` (lib Microsoft cubre la familia) | Sin `method_id` propio |
| xRAG (un token / modality bridge) | `cheng2024xrag` | S5 | `ContextReducer` con `kind=EMBEDDINGS` (receta) | **No codeado**. Groq es caja negra → candidato a **descarte o matiz en C3** |
| ICAE (memory slots) | `ge2024icae` | S5 | Misma representación `EMBEDDINGS` | **No codeado**; mismo matiz de acceso al modelo |
| RAPTOR como condensación | `sarthi2024raptor` | **S3** (índice), no un paso S5 token-a-token | — | No mezclar con `summarization` stub |
| LangChain compressors | `chase2022langchain` | S5 | `adapters/langchain/compressor.py` | Adapter esbozado |
| Combinar rerank + compress | — | S5 cadena | `TechniqueDecorator` · `compression/decorator.py` · `rerank_then_llmlingua2.example.yaml` | Secuencia YAML; C7 |

**HTTP de tesis (no montado en ElMisio):** `prototipo/http/api.py` — `POST /experiment/run` y `/compare`.

---

## S6 — Armar prompt + LLM

| Idea del marco | Etapa | Archivo | Estado |
|----------------|-------|---------|--------|
| Prepend in-context (REPLUG / RALM) | S6 | `prototipo/adapters/elmisio/prompt_builder.py` · `orchestration/` | Contrato |
| Groq Llama (caja negra) | S6 | `adapters/elmisio/llm.py` · YAML `llm: groq_llama70b` | Adapter; tests usan `EchoLlmClient` |
| Hasta 3 ramas en paralelo | S6 | `generation/` + `orchestration/` | Contrato |

---

## S7 — Evaluar

| Idea del marco | Etapa | Archivo | Estado |
|----------------|-------|---------|--------|
| RAGAS (faithfulness, relevancia, contexto) | S7 | Puerto `Observer` · `adapters/ragas/observer.py` | Gancho: scores `None` hasta C9 |
| ARES | S7 | Mismo puerto Observer | **No** hay adapter ARES |
| BERTScore / RAGChecker | S7 | Observer | **No codeado** |
| Likert 1–5 (ciego) | S7 | `prototipo/response/` (`apply_user_rating`, `to_display_dict`) | Contrato UI |

---

## Correcciones de mapeo (errores del `main.tex` original)

El PDF original titula **«XRAG (Cross-encoder re-ranking)»** y describe un cross-encoder citando `humeau2020poly`. Eso **mezcla dos familias**:

| Lo que el texto describe | Familia correcta | Etapa prototipo |
|--------------------------|------------------|-----------------|
| Cross-encoder reordena *top-n* | Re-ranking (`nogueira2019passage`, `khattab2020colbert`, `humeau2020poly`) | `Reranker` / `rerank` |
| Paper `cheng2024xrag` | Compresión extrema a **un token** (modality bridge) | `ContextReducer` `EMBEDDINGS` (no viable con Groq sin acceso interno) |

Versiones posteriores del Anteproyecto ya matizan; C1 fija el mapa para la **ejecución**. Detalle en [`nucleo-reduccion.md`](nucleo-reduccion.md).

---

## Lectura cruzada (marco → prototipo, una línea)

```
PDF ElMisio  →  S3 chunker/FAISS
Pregunta     →  S1 UserMessage
BM25+FAISS   →  S4 elmisio_hybrid  (compare: aún no)
Candidatos   →  S5 identity | truncate | rerank | pruning | summarization | llmlingua2
Prompt+Groq  →  S6
RAGAS/ARES/Likert → S7 observers + response/
```
