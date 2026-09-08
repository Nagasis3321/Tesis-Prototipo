# Herramientas de testeo (inventario)

Inventario para S7. No es protocolo. URLs verificadas en agosto 2026.

**Groq caja negra** (el sistema bajo prueba): S6 llama a Groq/Llama y
solo vemos texto + `tokens_in` / `tokens_out` / `latency_ms`. No hay
logits, embeddings del generador ni fine-tune. Eso **no impide** evaluar
la tripleta (pregunta, contextos, respuesta). Impide herramientas que
exigen acceso interno al modelo generador (p. ej. xRAG). Distinguir
siempre: *Groq como S6* vs *Groq como juez de S7*.

**Estado en el prototipo:** nadie llena `AutomatedScores`. ARES no está
integrado. RAGAS tiene un observer vacío.

---

## 1. RAGAS (`es2024ragas`)

| Campo | Valor |
|-------|-------|
| Qué es | Suite de métricas RAG con LLM-as-judge (y embeddings). Paper: evaluación *reference-free* en varias dimensiones. |
| Qué mide (anteproyecto) | **Faithfulness**, **Answer Relevancy** (docs actuales: *Response Relevancy*), **Context Precision**. |
| Input | Ver tabla de métricas. |
| Gold | No obligatorio para Faithfulness ni Answer Relevancy. Context Precision *canónica* pide `reference`; hay variante sin gold que usa la respuesta. |
| Costo | Varias llamadas al juez + embeddings por ítem. Contabilizar en \(\Delta C\) de *evaluación*, no mezclar con S5/S6. |
| Groq caja negra | **Sí para evaluar S6:** solo necesita outputs. **Sí como juez:** docs oficiales listan `provider="groq"` en `llm_factory`. Calidad del juez Groq vs GPT-4o-mini = decisión C5. |
| Integrado | **No.** `RagasObserver` reserva el gancho y deja scores en `None`. `AutomatedScores.ragas` nace `pending`. |

### Métricas del anteproyecto

| Métrica | Pregunta que responde | Input mínimo | Gold | Rango típico |
|---------|----------------------|--------------|------|--------------|
| **Faithfulness** | ¿Cada claim de la respuesta se sostiene en el contexto inyectado? | `user_input`, `response`, `retrieved_contexts` | No | 0–1 (claims soportados / claims totales) |
| **Answer / Response Relevancy** | ¿La respuesta atiende la pregunta? (no si es factual) | `user_input`, `response` | No | ~0–1 (coseno query vs preguntas invertidas; el coseno puede salir de [0,1]) |
| **Context Precision** | ¿Los chunks relevantes están arriba del ranking? | `user_input`, `retrieved_contexts` + `reference` **o** `response` (variante *Utilization* / *WithoutReference*) | Depende de la variante | 0–1 |

Faithfulness alto + Relevancy baja = fiel pero inútil. Relevancy alta +
Faithfulness baja = suena bien y alucina. Eso es exactamente el riesgo
de comprimir de más en ElMisio.

Context Precision en este TFC mide el **contexto que sobrevivió a S5**,
no solo el retriever S4: las 3 técnicas parten del mismo `CandidateSet`
(cuando C6 esté cableado) y S5 puede reordenar, podar o resumir.

### URLs oficiales (verificadas)

- Docs: <https://docs.ragas.io>
- Faithfulness: <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/>
- Response Relevancy: <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/answer_relevance/>
- Context Precision: <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/>
- Adapters (incluye Groq): <https://docs.ragas.io/en/stable/howtos/llm-adapters/>
- Código: <https://github.com/explodinggradients/ragas> (org actual: Vibrant Labs / `vibrantlabsai/ragas`)
- Paper EACL 2024 Demo: <https://aclanthology.org/2024.eacl-demo.16/> — DOI [10.18653/v1/2024.eacl-demo.16](https://doi.org/10.18653/v1/2024.eacl-demo.16)

---

## 2. ARES (`saadfalcon2024ares`)

| Campo | Valor |
|-------|-------|
| Qué es | Framework NAACL 2024 (Stanford) para estimar **context relevance**, **answer faithfulness** y **answer relevance** con jueces LM livianos + **Prediction-Powered Inference (PPI)**. |
| Qué mide | Las mismas tres dimensiones clásicas de calidad RAG, con intervalos más defendibles que “promediar al juez”. |
| Input | Corpus + queries; generación sintética de entrenamiento; **pocos cientos de labels humanas** para PPI; checkpoints del clasificador (DeBERTa por defecto). No es `evaluate(pregunta, contexto, respuesta)` de una línea. |
| Gold | Sí, en muestra: etiquetas humanas (y/o `gold_label_path` en la config PPI). El paper insiste en reducir anotación, no en eliminarla. |
| Costo | Alto de *setup* (síntesis + fine-tune). Inferencia del juez liviana. Overhead de evaluación hay que declararlo (§5.5). |
| Groq caja negra | No necesita logits de Groq. **Tampoco “corre contra Groq” out of the box.** El camino oficial es `pip install ares-ai` + DeBERTa / config PPI, no el cliente Groq. |
| Integrado | **No.** Solo el placeholder en `AutomatedScores.pending()`. No inventar que ARES está enchufado. |

ARES **complementa** RAGAS; no lo reemplaza. En ElMisio sirve si C5
acepta el costo de labels + GPU de entrenamiento. Si no, queda como
marco teórico y la tabla empírica se sostiene con RAGAS + Likert +
overhead.

### URLs oficiales (verificadas)

- Paper NAACL 2024: <https://aclanthology.org/2024.naacl-long.20/> — DOI [10.18653/v1/2024.naacl-long.20](https://doi.org/10.18653/v1/2024.naacl-long.20)
- arXiv: <https://arxiv.org/abs/2311.09476>
- Código: <https://github.com/stanford-futuredata/ARES>
- Docs del artefacto: <https://ares-ai.vercel.app/> (starter: <https://ares-ai.vercel.app/rag_eval.html>)
- Ficha local: `Bibliografia/Anteproyecto/documentacion/saadfalcon2024ares.md`

---

## 3. BERTScore (`zhang2020bertscore`)

| Campo | Valor |
|-------|-------|
| Qué es | Métrica de **generación** (ICLR 2020): similitud coseno de embeddings contextuales hipótesis ↔ referencia. Precision / Recall / F1 a nivel token. |
| Qué mide | Parecido semántico a una respuesta gold. Robusto a paráfrasis; **ciego al contexto RAG**. |
| Input | `answer` (hipótesis) + **`gold_answer`** (referencia). No usa chunks. |
| Gold | **Obligatorio.** Sin gold no hay BERTScore. |
| Costo | Local (CPU/GPU). Sin tokens de API. Hay que bajar un encoder; en español, modelo multilingüe (declarar cuál). |
| Groq caja negra | Irrelevante. No llama a Groq. Evalúa el texto que Groq ya produjo. |
| Integrado | **No.** V20 lo cita; `AutomatedScores` no tiene rama `bertscore` (iría en `extras` si C5 lo adopta). |

Trampa en trámites: “30 días” vs “60 días” puede seguir con F1 alto y
ser un error operacional. Por eso se triangula con Faithfulness y con
Likert, nunca solo.

### URLs oficiales (verificadas)

- OpenReview ICLR 2020: <https://openreview.net/forum?id=SkeHuCVFDr>
- arXiv: <https://arxiv.org/abs/1904.09675>
- Código: <https://github.com/Tiiiger/bert_score>
- PyPI: <https://pypi.org/project/bert-score/>
- Ficha local: `Bibliografia/Anteproyecto/documentacion/zhang2020bertscore.md`

---

## 4. RAGChecker (`ru2024ragchecker`)

| Campo | Valor |
|-------|-------|
| Qué es | Framework **diagnóstico fine-grained** (Amazon Science, NeurIPS 2024 D&B). Descompone respuesta y gold en *claims* y cruza cuatro direcciones (respuesta↔gold, chunks↔gold, chunks↔respuesta). |
| Qué mide | Overall (precision / recall / F1 de claims); retriever (claim recall, context precision); generador (faithfulness, hallucination, context utilization, noise sensitivity, self-knowledge). Sirve para **atribuir** si S5 rompió evidencia o S6 inventó. |
| Input oficial | JSON con `query_id`, `query`, **`gt_answer`**, `response`; `retrieved_context` opcional pero necesario para métricas de retrieval. |
| Gold | **Obligatorio** (`gt_answer`). El README del repo: “The only required annotation for each query is the ground truth answer”. |
| Costo | Alto: extractor + checker LLM (ejemplos oficiales: Llama 3 70B en AWS Bedrock). Varias pasadas por ítem. |
| Groq caja negra | Evalúa outputs; no necesita internos de Groq. El camino **oficial** es Bedrock, no Groq. Un juez Groq sería experimento de C5, no algo documentado como first-class. |
| Integrado | **No.** |

### URLs oficiales (verificadas)

- Código: <https://github.com/amazon-science/RAGChecker>
- Tutorial: <https://github.com/amazon-science/RAGChecker/blob/main/tutorial/ragchecker_tutorial_en.md>
- arXiv: <https://arxiv.org/abs/2408.08067>
- Ficha local: `Bibliografia/Anteproyecto/documentacion/ru2024ragchecker.md`

---

## 5. Likert ciego + ranking (anteproyecto fase 4)

| Campo | Valor |
|-------|-------|
| Qué es | Evaluación humana. Escala Likert 1–5 (y/o selección forzada / ranking entre hasta 3 fichas). Protocolo **blind A/B** del anteproyecto. |
| Qué mide | Juicio de testers (fidelidad a la KB, utilidad del trámite, fluidez). No sustituye métricas automáticas; las calibra. |
| Input | Ficha **sin** `technique_id`. El prototipo ya lo hace: `to_display_dict(..., reveal_technique=False)`. `user_rating` queda `null` hasta votar (`LIKERT_MIN=1`, `LIKERT_MAX=5`). |
| Gold | No. Sí hace falta perfil de evaluadores (dominio misionero, capacidad de contrastar con la KB). |
| Costo | Tiempo humano. Cero tokens de juez. Sesgo de orden: hay que randomizar `order`. |
| Groq caja negra | Irrelevante. |
| Integrado | **Parcial.** El DTO y la validación Likert existen. No hay persistencia del voto ni de un ranking forzado entre las 3 tarjetas. |

El `technique_id` **sí** vive en `UserFacingTrial` para el análisis
posterior. Revelarlo al tester **antes** de votar invalida el ciego.

---

## 6. Overhead del anteproyecto (no es una lib; es auditoría)

El prototipo ya *calcula* parte de esto en `RunMetrics` /
`ReducedContext` y **no lo copia** a `UserFacingTrial`:

| Indicador | Dónde nace hoy | ¿Llega a la ficha? |
|-----------|----------------|--------------------|
| `tokens_in` / `tokens_out` (S6) | `LlmResult` | Sí |
| `latency_ms` (S6) | `LlmResult.latency_ms` | Sí (es \(T_{inf}\), no el total) |
| `tokens_pre_reduce` / `tokens_post_reduce` / `ratio` | `ReducedContext` → `RunMetrics` | **No** |
| `t_comp_ms` / `t_inf_ms` | `PipelineContext.to_run_record()` | **No** |
| \(\Delta C = C_0 - C_{comp}\) | No existe | No (hace falta tarifa oficial + tokens + costo de jueces) |
| `model` / `provider` | `LlmResult` | **No** |

Sin esos campos no hay tabla “% compresión vs calidad”. Ver
[`datos-por-corrida.md`](datos-por-corrida.md).

---

## 7. Lo que *no* es herramienta de scoring (evitar confusión)

`AutomatedScores.adaptive_retrieval` cita Self-RAG (Asai 2024) y
Adaptive-RAG (Jeong 2024). Son **políticas de cuándo recuperar**, no
un scorer de la respuesta. El placeholder existe; no hay motor. C5 no
debería tratarlo como cuarta métrica automática salvo que se implemente
un experimento aparte de routing (`retrieval_route`: `none` / `once` /
`iterative`).

---

## Matriz rápida (decisión de oleada)

| Herramienta | Gold | Mira contexto | Corre con Groq-S6 caja negra | Setup | Encaja “llenar pending” |
|-------------|------|---------------|------------------------------|-------|-------------------------|
| RAGAS (3 métricas) | No (Precision: variante) | Sí | Sí (outputs); juez Groq documentado | Medio | Sí: rama `ragas` |
| ARES | Muestra humana + PPI | Sí | Sí outputs; **no** hay adapter | Alto | No hoy; no fingir integración |
| BERTScore | Sí | No | Sí (texto ya generado) | Bajo | `extras.bertscore` |
| RAGChecker | Sí | Sí (si hay chunks) | Sí outputs; juez oficial Bedrock | Alto | `extras.ragchecker` |
| Likert ciego | No | El tester puede ver contexto en la ficha | N/A | Humano | Rama `user_rating` |

Recomendación de inventario (no de protocolo): **mínimo viable empírico
= RAGAS + overhead persistido + Likert ciego**. BERTScore si hay gold.
RAGChecker si hay gold *y* presupuesto de juez grande. ARES si C5
justifica labels + entrenamiento; si no, queda cita de marco.
