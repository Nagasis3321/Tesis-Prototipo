# Alcance del TFC: qué se experimenta y qué es solo marco

La tesis **es de compresión de contexto** (S5): comparar técnicas que acortan el texto recuperado **antes** de mandarlo a Groq, sobre el mismo retrieval ElMisio.

Todo lo demás que se investiga (tokenización, RAG, ventana de contexto, índices, evaluación) entra al **marco teórico**: explica *qué se está midiendo y por qué comprimir*, no se convierte en un segundo experimento.

## Experimento (se implementa y se compara)

| Qué | Etapa | Ejemplo |
|-----|-------|---------|
| Técnicas de **reducción de tokens del contexto RAG** | **S5** | Truncate, rerank+top-n, summarization, LLMLingua-2, pruning |
| Mismo `CandidateSet` (S4 fijo) × ≤3 ramas | C6 | `POST /experiment/compare` |
| Métricas de calidad vs tokens/latencia/costo | S7 | RAGAS/Likert sobre esas ramas |

Los **trabajos similares** son los que hacen *esto*: dataset + varias técnicas de compresión + tabla (Jha, PCToolkit, LongLLMLingua, RECOMP, CompAct). Ver [`tesis-y-trabajos-similares.md`](tesis-y-trabajos-similares.md).

## Marco teórico (se cita; no se compara como variable)

Se investiga lo suficiente para fundamentar el desarrollo. **No** hay A/B de tokenizers, ni de RoPE vs ALiBi, ni de FAISS vs Qdrant, ni de “otro orquestador”.

| Tema | Para qué se lee | Qué **no** se hace |
|------|-----------------|---------------------|
| **Tokenización** (BPE, SentencePiece, tiktoken, vocabulario de Llama/Groq) | Definir *token* como unidad de costo; explicar los ~45 k de la KB y por qué `ratio` se mide en tokens, no en palabras | No comparar tokenizers; no cambiar el tokenizer de Groq |
| Transformer, LLM, in-context learning | Qué es el generador caja negra | No entrenar ni sustituir Groq |
| RAG (Lewis, DPR, BM25, FAISS) | ElMisio *ya* recupera; la compresión actúa **después** | No rehacer S3/S4 como experimento (salvo inyectar 1× el retriever en el compare) |
| Ventana / lost-in-the-middle / RoPE / ALiBi | Motivar *por qué* comprimir en vez de pegar más contexto | No extender la ventana del modelo |
| KV-cache (H2O, SnapKV) | Contraste: eso es eficiencia de *serving*, no de prompt textual | No entra al `compare` (Groq no expone KV) |
| Métricas (RAGAS, BERTScore, Likert) | Instrumentos de S7 | El protocolo fino es **C5**, no otra tesis de métricas |

## Cómo citar en el informe

- Párrafo de tokenización: “el costo se mide en tokens BPE del modelo servido; SentencePiece/tiktoken son la herramienta de conteo” + `\cite{sennrich2016neural,kudo2018sentencepiece}` — **una sección corta del marco**, no un capítulo experimental.
- Párrafo de resultados: solo técnicas **S5** y la tabla técnica × métrica.

Si una cita del [`catalogo.yaml`](catalogo.yaml) es familia `tokenizacion`, `fundamentos` o `long_context` (salvo que motive S5), va al marco. Familia `compresion_hard` / `compresion_soft` / estudios comparativos de [`tesis-y-trabajos-similares.md`](tesis-y-trabajos-similares.md) van al núcleo del TFC.
