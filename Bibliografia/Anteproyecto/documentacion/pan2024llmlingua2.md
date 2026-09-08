# pan2024llmlingua2 — LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `pan2024llmlingua2` |
| **Título** | LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression |
| **Autores** | Zhuoshi Pan, Qianhui Wu, Huiqiang Jiang, Menglin Xia, Xufang Luo, Jue Zhang, Qingwei Lin, Victor Rühle, Yuqing Yang, Chin-Yew Lin, H. Vicky Zhao, Lili Qiu, Dongmei Zhang |
| **Año** | 2024 |
| **Venue** | Findings of the Association for Computational Linguistics: ACL 2024 (Bangkok, Thailand) |
| **Páginas** | 963–981 |
| **DOI** | [10.18653/v1/2024.findings-acl.57](https://doi.org/10.18653/v1/2024.findings-acl.57) |
| **URL principal** | [https://aclanthology.org/2024.findings-acl.57/](https://aclanthology.org/2024.findings-acl.57/) |
| **Publisher** | Association for Computational Linguistics |

### Checklist de verificación (existencia y citabilidad)

1. Abrir ACL Anthology en la URL anterior y confirmar título, autores y año.
2. Verificar DOI `10.18653/v1/2024.findings-acl.57` en doi.org.
3. Confirmar que aparece en *Findings of ACL 2024* (no en el volumen Long Papers principal).
4. Cruzar con la entrada en `referencias_adicionales.bib` del AnteProyecto.
5. Opcional: buscar el PDF en Anthology (`2024.findings-acl.57.pdf`).

### Peer-reviewed vs preprint

**Peer-reviewed.** Publicación en Findings de ACL 2024 (congreso A* en PLN). No es preprint: pasó revisión por pares del ACL.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

LLMLingua-2 es un método de **compresión de prompts extractiva, task-agnostic y de baja latencia**. Entrenan un clasificador pequeño (basado en un encoder tipo BERT/XLM-RoBERTa) que, token a token (o por unidad léxica), decide si conservar o descartar cada unidad del prompt, maximizando la compresión sin destruir la información necesaria para que un LLM *downstream* responda bien.

La idea central es **destilar conocimiento** desde un LLM “maestro” (que etiqueta qué tokens son preservables) hacia un modelo pequeño y rápido que actúa en producción. El resultado es un compresor:

- **Extractivo**: no reescribe ni parafrasea; selecciona un subconjunto del texto original.
- **Task-agnostic**: no se especializa en una tarea concreta (QA, resumen, etc.); comprime el prompt de forma general.
- **Faithful** (fiel): prioriza conservar el contenido semántico original frente a generar texto nuevo.

### Qué NO es

- **No** es un sistema RAG completo (no recupera documentos).
- **No** es summarization abstractiva (no genera oraciones nuevas).
- **No** es xRAG ni proyección a embeddings de tokens (como Cheng et al.).
- **No** sustituye al retriever: actúa *después* de armar el contexto (o sobre instrucciones + contexto) para reducir tokens enviados al LLM generador.
- **No** es lo mismo que LLMLingua original (`jiang2023llmlingua`): LLMLingua-1 usa un LLM pequeño para estimar importancia *question-aware* / por perplexity; LLMLingua-2 reformula el problema como clasificación token-level destilada y más rápida.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Prompt** | Texto completo enviado al LLM: sistema + instrucción + contexto recuperado + pregunta. |
| **Token** | Unidad de segmentación del tokenizer del modelo (subpalabra, etc.). La facturación y el límite de ventana se miden en tokens. |
| **Context window** | Máximo de tokens que el modelo puede atender en una inferencia. |
| **Compresión de prompt** | Reducir la longitud del prompt preservando utilidad para la tarea. |
| **Extractivo vs abstractivo** | Extractivo = seleccionar fragmentos; abstractivo = generar texto nuevo condensado. |
| **Task-agnostic** | Independiente de la tarea final; un solo compresor sirve para muchos usos. |
| **Task-aware / question-aware** | La decisión de qué conservar depende de la pregunta o de la tarea. |
| **Destilación de datos / conocimiento** | Un modelo grande etiqueta o genera señales; un modelo pequeño las imita. |
| **Clasificación token-level** | Por cada token (o palabra), salida binaria/ordinal: keep / drop. |
| **Fidelity / faithfulness de compresión** | El texto comprimido no inventa hechos; refleja el original. |
| **Overhead de compresión** | Tiempo/costo de comprimir *antes* de llamar al LLM. Debe ser menor que el ahorro. |
| **LLMLingua (familia)** | Línea Microsoft: LLMLingua → LongLLMLingua → LLMLingua-2. |
| **Perplexity / information** | En LLMLingua-1, tokens “poco informativos” (alta predictibilidad) se podan con más facilidad. |
| **RAG** | Recuperar fragmentos y concatenarlos al prompt; sin compresión, el contexto crece rápido. |

Sin estos conceptos, la contribución de LLMLingua-2 se confunde fácilmente con “otro summarizer”.

---

## 4. Explicación detallada del trabajo

### Problema que atacan

Los prompts largos (instrucciones + demos + documentos RAG) suben costo, latencia y riesgo de degradación por contexto largo (*lost in the middle*). Comprimir con un LLM grande es caro: el overhead puede anular el beneficio. Hace falta un compresor **rápido**, **fiel** y **reutilizable**.

### Enfoque metodológico (visión pedagógica)

1. **Construcción de datos de compresión**: usan un LLM fuerte para producir etiquetas de conservación/descarte sobre prompts, generando un corpus de entrenamiento para “qué se puede sacar sin perder utilidad”.
2. **Formulación como clasificación**: el estudiante predice, para cada unidad, si debe permanecer en el prompt comprimido.
3. **Entrenamiento de un encoder pequeño**: mucho más barato en inferencia que llamar a GPT/LLaMA solo para comprimir.
4. **Compresión en producción**: se ordenan/seleccionan tokens según score de conservación hasta alcanzar un ratio objetivo (p. ej. 2×, 5×, 10×).
5. **Evaluación**: miden calidad de tareas downstream (razonamiento, comprensión, etc.) con prompts comprimidos vs originales, y reportan velocidad vs LLMLingua / LongLLMLingua.

### Por qué importa frente a LLMLingua-1 y LongLLMLingua

| Aspecto | LLMLingua / LongLLMLingua | LLMLingua-2 |
|---------|---------------------------|-------------|
| Señal de importancia | A menudo ligada a LM pequeño + pregunta | Clasificador destilado token-level |
| Acoplamiento a la query | Fuerte en LongLLMLingua (question-aware) | Task-agnostic (menos dependencia de la query) |
| Velocidad | Limitada por el LM de compresión | Orientada a baja latencia |
| Riesgo de reescritura | Menor (extractivo) | Extractivo y énfasis en fidelidad |

### Lectura crítica para tesis

LLMLingua-2 brilla cuando necesitás un **módulo plug-and-play** delante del LLM vía API (Groq, OpenAI, etc.): comprimís el bloque de contexto RAG sin fine-tunear el generador. El trade-off es que lo *task-agnostic* puede conservar menos “lo que importa para *esta* pregunta” que un método question-aware; en trámites, a veces conviene híbrido (retrieval selectivo + compresión).

### Resultados cualitativos a recordar (sin inventar números exactos del paper)

El paper reporta que el enfoque destilado mantiene calidad competitiva con ratios altos de compresión y reduce sustancialmente el tiempo de compresión respecto a variantes basadas en LLM. Para el AnteProyecto, el dato accionable es el **patrón de diseño**: compresor pequeño + extractivo + medible en latencia/costo/calidad.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **§5.4 Estrategias de reducción de tokens** — subapartado de compresión de prompts / familia LLMLingua (junto a Summarization, Semantic Pruning, xRAG, LongRAG).
2. **§6 Herramientas / Metodología** — como módulo candidato del prototipo Python (compresión post-retrieval, pre-LLM).
3. Mención breve opcional en **Problemática** o **§5.2 Token/Context Window** al justificar por qué comprimir el prompt es una vía frente a ventanas grandes caras.

### Qué complementa

Complementa `jiang2023llmlingua` (y, si se cita, `jiang2024longllmlingua`) mostrando la evolución hacia compresión **task-agnostic, fiel y eficiente**. Contrasta con `xu2024recomp` (compresión/summarization orientada a retrieval) y `cheng2024xrag` (compresión por proyección, no extractiva).

### Texto sugerido (2–4 oraciones, listo para adaptar)

```latex
En la línea de compresión de prompts, \cite{jiang2023llmlingua} introduce LLMLingua como mecanismo para reducir tokens preservando utilidad para el modelo generador.
Una extensión reciente, LLMLingua-2 \cite{pan2024llmlingua2}, reformula la compresión como clasificación extractiva \emph{task-agnostic} mediante destilación de datos, priorizando fidelidad al texto original y baja latencia de compresión.
Esta formulación es especialmente pertinente para un prototipo modular LLM+RAG vía API, donde el overhead del compresor no debe anular el ahorro de tokens en contextos institucionales extensos.
```

### Refs existentes relacionadas

`jiang2023llmlingua`, `xu2024recomp`, `cheng2024xrag`, `liu2024lost`, `lewis2020retrieval`.

---

## 6. Función que cumple

En el AnteProyecto, esta referencia cumple cuatro funciones:

1. **Anclar empíricamente** la estrategia de *prompt compression* extractiva dentro del mapa de §5.4.
2. **Justificar un módulo de implementación** liviano (encoder pequeño) compatible con LangChain + LLM black-box.
3. **Contrastar** enfoques question-aware vs task-agnostic al diseñar experimentos de reducción.
4. **Vincular costo/latencia**: no solo “menos tokens”, sino “menos tokens *sin* un compresor tan caro como el LLM objetivo”.

No es la métrica de evaluación (eso es RAGAS/ARES/BERTScore); es una **estrategia de intervención** sobre el prompt.

---

## 7. Relación con ElMisio y reducción de tokens

**ElMisio** concentra documentación de trámites de Misiones con volúmenes del orden de **~45k tokens** de corpus/contexto potencial. En un chatbot RAG ingenuo, recuperar *k* chunks legales/administrativos puede empujar el prompt hacia límites de ventana, subir costo por consulta y degradar la atención a hechos críticos (requisitos, plazos, formularios).

**Cómo entra LLMLingua-2:**

- Tras el retrieval (y eventual re-ranking), el bloque de contexto + instrucciones se pasa por el compresor extractivo.
- Se fija un ratio o un presupuesto de tokens (p. ej. caber cómodamente en la ventana del modelo Groq/OpenAI usado).
- Se mide: tokens de entrada, latencia total (compresión + generación), y calidad (RAGAS + juicio humano Likert).

**Qué problema de ElMisio alivia:** redundancia administrativa (repeticiones de “el interesado deberá…”, encabezados, tablas poco densas) que un clasificador extractivo puede podar.

**Qué no resuelve solo:** si el retrieval trae chunks *incorrectos*, comprimir fielmente el ruido no crea respuestas correctas. Por eso se combina con buen chunking/retrieval (y eventualmente CRAG/Self-RAG).

**Hipótesis operativa para la tesis:** LLMLingua-2 (o equivalente) reduce tokens de contexto ElMisio con menor overhead que comprimir con un LLM grande, manteniendo faithfulness aceptable en respuestas de trámites.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir** (prioridad alta en §5.4 y mención en §6).

### Confianza

**Alta** (venue Findings ACL 2024, DOI y Anthology verificables, alineación directa con reducción de tokens).

### Matices y riesgos

| Riesgo / matiz | Implicación para el AnteProyecto |
|----------------|----------------------------------|
| Task-agnostic ≠ óptimo por pregunta | En trámites, una query específica (“arancel de X”) puede necesitar question-aware (LongLLMLingua) o mejor retrieval. |
| Compresión extractiva extrema | Ratios muy altos pueden cortar condiciones legales esenciales (excepciones, plazos). Hay que acotar ratios en el diseño experimental. |
| Dominio español / jerga administrativa | Modelos de compresión entrenados en benchmarks en inglés pueden degradar; validar en corpus ElMisio. |
| No confundir con “solución RAG” | Citarlo como capa de compresión, no como reemplazo de Lewis et al. |
| Overhead local | Aunque sea “rápido”, hay que medirlo en el prototipo (CPU/GPU del entorno experimental). |
| Comparación justa | Baseline sin compresión; vs LLMLingua-1; vs summarization; vs pruning semántico; mismas métricas RAGAS. |

### Criterio de exclusión (cuándo bajarlo a nota al pie)

Solo si el AnteProyecto decide **no** evaluar ninguna compresión tipo LLMLingua y limitar §5.4 a summarization/pruning/xRAG/LongRAG conceptuales. Aun así, una cita de una oración como “estado del arte de prompt compression” sigue siendo útil.

### Frase de cierre para el autor del AnteProyecto

> Usar `pan2024llmlingua2` para decir: “existe compresión extractiva destilada, fiel y barata, usable como módulo del chatbot ElMisio; la mediremos en tokens, latencia y calidad frente a baselines RAG”.
