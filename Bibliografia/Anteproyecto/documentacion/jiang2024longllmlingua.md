# jiang2024longllmlingua — LongLLMLingua

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `jiang2024longllmlingua` |
| **Título completo** | LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression |
| **Autores** | Huiqiang Jiang, Qianhui Wu, Xufang Luo, Dongsheng Li, Chin-Yew Lin, Yuqing Yang, Lili Qiu |
| **Año** | 2024 |
| **Venue** | ACL 2024 (Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics, Volume 1: Long Papers), Bangkok, Thailand |
| **Páginas** | 1658–1677 |
| **DOI** | [10.18653/v1/2024.acl-long.91](https://doi.org/10.18653/v1/2024.acl-long.91) |
| **URL oficial (ACL Anthology)** | https://aclanthology.org/2024.acl-long.91/ |
| **PDF** | https://aclanthology.org/2024.acl-long.91.pdf |
| **arXiv** | [2310.06839](https://arxiv.org/abs/2310.06839) |
| **Relación con** | Extiende / especializa la línea **LLMLingua** (`jiang2023llmlingua`, ya citada en el proyecto) |
| **Código** | Ecosistema LLMLingua / Microsoft (verificar repo oficial LLMLingua y módulos LongLLMLingua en la documentación vigente) |

### Checklist de verificación

1. Abrir ACL Anthology `2024.acl-long.91` y confirmar título con el prefijo **LongLLMLingua**.
2. Verificar venue ACL 2024 Long Papers, páginas 1658–1677, DOI `10.18653/v1/2024.acl-long.91`.
3. Abrir arXiv `2310.06839` y contrastar título/autores con la versión de conferencia.
4. Confirmar que **no** es el mismo paper que LLMLingua 2023 (`jiang2023llmlingua`) ni LLMLingua-2 (`pan2024llmlingua2`).
5. En el PDF, identificar aportes específicos a **long context**: compresión *question-aware*, reordenamiento/document reordering, etc.

**Estado de verificación:** Paper de conferencia peer-reviewed (ACL 2024). Preprint arXiv disponible; citar ACL + DOI en el AnteProyecto.

---

## 2. Qué es (definición precisa)

**LongLLMLingua** es un marco de **compresión de prompts para escenarios de contexto largo** que extiende la idea de LLMLingua. Incorpora mecanismos **conscientes de la pregunta** (*question-aware*) y estrategias de **reordenamiento / distribución de información** para que, tras comprimir, el LLM no solo reciba menos tokens sino que además **aproveche mejor** el contenido restante (mitigando efectos de contextos largos y ruido). Busca a la vez **acelerar** (menos tokens) y **mejorar** calidad en tareas long-context.

**Qué NO es:**

- No es LongRAG (`jiang2024longrag` en el proyecto): LongRAG apunta a arquitecturas/retrieval para documentos largos; LongLLMLingua es **compresión de prompt**.
- No sustituye al retriever: comprime el texto que ya está (o será) en el prompt.
- No es Selective Context (`li2023selective`): comparten objetivo, difieren en algoritmo (LLMLingua usa budgets/perplexity de LM de compresión y diseño question-aware específico).
- No es xRAG (`cheng2024xrag`): no colapsa un documento a un único token de embedding en el espacio del modelo.
- No elimina la necesidad de evaluar faithfulness: comprimir puede borrar restricciones legales.

---

## 3. Conceptos previos necesarios

| Concepto | Definición |
|----------|------------|
| **LLMLingua (base)** | Método de prompt compression que usa un LM pequeño para asignar importancia a tokens y eliminar los menos útiles bajo un presupuesto (`jiang2023llmlingua`). |
| **Long-context scenario** | Entradas donde instrucciones + demos + documentos recuperados superan con holgura miles de tokens (caso ElMisio al acumular chunks). |
| **Question-aware compression** | La decisión de qué conservar depende de la **consulta**; no solo de la perplexity genérica del documento. |
| **Perplexidad / importancia de token** | Tokens “sorprendentes” o alineados a la pregunta se preservan; tokens predecibles/redundantes se podan. |
| **Document reordering** | Reordenar bloques del prompt para mejorar uso de la evidencia (relacionado con hallazgos tipo *lost in the middle*). |
| **Budget de tokens** | Límite \(B\) post-compresión; parámetro experimental clave del TFC. |
| **Latency vs cost** | Menos tokens ⇒ menos tiempo de prefilling y menor factura API. |
| **Lost in the middle** | `liu2024lost`: LLMs atienden mal evidencia en el centro de contextos largos; comprimir/reordenar puede ayudar. |
| **RAG + compression stack** | Retrieve → (rerank) → compress (LongLLMLingua) → LLM API. |
| **Faithfulness / hallucination** | Riesgo de que el modelo invente requisitos si se borró la evidencia; medir con RAGAS. |

Pipeline conceptual:

\[
\mathrm{Prompt}_{\mathrm{out}} = \mathrm{Compress}_{Q}\big(\mathrm{Reorder}(\mathrm{Docs}),\, q;\, B\big)
\]

donde \(Q\) indica dependencia de la pregunta \(q\) y \(B\) el presupuesto.

---

## 4. Explicación detallada del trabajo

### Idea central

LLMLingua ya comprimía prompts, pero los escenarios **muy largos** (multi-documento, RAG, demos largos) exponen problemas adicionales: ruido, ubicación de la evidencia, y degradación. LongLLMLingua adapta la compresión a ese régimen, con sensibilidad a la pregunta y mecanismos para que la información crítica sobreviva y esté mejor posicionada para el LLM.

### Cómo funciona (lectura pedagógica para el AnteProyecto)

1. Partir de un prompt largo (instrucciones + documentos recuperados + pregunta).
2. Estimar importancia de segmentos/tokens con un LM de compresión, **condicionando a la pregunta**.
3. Aplicar eliminación iterativa o por presupuestos hasta ~\(B\) tokens.
4. Opcionalmente **reordenar** documentos/bloques para favorecer el aprovechamiento por el LLM.
5. Ejecutar el LLM objetivo sobre el prompt comprimido; medir calidad y aceleración.

### Aportes principales

- Especialización explícita a **long context** (nombre y diseño).
- Mejora conjunta de **eficiencia y efectividad** en benchmarks long-context (según resultados del paper).
- Continuidad de la línea Microsoft/LLMLingua, con software reutilizable en prototipos.

### Experimentos típicos

- Datasets de long-context QA / multi-documento.
- Comparación vs truncado, vs LLMLingua original, vs otros compresores.
- Curvas tokens vs exactitud; speedup de inferencia.
- Ablations question-aware / reordering.

### Relación con reducción de tokens / RAG

Es probablemente la cita **más directa** para el caso ElMisio cuando el contexto recuperado es largo:

- Base de conocimiento ~45k tokens; por consulta se inyectan varios chunks → prompt largo.
- LongLLMLingua ataca exactamente: **acelerar y mejorar** LLMs vía compresión en ese régimen.
- Encaja con la problemática (1.1): costo de tokens en API.
- Encaja con 5.4 y con la comparación experimental frente a Summarization, Semantic Pruning, Selective Context, RECOMP, xRAG.

Diferencia práctica vs Summarization: LongLLMLingua es compresión guiada por LM de importancia (extractiva a nivel token/span), no un resumen narrativo libre.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

- **Sección 5.4** — *Estrategias de Reducción y Optimización del Contexto* (junto a `jiang2023llmlingua`, extendiendo el párrafo).
- **Sección 1** — Problemática de costo/latencia en contextos RAG largos.
- **Sección 5.2** — puente con *context window* y costo de contextos extensos.
- **Sección 5.5** — overhead financiero: menos tokens de entrada.
- **Sección 6** — herramienta/módulo del prototipo (LLMLingua stack).
- Relacionar con **LongRAG** solo por contraste (no confundir nombres).

**Idea del texto actual que complementa:** ya se cita LLMLingua (`jiang2023llmlingua`) y LongRAG; falta la pieza ACL 2024 que especializa la compresión a long context *question-aware*, muy pertinente al volumen de PDFs.

**Texto sugerido:**

> Sobre la línea de compresión de prompts iniciada por LLMLingua \cite{jiang2023llmlingua}, LongLLMLingua \cite{jiang2024longllmlingua} aborda de manera específica escenarios de contexto largo mediante compresión *question-aware* y mecanismos de reordenamiento que buscan preservar la evidencia relevante con menos tokens. En el caso de ElMisio, donde la recuperación RAG puede concatenar múltiples fragmentos de trámites, esta técnica constituye una estrategia central a evaluar frente a summarization, poda semántica y enfoques alternativos de compresión \cite{li2023selective,xu2024recomp,cheng2024xrag}, midiendo simultáneamente calidad (RAGAS) y overhead financiero.

**Complementa a:**

| Key | Por qué |
|-----|---------|
| `jiang2023llmlingua` | Antecesor directo; LongLLMLingua es la extensión long-context. |
| `liu2024lost` | Motivación de degradación en contextos largos. |
| `jiang2024longrag` | Nombre parecido, problema distinto (no mezclar). |
| `li2023selective` | Baseline/alternativa de compresión extractiva. |
| `xu2024recomp` / `cheng2024xrag` | Otras estrategias del mapa comparativo. |
| `es2024ragas` | Evaluación post-compresión. |

---

## 6. Función que cumple

- Fundamentar la **estrategia estrella de compresión** para contextos RAG largos.
- Extender con rigor la cita ya presente de LLMLingua.
- Justificar experimentos de **presupuesto de tokens** vs calidad/costo.
- Contrastar con LongRAG (más contexto) vs comprimir (menos tokens).
- Relacionar con *lost in the middle* vía reordenamiento/compresión.
- Apoyar la modularidad del prototipo Python (plugin de compresión).
- Alimentar objetivos específicos de relevamiento y de selección de estrategia óptima.

---

## 7. Relación con ElMisio y el objetivo de reducción de tokens

Caso de uso típico:

1. Ciudadano pregunta por un trámite.
2. FAISS devuelve 8–15 chunks (formularios, anexos, requisitos).
3. El prompt crudo puede irse a varios miles de tokens → costo Groq/OpenAI y riesgo de ruido.
4. LongLLMLingua comprime *condicionado a la pregunta* → p. ej. 2×–5× menos tokens (ratios a fijar empíricamente).
5. Se registra: tokens_in, latency, USD estimados, métricas RAGAS, Likert humano en muestra.

Ventaja para Silicon Misiones: el prototipo documenta una política de compresión **replicable** cuando la base PDF crezca (dinámica de escalabilidad del dataset en el AnteProyecto).

Precaución de dominio: en textos legales, validar que el compresor no elimine excepciones (“salvo que…”, “no aplica a…”). El TFC debe reportar fallos, no solo promedios.

---

## 8. Matices, riesgos y decisión

### Malentendidos a evitar

- Confundir **LongLLMLingua** con **LongRAG** por el prefijo “Long”.
- Decir que deja obsoleto a `jiang2023llmlingua`: lo **extiende**; ambos se citan (base + variante long-context).
- Prometer mejora universal de calidad: depende de tarea, ratio y idioma.
- Ignorar costo del compresor: debe entrar en el modelo de overhead (5.5).
- Mezclar con xRAG mal definido en el borrador.

### Decisión sugerida

**Incluir** (prioridad máxima dentro de las referencias adicionales de compresión).

**Confianza:** Alto (ACL 2024, DOI/ACL/arXiv coherentes, alineación directa con el título del TFC y con ElMisio).
