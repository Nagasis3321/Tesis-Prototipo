# Familias S5 → I/O, query y estado en el prototipo

Alineado a
[`pipeline-rag-tokens.mmd`](../../Anteproyecto/diagramas/pipeline-rag-tokens.mmd)
y a [`prototipo/docs/familias-s5-a-puertos.md`](../../../prototipo/docs/familias-s5-a-puertos.md).

Una familia del marco teórico **no** es un módulo nuevo de chat: cae en un
puerto (`ContextReducer`, `Reranker`, `Retriever`/`Chunker`). C3 “familia →
puerto” es ese mapa. La *selección* (entra / se descarta para ElMisio) es otra
decisión.

Contrato común de una técnica de `compression/techniques/`:

```
compress(chunks: list[Chunk], params: dict, query: UserMessage | None) → list[Chunk]
```

`TechniqueDecorator` arma esa llamada. Si `requires_query=true` y no hay texto
de pregunta → `RequiresQueryError`. La salida de una secuencia se guarda como
`ReducedContext(kind=CHUNKS, method_id=<nombre>)`.

**Stub hoy:** todas las clases del catálogo heredan `StubTechnique` y **no
alteran** los chunks. El adapter `adapters/llmlingua/reducer.py` es la única
lógica real esbozada (otra vía: puerto `ContextReducer` del pipeline, no el
stub del catálogo).

---

## 1. Summarization (RECOMP, BART)

| | |
|---|---|
| Nodo del diagrama | Summarization — RECOMP Xu 2024, BART Lewis 2020 |
| Puerto | `ContextReducer` |
| Representación | `TEXT` (abstractivo) cuando deje de ser stub; hoy el runner deja `CHUNKS` |
| Id catálogo | `summarization` |
| Clase | `prototipo.compression.techniques.summarization.SummarizationTechnique` |
| `requires_query` | **sí** (RECOMP es query-aware) |
| Params | `max_tokens` (default 256) |
| Stub hoy | **sí** |

**I/O.** Entran chunks candidatos (S4) + la pregunta. Debería salir un resumen
condicionado a la consulta, no una concatenación. El baseline ElMisio no
resume: trunca.

**ElMisio.** Útil si los 5–7 fragmentos son largos y redundantes (mismo trámite
en varios PDFs). Riesgo: un abstractivo puede inventar plazos o requisitos.
Hasta que el stub tenga un modelo (BART / extractor), no mide tokens reales.

---

## 2. Pruning (Selective Context, LLMLingua-1)

| | |
|---|---|
| Nodo del diagrama | Semantic pruning — Selective Context Li 2023, LLMLingua Jiang 2023 |
| Puerto | `ContextReducer` |
| Representación | `CHUNKS` / spans (borra tokens poco informativos, no reescribe) |
| Id catálogo | `pruning` |
| Clase | `prototipo.compression.techniques.pruning.PruningTechnique` |
| `requires_query` | **sí** |
| Params | `keep_ratio` (default 0.5) |
| Stub hoy | **sí** |

**I/O.** Entran los mismos chunks + query. Debería salir un subconjunto de
spans (o chunks recortados) con ratio ~ `keep_ratio`. No es re-rank: no
reordena para “los mejores k”; tira tokens semánticamente débiles.

**No confundir** con `llmlingua2` (familia “compresión de prompts”, Pan 2024).
En el diagrama, LLMLingua-1 aparece junto a pruning; LLMLingua-2 tiene nodo
propio (`CMP`).

**ElMisio.** Hipótesis de uso: PDFs con plantillas, encabezados y reiteraciones
(“el ciudadano deberá…”). Mitad de tokens si el ratio 0.5 se implementa.

---

## 3. Re-rank (cross-encoder, ColBERT)

| | |
|---|---|
| Nodo del diagrama | Re-ranking — Humeau 2020, Nogueira 2019, ColBERT |
| Puerto | **Decorator de `Retriever`** (`Reranker`), no un reducer puro |
| Representación | sigue `CandidateSet` (mismos chunks, otro orden / otro `top_n`) |
| Id catálogo | `rerank` |
| Clase | `prototipo.compression.techniques.rerank.RerankTechnique` |
| `requires_query` | **sí** |
| Params | `top_n` (default 7) |
| Stub hoy | **sí** |

**I/O.** Entran candidatos de S4 + query. Sale un `CandidateSet` reordenado y
recortado a `top_n`. **No reduce caracteres por sí solo**: si los 7 chunks
siguen enteros, el prompt puede ser igual de largo. Por eso la secuencia de
ejemplo es `rerank` *luego* `truncate_chars`.

En el pipeline “grande”, el patrón documentado es
`RerankingRetriever(elmisio_hybrid, CrossEncoderReranker(), top_n=7)`.
En `compression/` el mismo rol se expresa como primer paso de un YAML.

**ElMisio.** El híbrido BM25+FAISS ya trae ~7 docs. Un cross-encoder puede
subir el chunk que responde “¿dónde saco turno?” y bajar el que solo nombra
el organismo. El ahorro de tokens aparece cuando el paso siguiente recorta.

---

## 4. xRAG / ICAE (compresión extrema)

| | |
|---|---|
| Nodo del diagrama | Compresión extrema — xRAG Cheng 2024, ICAE Ge 2024 |
| Puerto | `ContextReducer` |
| Representación | `EMBEDDINGS` (no texto) |
| Id catálogo | **no hay** |
| `requires_query` | depende de la lib (a menudo sí) |
| Stub hoy | no está enchufado; hay un test de puerto (`xrag_stub`) |

**I/O.** Entran chunks; sale un vector / memoria comprimida. S6 (`PromptBuilder`
+ Groq/OpenAI) espera texto. `LlmClient.accepts_embeddings=False` lanza
`UnsupportedRepresentationError`. Eso **documenta el descarte de C3 por
incompatibilidad de puerto**, no un `if` en `process_chain`.

**ElMisio.** Groq es caja negra: no se inyectan embeddings en el prompt.
No conviene una combinación candidata hasta tener un LLM que acepte esa
representación. No inventar un id `xrag` en el catálogo “por completar el
diagrama”.

---

## 5. LongRAG / long context (Xu 2024)

| | |
|---|---|
| Nodo del diagrama | Long context — LongRAG Jiang 2024, Xu et al. 2024 |
| Puerto | `Retriever` y/o `Chunker` |
| Representación | reducer = **`identity`** (no comprime; manda más contexto) |
| Id catálogo | **no hay** (se usa `identity` + otro retrieve/chunk) |
| `requires_query` | no (el reducer identity no mira la query) |
| Stub hoy | `identity` sí está; LongRAG como retriever **no** |

**I/O.** Cambia S3/S4 (chunks más largos, o top-k mayor), no S5. El “método”
de compare sería `identity` contra `truncate_chars` / `llmlingua2`, con
**otros** candidatos (más texto). Eso no es una secuencia YAML de S5.

**ElMisio.** La ventana de Llama en Groq puede tragar más que 1200 chars, pero
el producto trunca por costo y por ruido. LongRAG es la hipótesis “¿y si no
comprimimos y pagamos más tokens?”. En paralelo compare entra como rama
`identity`, no como familia con clase propia… hasta que exista un retriever
`longrag` en el registry.

---

## 6. LLMLingua / LongLLMLingua / LLMLingua-2 (compresión de prompts)

| | |
|---|---|
| Nodo del diagrama | Compresión prompts — LongLLMLingua 2024, LLMLingua-2 Pan 2024 |
| Puerto | `ContextReducer` |
| Representación | `TEXT` o `CHUNKS` |
| Id catálogo | `llmlingua2` |
| Clase stub | `prototipo.compression.techniques.llmlingua2.LLMLingua2Technique` |
| Adapter real | `prototipo.adapters.llmlingua.reducer.LLMLingua2Reducer` |
| `requires_query` | **sí** (question-aware) |
| Params | `target_tokens` (default 400); el adapter también acepta `rate` |
| Stub hoy | **sí** en `techniques/`; el adapter **no** es stub (pide `pip install llmlingua`) |

**I/O stub.** Igual que el resto: chunks in, chunks out sin tocar.

**I/O adapter.** `CandidateSet` + `Query` + budget `B` →
`PromptCompressor().compress_prompt(context, question, target_token=B)` →
`ReducedContext(kind=TEXT, tokens_in, tokens_out, ratio, latency_ms)`.
El núcleo no importa `llmlingua`.

Hay **dos enchufes** con el mismo `method_id`:

1. Catálogo `compression/` (compare / secuencias) → stub.
2. Registry del pipeline (`reducer: llmlingua2`) → adapter.

Hasta que el stub llame al adapter (o se registre la misma clase en ambos),
`generate_labeled_contexts(["llmlingua2"])` **no comprime**. Ver
[ideas-implementacion.md](ideas-implementacion.md) punto 3.

**ElMisio.** Candidata fuerte de C7: query-aware, target ~400 tokens vs 1200
chars del truncate. Requiere instalar la lib en el entorno de experimentos,
no en el venv de producto.

---

## Controles que no son “familia del diagrama”

| Id | Rol | `requires_query` | Stub |
|----|-----|------------------|------|
| `identity` | Control \(C_0\): no modifica el contexto | no | sí (passthrough a propósito) |
| `truncate_chars` | Comportamiento actual ElMisio (`max_chars=1200`) | no | **sí — aún no corta** |

`identity` es obligatorio en casi todo compare: sin \(C_0\) no sabés si la
técnica mejoró o empeoró. `truncate_chars` es el baseline de *producto*, no
un paper del nodo S5.

---

## Tabla rápida

| Familia | Id hoy | Puerto | Entra | Sale (diseño) | Query | Stub |
|---------|--------|--------|-------|---------------|-------|------|
| Summarization | `summarization` | `ContextReducer` | chunks + pregunta | texto resumido | sí | sí |
| Pruning | `pruning` | `ContextReducer` | chunks + pregunta | spans/chunks recortados | sí | sí |
| Re-rank | `rerank` | Decorator / `Reranker` | `CandidateSet` + pregunta | mismos chunks, otro orden/`top_n` | sí | sí |
| xRAG / ICAE | — | `ContextReducer` | chunks | `EMBEDDINGS` | depende | no enchufado (Groq no) |
| LongRAG | — (`identity`) | `Retriever`/`Chunker` | — | más contexto, sin comprimir | no | retriever no existe |
| LLMLingua-2 | `llmlingua2` | `ContextReducer` | chunks + pregunta | texto comprimido ~400 tok | sí | stub; adapter esbozado |
| Control \(C_0\) | `identity` | `ContextReducer` | chunks | iguales | no | passthrough |
| Baseline ElMisio | `truncate_chars` | `ContextReducer` | chunks | primeros 1200 chars | no | stub (no trunca) |
