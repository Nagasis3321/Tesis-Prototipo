# li2023selective — Selective Context (compresión por autoinformación)

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `li2023selective` |
| **Título completo** | Compressing Context to Enhance Inference Efficiency of Large Language Models |
| **Autores** | Yucheng Li, Bo Dong, Frank Guerin, Chenghua Lin |
| **Año** | 2023 |
| **Venue** | EMNLP 2023 (Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing), Singapore |
| **Páginas** | 6342–6353 |
| **DOI** | [10.18653/v1/2023.emnlp-main.391](https://doi.org/10.18653/v1/2023.emnlp-main.391) |
| **URL oficial (ACL Anthology)** | https://aclanthology.org/2023.emnlp-main.391/ |
| **PDF** | https://aclanthology.org/2023.emnlp-main.391.pdf |
| **Nombre del método** | **Selective Context** (a menudo referido así en la literatura de prompt compression) |
| **Código** | Buscar repositorio asociado por los autores / “Selective Context” EMNLP 2023 (verificar enlace desde la página ACL o el PDF). |

### Checklist de verificación

1. Abrir ACL Anthology `2023.emnlp-main.391` y confirmar el título *Compressing Context to Enhance Inference Efficiency of Large Language Models*.
2. Verificar autores (Li, Dong, Guerin, Lin), EMNLP 2023, páginas 6342–6353.
3. Contrastar DOI `10.18653/v1/2023.emnlp-main.391`.
4. En el PDF, localizar la definición operativa de filtrado por **self-information** / unidades léxicas poco informativas.
5. Comparar con `jiang2023llmlingua` (ya en el proyecto): ambos comprimen prompts, pero con enfoques distintos; no tratarlos como el mismo paper.

**Estado de verificación:** Paper de conferencia peer-reviewed (EMNLP 2023).

---

## 2. Qué es (definición precisa)

**Selective Context** es un método de **compresión de contexto** para LLMs que estima la **informatividad** de unidades léxicas (p. ej. palabras o frases) mediante medidas basadas en **autoinformación** (derivadas de probabilidades de un modelo de lenguaje) y **elimina** las unidades menos informativas, preservando las más informativas. El objetivo es reducir la longitud del prompt manteniendo, en lo posible, el desempeño en tareas de comprensión/generación con contexto largo.

**Qué NO es:**

- No es summarization abstractiva (no reescribe con un modelo generativo “en otras palabras”; **borra** contenido poco informativo).
- No es Semantic Pruning por similitud coseno con la query (SBERT): Selective Context se basa en **informatividad intrínseca** (y variantes), no solo en cercanía semántica a la pregunta.
- No es LLMLingua / LongLLMLingua (aunque compite en el mismo problema de prompt compression).
- No es xRAG (no proyecta documentos a un token de embedding especial en el espacio del LLM).
- No entrena al LLM generador principal: es una etapa de preprocesado del contexto.

---

## 3. Conceptos previos necesarios

| Concepto | Definición |
|----------|------------|
| **Prompt / contexto** | Texto adicional (documentos RAG, historial, instrucciones) que consume tokens de la ventana. |
| **Prompt compression** | Técnicas que acortan el prompt preservando utilidad para el LLM. |
| **Autoinformación (self-information)** | Para un evento \(x\) con probabilidad \(P(x)\): \( I(x) = -\log P(x) \). Eventos raros → alta autoinformación. |
| **Modelo de lenguaje auxiliar** | LM más pequeño/barato que estima \(P\) de tokens/unidades para decidir qué borrar. |
| **Unidad léxica** | Granularidad de borrado: token, palabra, frase o span; el paper opera a nivel de unidades lingüísticas informativas. |
| **Redundancia contextual** | Mucho texto burocrático es predecible (“en el marco de…”, repeticiones); aporta pocos bits nuevos. |
| **Trade-off compresión–calidad** | Ratio de tokens eliminados vs caída en exactitud / fidelidad. |
| **Inference efficiency** | Menos tokens → menos latencia y menos costo en APIs; también menos cómputo de atención. |
| **Extractive vs abstractive compression** | Extractiva: subset del texto original. Abstractiva: texto nuevo. Selective Context es esencialmente **extractiva por eliminación**. |
| **RAGAS Faithfulness** | Tras comprimir, hay que verificar que la respuesta siga anclada al contexto (riesgo de borrar cláusulas normativas críticas). |

Esquema de ranking por informatividad (idea):

\[
I(u) = -\log P_{\mathrm{LM}}(u \mid \mathrm{contexto\ local})
\]

Se retienen las unidades \(u\) con mayor \(I(u)\) hasta alcanzar un presupuesto de tokens \(B\).

---

## 4. Explicación detallada del trabajo

### Idea central

Los LLMs pagan por cada token de contexto, pero no todos los tokens aportan la misma información. Li et al. proponen estimar qué partes del contexto son **poco informativas** (alta predictibilidad / baja autoinformación según un LM) y **filtrarlas** antes de la inferencia, acelerando y abaratando el uso del modelo sin reentrenarlo.

### Cómo funciona (visión de ingeniería)

1. Partir el contexto en unidades (p. ej. frases/spans).
2. Usar un LM para estimar informatividad (self-information) de cada unidad.
3. Ordenar unidades y **podar** las de menor score hasta cumplir un ratio de compresión o un máximo de tokens.
4. Enviar el contexto comprimido al LLM de inferencia (el “modelo grande”).

### Aportes principales

- Método interpretable: se puede inspeccionar *qué* se borró (útil en dominio legal/administrativo).
- Enfoque alineado a **eficiencia de inferencia**, no solo a calidad NLP abstracta.
- Posicionamiento claro en el mapa de compresión de contexto contemporáneo a LLMLingua.

### Experimentos típicos

- Tareas con contextos largos (QA, summarization, etc., según el paper).
- Curvas de **ratio de compresión** vs métricas de tarea.
- Comparación con baselines de truncado ingenuo o resumen.
- Medición de speedups / reducción de tokens.

### Relación con reducción de tokens / RAG

Es una de las citas **más alineadas** al objetivo del TFC. En un pipeline RAG:

1. Retrieve chunks (DPR/SBERT + FAISS).
2. (Opcional) re-rank.
3. **Selective Context** sobre el texto recuperado → menos tokens al API.
4. Generar respuesta.
5. Evaluar con RAGAS + costo.

Comparado con Summarization del AnteProyecto: Selective Context tiende a **conservar wording original** de cláusulas (deseable en trámites), mientras el resumen puede parafrasear y arriesgar distorsión. Comparado con Semantic Pruning: pruning mira la query; Selective Context mira informatividad (pueden combinarse).

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

- **Sección 5.4** — *Estrategias de Reducción* (nuevo bullet o ampliación junto a Summarization / Pruning / LLMLingua).
- **Sección 1.1 / Objetivos específicos** — relevamiento de técnicas de optimización de contexto.
- **Sección 6** — módulo de compresión en el prototipo experimental.
- Mencionar en **5.5** al discutir overhead: la compresión reduce \(C_{\mathrm{prompt}}\) en el modelo financiero.

**Idea del texto actual que complementa:** la lista de estrategias (Summarization, Semantic Pruning, xRAG, LongRAG) y la cita ya existente a `jiang2023llmlingua`. Selective Context **amplía el relevamiento** con un método EMNLP 2023 peer-reviewed de poda por autoinformación.

**Texto sugerido:**

> Además de la poda semántica por similitud y de la compresión basada en LLMLingua \cite{jiang2023llmlingua}, la literatura reciente incorpora esquemas de filtrado por informatividad. En particular, Selective Context \cite{li2023selective} elimina unidades léxicas de baja autoinformación para reducir la longitud del contexto preservando, en la medida de lo posible, el desempeño del LLM. Esta técnica es candidata natural a integrarse de forma modular en el prototipo de ElMisio, dado que opera como preprocesado extractivo previo a la llamada a la API.

**Complementa a:**

| Key | Por qué |
|-----|---------|
| `jiang2023llmlingua` | Misma familia de problema (prompt compression). |
| `jiang2024longllmlingua` | Extensión a contextos largos *question-aware*. |
| `xu2024recomp` | Otra línea de compresión/condensación para RAG. |
| `liu2024lost` | Motivación: contextos largos/ruidosos degradan al LLM. |

---

## 6. Función que cumple

- Fundamentar una **estrategia concreta de reducción de tokens** (núcleo del TFC).
- Contrastar **poda por autoinformación** vs poda semántica vs resumen abstractivo.
- Justificar un módulo experimental medible (ratio de compresión, latencia, RAGAS, costo).
- Reforzar el objetivo específico de relevamiento técnico.
- Argumentar a favor de métodos **extractivos** en dominio normativo (menos paráfrasis).
- Alimentar la discusión de overhead financiero (5.5).

---

## 7. Relación con ElMisio y el objetivo de reducción de tokens

Los PDFs institucionales tienen mucha **redundancia formulaica** y también **cláusulas críticas** (plazos, excepciones, aranceles). Selective Context es atractivo porque:

- Puede recortar conectores y repeticiones que inflan los ~tokens del prompt.
- Mantiene fragmentos textuales originales (mejor trazabilidad hacia el PDF).

Protocolo sugerido en el prototipo:

1. Fijar presupuestos \(B \in \{25\%, 50\%, 75\%\}\) de tokens respecto al baseline RAG.
2. Aplicar Selective Context solo al contexto recuperado (no a la pregunta del ciudadano).
3. Medir: tokens enviados, costo estimado API, Context Recall/Precision, Faithfulness, Answer Similarity.
4. Revisar cualitativamente si se borraron requisitos legales (riesgo de seguridad ciudadana).

Si el LM auxiliar está en inglés, validar comportamiento en español; puede requerirse un LM multilingüe para estimar \(P\).

---

## 8. Matices, riesgos y decisión

### Malentendidos a evitar

- Tratarlo como sinónimo de LLMLingua.
- Asumir que “menos tokens ⇒ igual calidad” en trámites: una negación (“no corresponde…”) puede ser crítica y a la vez “poco frecuente” o sensible al estimador.
- Aplicarlo al corpus completo offline sin retrieval: el TFC opera sobre el **contexto de la consulta**.
- Olvidar el costo del LM auxiliar: debe ser menor que el ahorro en el LLM API para que el overhead cierre (sección 5.5).

### Decisión sugerida

**Incluir** (alta prioridad en 5.4 y en el diseño experimental).

**Confianza:** Alto.
