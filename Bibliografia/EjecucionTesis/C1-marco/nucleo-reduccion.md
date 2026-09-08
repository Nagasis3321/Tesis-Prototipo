# Núcleo de reducción de tokens (trabajos verificados)

Doce trabajos del eje **reducción / condensación de contexto** para ElMisio. El **catálogo exhaustivo** (221 citas: papers, repos, libs, tesis) está en [`catalogo.md`](catalogo.md) / [`catalogo.yaml`](catalogo.yaml). Esta página no se sustituye: fija qué es cada paper del núcleo **para no ejecutar el experimento sobre etiquetas incorrectas**.

URLs y estado editorial del núcleo: [`checklist-verificacion.md`](checklist-verificacion.md). Fichas largas: `../../Anteproyecto/documentacion/{key}.md` cuando existen.

No se reescribe el Anteproyecto. Se fija qué es cada paper **para no ejecutar el experimento sobre etiquetas incorrectas**.

---

## Corrección central: xRAG no es re-ranking

En el `main.tex` original, el subapartado **«XRAG (Cross-encoder re-ranking)»** describe un *cross-encoder* que reordena candidatos y cita `humeau2020poly`. En la introducción, `cheng2024xrag` aparece junto a Summarization y Semantic Pruning como si fueran la misma familia.

| | Re-ranking | xRAG (`cheng2024xrag`) |
|---|------------|-------------------------|
| **Qué hace** | Reordena pasajes ya recuperados; si se baja \(n\), bajan tokens de **texto**. | Proyecta el embedding del documento al espacio del LLM: el contexto puede ser **un token**. |
| **Entrada al generador** | Texto de chunks | Representación compacta (no el PDF en claro) |
| **Cita correcta** | `nogueira2019passage`, `khattab2020colbert`, `humeau2020poly` | `cheng2024xrag` (gemelo: `ge2024icae`) |
| **ElMisio / Groq** | Enchufable: nodo `rerank` | Groq no expone hidden states; **no es plug-and-play** en la API |

El prototipo ya separa ambos: `Reranker` vs `ContextReducer` con `kind=EMBEDDINGS` (receta; xRAG no implementado).

---

## 1. `jiang2023llmlingua` — LLMLingua

**Ficha:** no hay en `documentacion/` (hueco). Verificado: ACL Anthology [2023.emnlp-main.825](https://aclanthology.org/2023.emnlp-main.825/) (EMNLP 2023).

**Qué es.** Compresión de prompts *coarse-to-fine*: un LM pequeño estima importancia (perplejidad), hay controlador de presupuesto y poda iterativa a nivel de token. Pensado para LLMs **caja negra** (el generador no se reentrena).

**Qué NO es.** No es similitud coseno oración–pregunta (eso es el *Semantic Pruning* del Anteproyecto). No es RECOMP (no resume con un seq2seq de documentos RAG). No es xRAG.

**ElMisio.** Encaja en S5: los 5–7 chunks recuperados (~prompt largo) se pueden acortar **antes** de Groq. El PDF original cita esta key en el bullet de poda semántica; el ancla más fiel a *esa* descripción es Selective Context / embeddings, no LLMLingua.

**Prototipo.** Familia del adapter `prototipo/adapters/llmlingua/reducer.py` (lib `llmlingua`); no hay `method_id` `llmlingua` aparte de `llmlingua2`.

---

## 2. `jiang2024longllmlingua` — LongLLMLingua

**Ficha:** [`jiang2024longllmlingua.md`](../../Anteproyecto/documentacion/jiang2024longllmlingua.md). ACL 2024.

**Qué es.** Extensión de LLMLingua a **contexto largo**, *question-aware*, con reordenamiento de documentos para que la evidencia sobreviva a la compresión (relacionado con *lost in the middle*).

**Qué NO es.** No es LongRAG (`jiang2024longrag`: RAG con ventanas/chunks grandes). No sustituye al retriever.

**ElMisio.** Prioridad alta del listado de inclusiones: la KB completa ~45 k tokens; el prompt efectivo es historial + *top-k*. La compresión condicionada a la pregunta (“¿cuándo inscribo el DNI?”) es el régimen del chatbot ciudadano.

**Prototipo.** Mismo puerto S5 `ContextReducer`; aún no hay id de catálogo distinto de `llmlingua2`.

---

## 3. `pan2024llmlingua2` — LLMLingua-2

**Ficha:** [`pan2024llmlingua2.md`](../../Anteproyecto/documentacion/pan2024llmlingua2.md). Findings ACL 2024.

**Qué es.** Compresión **extractiva**, *task-agnostic* y de baja latencia: clasificador token-level destilado (no reescribe el texto).

**Qué NO es.** No es summarization abstractiva. No es LongLLMLingua (aquel es más question-aware / long-context). No es un sistema RAG.

**ElMisio.** Overhead de compresión vs ahorro en Groq: LLMLingua-2 es el candidato práctico del prototipo (`llmlingua2`, `target_tokens` por defecto 400). Texto institucional repetitivo (“en el marco de…”) es el caso de uso extractivo.

**Prototipo.** Stub `compression/techniques/llmlingua2.py` + adapter real `adapters/llmlingua/reducer.py`. Ejemplo C7: `experiments/configs/rerank_then_llmlingua2.example.yaml`.

---

## 4. `li2023selective` — Selective Context

**Ficha:** [`li2023selective.md`](../../Anteproyecto/documentacion/li2023selective.md). EMNLP 2023.

**Qué es.** Poda por **autoinformación**: un LM auxiliar estima qué unidades léxicas aportan poca información y las elimina (compresión extractiva por borrado).

**Qué NO es.** No es poda por umbral de coseno con la query (SBERT). No es la misma receta que LLMLingua (perplejidad + budget controller). No es resumen abstractivo.

**ElMisio.** PDFs de trámites con cláusulas legales: borrar “poca información” puede borrar condiciones. Hay que medir faithfulness (S7), no solo ratio de tokens.

**Prototipo.** Id `pruning` (stub). El nombre del catálogo mezcla “semantic pruning” del Anteproyecto con Selective Context; C3 deberá decidir si el stub implementa autoinformación, coseno, o ambos como métodos distintos.

---

## 5. `xu2024recomp` — RECOMP

**Ficha:** no hay (hueco). Verificado: ICLR 2024, OpenReview [mlJLVigNHp](https://openreview.net/forum?id=mlJLVigNHp); arXiv [2310.04408](https://arxiv.org/abs/2310.04408).

**Qué es.** Comprime **documentos recuperados** a un resumen textual **antes** del prepend in-context. Dos compresores: **extractivo** (oraciones útiles) y **abstractivo** (síntesis). Puede devolver cadena vacía (*selective augmentation*) si el retrieval no aporta.

**Qué NO es.** No es un retriever. No es LLMLingua (no poda tokens del prompt genérico con PPL). No es RAPTOR (RECOMP actúa en inferencia sobre el *top-k*; RAPTOR reestructura el índice).

**ElMisio.** Es el ancla correcta del bullet *Summarization* del Anteproyecto (ya citado en el PDF original). Riesgo: un resumen puede suavizar plazos, aranceles o requisitos de DNI. Compatible con Groq (la salida sigue siendo texto).

**Prototipo.** Stub `summarization` en `methods.yaml` (comentario: RECOMP / BART).

---

## 6. `lewis2020bart` — BART (ancla de summarization)

**Ficha:** [`lewis2020bart.md`](../../Anteproyecto/documentacion/lewis2020bart.md). ACL 2020.

**Qué es.** Encoder–decoder denoising; referencia canónica de **resumen abstractivo** seq2seq.

**Qué NO es.** No es `lewis2020retrieval` (RAG). No es RECOMP (BART es el modelo de generación; RECOMP es el método RAG+compresión). El emparejamiento de similares advierte no usar `goyal2020unified` (diálogo) como paper de summarization; esa key **no** aparece en el `main.tex` original del PDF.

**ElMisio.** Fundamenta por qué “resumir el contexto” no es trivial: el resumen genera texto nuevo y puede alterar hechos. Útil para C3 al elegir *extractivo vs abstractivo*.

**Prototipo.** Misma familia que el stub `summarization` (S5).

---

## 7. `sarthi2024raptor` — RAPTOR

**Ficha:** [`sarthi2024raptor.md`](../../Anteproyecto/documentacion/sarthi2024raptor.md). ICLR 2024.

**Qué es.** Índice **jerárquico**: clustering de chunks + resúmenes abstractivos recursivos; el retrieval puede usar hojas o nodos internos.

**Qué NO es.** No es un compresor de prompt en cada chat (no es LLMLingua). No es “un summary del PDF y listo”. No es Late Chunking.

**ElMisio.** Ocho PDFs largos y repetitivos: el árbol puede responder preguntas locales (formulario) y de conjunto (relación entre trámites) **sin** concatenar ~45 k tokens. El costo es **offline** (construir el árbol). Un resumen de nodo interno puede omitir excepciones legales → S7.

**Prototipo.** Mapa de familias: `Chunker` + `IndexWriter` (**S3**). No hay implementación. No usar el stub S5 `summarization` como si fuera RAPTOR.

---

## 8. `cheng2024xrag` — xRAG (definición correcta)

**Ficha:** no hay (hueco). Verificado: NeurIPS 2024, OpenReview [6pTlXqrO0p](https://openreview.net/forum?id=6pTlXqrO0p); proceedings [hash c5cf13…](https://proceedings.neurips.cc/paper_files/paper/2024/hash/c5cf13bfd3762821ef7607e63ee90075-Abstract.html); arXiv [2405.13792](https://arxiv.org/abs/2405.13792).

**Qué es.** Compresión **extrema** para RAG: el embedding denso del documento (ya usado en retrieval) se fusiona al espacio del LLM mediante un *modality bridge*. Retriever y LLM congelados; se evita pegar el texto. Régimen “un token” de documento.

**Qué NO es.** **No es re-ranking.** No es un cross-encoder. No produce un prompt textual más corto: cambia la **modalidad** del contexto.

**ElMisio.** Ahorro teórico máximo, pero Groq (Llama vía API) **no** permite inyectar un vector en el espacio residual del modelo. Candidato natural a **descarte o matiz** en C3 (el glosario ya lo anticipa). Si se discute en el informe, citarlo como límite del stack, no como técnica del `compare`.

**Prototipo.** Receta: `ContextReducer` `kind=EMBEDDINGS`. Sin código.

---

## 9. `ge2024icae` — ICAE

**Ficha:** [`ge2024icae.md`](../../Anteproyecto/documentacion/ge2024icae.md). ICLR 2024.

**Qué es.** *In-context Autoencoder*: comprime contexto largo a **slots / tokens de memoria** con espíritu de autoencoder; el LLM condiciona sobre esa forma corta.

**Qué NO es.** No es xRAG (meta similar, mecanismo distinto). No es poda extractiva tipo LLMLingua.

**ElMisio.** Misma familia “representación compacta” que xRAG. También exige control del modelo (no es un string a Groq). Sirve como **trabajo similar** a xRAG (pedido del director: duplicar referencias), no como tercera rama del experimento API.

**Prototipo.** Igual que xRAG: no codeado.

---

## 10. `nogueira2019passage` — Re-ranking BERT (cross-encoder)

**Ficha:** [`nogueira2019passage.md`](../../Anteproyecto/documentacion/nogueira2019passage.md). Preprint arXiv:1901.04085 (no citarlo como EMNLP/SIGIR).

**Qué es.** BERT como **cross-encoder** sobre pares (consulta, pasaje) para reordenar candidatos de un primer stage (p. ej. BM25).

**Qué NO es.** No es retriever de corpus completo. No es xRAG. No comprime por sí solo: reduce tokens **solo si** tras reordenar se envía un \(n\) menor.

**ElMisio.** El híbrido ya entrega ~5–7 docs; un reranker puede bajar a 3–5 de mayor precisión antes de Groq. Costo: latencia extra en S4/S5. Es lo que el PDF original **describía** bajo el título erróneo “XRAG”.

**Prototipo.** Id `rerank` (stub, `top_n` por defecto 7) y secuencia `rerank_then_truncate`.

---

## 11. `khattab2020colbert` — ColBERT (late interaction)

**Ficha:** [`khattab2020colbert.md`](../../Anteproyecto/documentacion/khattab2020colbert.md). SIGIR 2020.

**Qué es.** Ranking por *late interaction* (MaxSim sobre embeddings de token): más barato que un cross-encoder pleno, más expresivo que un dual-encoder de un solo vector.

**Qué NO es.** No es xRAG. No es DPR/SBERT de un vector. No es el paper de Humeau (poly-encoders; ICLR 2020, citado en el PDF original).

**ElMisio.** Alternativa de re-ranking si el cross-encoder resulta caro frente a Groq. Sigue siendo **selección de chunks**, no compresión intra-chunk.

**Prototipo.** Mismo puerto `Reranker`; sin adapter ColBERT.

*(Complemento ya citado en el PDF: `humeau2020poly`, ICLR 2020, [OpenReview HkfPSh05K7](https://openreview.net/forum?id=HkfPSh05K7). Es arquitectura de retrieval/poly-encoders, no xRAG. Sin ficha.)*

---

## 12. `jeong2024adaptive` — Adaptive-RAG

**Ficha:** [`jeong2024adaptive.md`](../../Anteproyecto/documentacion/jeong2024adaptive.md). NAACL 2024.

**Qué es.** *Routing* por complejidad de la pregunta: sin retrieval / RAG de un paso / RAG iterativo. Ahorra tokens **no recuperando** en consultas simples.

**Qué NO es.** No es un compresor de prompt. No es Self-RAG (aquel entrena tokens de crítica; Adaptive-RAG clasifica complejidad).

**ElMisio.** Preguntas tipo “horario de atención” vs multi-documento (“cómo se relaciona trámite A con B”). Ahorro selectivo alineado al objetivo general, pero cambia S4 (`RetrievalRouter`), no S5. C3 debe decidir si el experimento compara **compresores sobre el mismo CandidateSet** (requisito C6) o también políticas de retrieval (rompe la igualdad de candidatos).

**Prototipo.** Puerto `RetrievalRouter`; YAML baseline usa `router: identity`.

**Cercano (no cuenta como 13.º del núcleo, sí para C3):** Self-RAG [`asai2024selfrag.md`](../../Anteproyecto/documentacion/asai2024selfrag.md) (ICLR 2024) — recuperar solo cuando hace falta; exige fine-tuning, matiz fuerte con Groq congelado.

---

## Evaluación asociada (no son reducción; S7)

Hace falta para auditar que comprimir no destruya requisitos legales.

| Key | Rol | Ficha |
|-----|-----|-------|
| `es2024ragas` | Faithfulness, relevancia de respuesta y de contexto, *reference-free*. EACL 2024 *System Demonstrations*. | **Sin ficha** (hueco). Citado en el PDF original. Adapter: `adapters/ragas/observer.py` (gancho vacío). |
| `saadfalcon2024ares` | Jueces LM + PPI; context / faithfulness / answer relevance. NAACL 2024. | [`saadfalcon2024ares.md`](../../Anteproyecto/documentacion/saadfalcon2024ares.md) |
| `ru2024ragchecker` | Diagnóstico fine-grained (similar a RAGAS). | [`ru2024ragchecker.md`](../../Anteproyecto/documentacion/ru2024ragchecker.md) |
| `zhang2020bertscore` | Métrica semántica complementaria. | [`zhang2020bertscore.md`](../../Anteproyecto/documentacion/zhang2020bertscore.md) |
| `likert1932technique` | Escala 1–5 de testers (ya en PDF). | Sin ficha (método, no NLP) |

---

## Keys cubiertas en este núcleo (con o sin ficha)

`jiang2023llmlingua`, `jiang2024longllmlingua`, `pan2024llmlingua2`, `li2023selective`, `xu2024recomp`, `lewis2020bart`, `sarthi2024raptor`, `cheng2024xrag`, `ge2024icae`, `nogueira2019passage`, `khattab2020colbert`, `jeong2024adaptive`.

## Huecos: citados en el PDF original (`Versiones/Original/main.tex`) **sin ficha** en `documentacion/`

Eje reducción / RAG / eval (prioridad para fichas futuras, **no inventadas aquí**):

| Key en el PDF | Uso en el texto original | Nota |
|---------------|--------------------------|------|
| `jiang2023llmlingua` | Intro + bullet Semantic Pruning | Paper verificado; ficha ausente; **desajuste** de uso (es prompt compression, no coseno) |
| `xu2024recomp` | Bullet Summarization | Paper verificado; ficha ausente |
| `cheng2024xrag` | Intro (familia de estrategias) | Paper verificado; ficha ausente; **mal etiquetado** en § estrategias |
| `humeau2020poly` | Bullet titulado XRAG | Paper verificado (ICLR 2020); ficha ausente |
| `jiang2024longrag` | Bullet LongRAG | Preprint arXiv:2406.15319; ficha ausente; no confundir con LongLLMLingua |
| `es2024ragas` | § métricas y herramientas | EACL 2024 demo; ficha ausente |
| `lewis2020retrieval` | Definición RAG | Fundacional; ficha ausente |
| `gao2023ragsurvey` | Chunking | Preprint survey; ficha ausente |
| `liu2024lost` | Ventana de contexto | TACL 2024; ficha ausente (hay similar `xiao2023efficient`) |
| `vaswani2017attention` | Transformer | Sin ficha (hay similar `brown2020language`) |
| `sennrich2016neural` | BPE / 45 k tokens | Sin ficha (hay similar `kudo2018sentencepiece`) |
| `chowdhery2022palm` | Escala / atención | Sin ficha (hay similar `touvron2023llama`) |
| `johnson2019billion` | FAISS | Sin ficha (hay similar `malkov2018efficient`) |
| `chase2022langchain` | Software | No es paper; no requiere ficha ACL |
| `likert1932technique` | Eval cualitativa | Método 1932; no requiere ficha NLP |

`press2021train`, `goyal2020unified`, `asai2023learning`, `liu2023chunking`, `long2023longrag` aparecen en `TRABAJOS_SIMILARES.md` como “ya en el proyecto”; **no** están citadas en el `main.tex` original del PDF. No se tratan como huecos del PDF.

Detalle de confianza: [`checklist-verificacion.md`](checklist-verificacion.md).
