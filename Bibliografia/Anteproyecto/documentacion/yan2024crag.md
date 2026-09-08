# yan2024crag — Corrective Retrieval Augmented Generation (CRAG)

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `yan2024crag` |
| **Título** | Corrective Retrieval Augmented Generation |
| **Autores** | Shi-Qi Yan, Jia-Chen Gu, Yun Zhu, Zhen-Hua Ling |
| **Año** | 2024 |
| **Venue / estado** | **PREPRINT** — arXiv:2401.15884 (cs.CL) |
| **URL** | [https://arxiv.org/abs/2401.15884](https://arxiv.org/abs/2401.15884) |
| **PDF** | [https://arxiv.org/pdf/2401.15884](https://arxiv.org/pdf/2401.15884) |
| **DOI de revista/congreso** | No aplicar como publicación peer-reviewed definitiva hasta verificar versión acceptada |

### Checklist de verificación

1. Abrir arXiv `2401.15884` y confirmar título “Corrective Retrieval Augmented Generation”.
2. Verificar autores Yan, Gu, Zhu, Ling.
3. Revisar el **Comments** / historial de versiones en arXiv (v1, v2, …) y la fecha.
4. Buscar si existe versión posterior en ACL/EMNLP/NAACL/ICLR (al momento del armado bibliográfico del AnteProyecto: tratarlo como preprint salvo evidencia nueva).
5. Cruzar con `referencias_adicionales.bib` (`@article{yan2024crag, ... arXiv ...}`).

### Peer-reviewed vs preprint

**PREPRINT (arXiv).**  
**Marcar claramente en el AnteProyecto** como trabajo no necesariamente peer-reviewed. Útil como evidencia de línea de investigación, con menor peso epistémico que ACL/ICLR/NAACL aceptados.

**Confianza documental:** Media–Alta en autenticidad del preprint; **Media** en “estado del arte consolidado” precisamente por ser preprint.

---

## 2. Qué es (definición precisa)

### Qué ES

CRAG (Corrective RAG) es un método que **evalúa la calidad del retrieval** y, según esa evaluación, **corrige** el conocimiento que se le pasa al generador. En lugar de confiar ciegamente en el *top-k*, introduce un evaluador de recuperación que puede:

- Detectar que los documentos son correctos / ambiguos / incorrectos.
- **Filtrar** conocimiento irrelevante.
- **Refinar** o recomponer conocimiento (estrategia tipo decompose-then-recompose).
- En escenarios de baja calidad, disparar acciones correctivas (p. ej. búsqueda más amplia / conocimiento externo, según el diseño del paper).

El foco está en **robustez ante retrieval fallido**, no solo en aumentar *k*.

### Qué NO es

- **No** es un compresor de prompts genérico (LLMLingua).
- **No** es Self-RAG (aunque ambos critican evidencia; CRAG enfatiza un pipeline correctivo de retrieval).
- **No** es solo re-ranking: incluye decisión de corrección y posible transformación del conocimiento recuperado.
- **No** debe citarse como “ACL 2024” o “ICLR 2024” sin verificar: es **preprint arXiv**.
- **No** resuelve por sí solo el límite de context window; puede incluso agregar pasos. El vínculo con tokens es por **filtrado de irrelevantes**.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Retrieval quality** | Grado en que los pasajes recuperados contienen la información necesaria. |
| **Hard negative / ruido de retrieval** | Documentos semánticamente cercanos pero factualmente inútiles o engañosos. |
| **Corrective generation** | Generar después de corregir/ajustar lo recuperado. |
| **Knowledge refinement** | Limpiar, segmentar y recomponer fragmentos útiles. |
| **Decompose-then-recompose** | Partir documentos/pasajes y volver a armar solo lo pertinente. |
| **Fallback retrieval** | Si el corpus local falla, buscar otra fuente (p. ej. web) — según variante del método. |
| **Evaluator / critic de retrieval** | Modelo o módulo que puntúa si el retrieval es confiable. |
| **Semantic pruning (afín)** | Eliminar contexto irrelevante antes de generar; CRAG lo enmarca como corrección. |
| **Grounding** | Anclar la respuesta en evidencia depurada. |
| **Error propagation en RAG** | Un mal retrieval contamina toda la respuesta. |
| **Precisión vs cobertura** | Filtrar de más pierde hechos; filtrar de menos deja ruido y tokens de más. |

---

## 4. Explicación detallada del trabajo

### Problema

Los sistemas RAG fallan en silencio: el retriever devuelve algo “parecido”, el LLM lo usa con confianza y produce una respuesta fluida pero incorrecta. Aumentar *k* a menudo **empeora** el presupuesto de tokens y puede diluir la señal (*lost in the middle*).

### Idea central de CRAG

Insertar una etapa de **evaluación-corrección** entre retrieval y generación:

1. Recuperar candidatos.
2. Estimar si el conjunto recuperado es adecuado.
3. Si es adecuado: filtrar lo irrelevante y pasar conocimiento limpio.
4. Si es ambiguo/incorrecto: aplicar estrategia correctiva (refinar, recomponer, o buscar conocimiento suplementario).
5. Generar condicionado al conocimiento corregido.

### Lectura orientada a reducción de tokens

CRAG aporta un argumento fuerte para el AnteProyecto:

> Reducir tokens no es solo comprimir texto; también es **no pasar basura recuperada**.

El *decompose-then-recompose* actúa como poda/reescritura del contexto: se puede terminar con un bloque más corto y más pertinente que el *top-k* crudo.

### Relación con otras estrategias del §5.4

| Estrategia AnteProyecto | Relación con CRAG |
|-------------------------|-------------------|
| Summarization | CRAG puede condensar/refinar; no es un summarizer genérico offline. |
| Semantic Pruning | Muy afín: filtrar irrelevantes post-retrieval. |
| xRAG | Distinto: xRAG comprime representación; CRAG corrige contenido recuperado. |
| LongRAG | Distinto: LongRAG apuesta a unidades largas/mejor organización; CRAG apuesta a corrección. |

### Precaución académica

Al ser preprint, describir resultados con verbos prudentes (“proponen”, “reportan”) y evitar tratarlo como estándar consolidado sin peer review.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **§5.4 Estrategias** — apoyo a *Semantic Pruning* / filtrado post-retrieval y robustez.
2. **§5.3 RAG/chunking** — limitaciones del retrieval no corregido.
3. **Metodología (§6)** — si el prototipo incluye un “retrieval critic” o filtro de chunks antes del prompt.
4. **Problemática** — una oración sobre error de retrieval que infla contexto y degrada respuestas.

### Qué complementa

Complementa `lewis2020retrieval` (RAG base) y dialoga con `asai2024selfrag` (crítica/adaptación). Refuerza la necesidad de métricas de relevancia de contexto (`es2024ragas`, `saadfalcon2024ares`).

### Texto sugerido (marcando preprint)

```latex
Una limitación recurrente de RAG es la propagación de errores cuando el retriever incorpora pasajes irrelevantes o parcialmente correctos, lo que además incrementa el consumo de tokens en el prompt.
Corrective RAG (CRAG) \cite{yan2024crag} ---trabajo disponible como preprint en arXiv--- propone evaluar la calidad del retrieval y filtrar o refinar el conocimiento antes de la generación (\emph{decompose-then-recompose}).
Esta línea refuerza, en el AnteProyecto, la motivación de estrategias de poda semántica y de control de contexto en el caso ElMisio, con la salvedad de su estado de publicación.
```

### Refs existentes relacionadas

`lewis2020retrieval`, `liu2024lost`, `xu2024recomp`, `es2024ragas`, `jiang2023llmlingua` (como otra forma de acotar contexto, distinta).

---

## 6. Función que cumple

1. **Justificar el filtrado correctivo** como estrategia legítima de reducción/control de contexto.
2. **Conectar calidad de retrieval con tokens**: más ruido ⇒ más tokens y peor respuesta.
3. **Ampliar el mapa** más allá de compresión y summarization.
4. **Advertir** (por ser preprint) sobre madurez de la evidencia.

Es una referencia de **diseño de pipeline**, no de métrica ni de chunking offline.

---

## 7. Relación con ElMisio y reducción de tokens

En documentación de trámites, el retrieval denso suele confundir procedimientos vecinos (p. ej. distintos tipos de habilitación, tasas o requisitos similares). Eso mete al prompt:

- párrafos del trámite equivocado,
- preámbulos legales largos,
- tablas no aplicables,

…y el usuario recibe instrucciones incorrectas con apariencia oficial.

**CRAG ayuda a narrar** por qué ElMisio necesita:

1. score de confianza del retrieval,
2. descarte de chunks bajo umbral,
3. posible reformulación de query / segunda búsqueda,
4. armado de un contexto mínimo viable (menos tokens, más precisos).

**Respecto a ~45k tokens del corpus:** CRAG no reduce el índice; reduce lo que **entra al LLM por consulta**. Es ideal como argumento en metodología experimental: comparar *top-k* fijo vs *top-k* + filtro correctivo en tokens promedio y en faithfulness.

**Límite:** si el corpus local no contiene la respuesta, “corregir” puede requerir fuentes externas; en un TFC con dataset cerrado ElMisio, definir claramente el alcance (solo filtrar/refinar localmente).

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir con matiz** (obligatorio marcar **PREPRINT**).

### Confianza

**Media** (existencia verificable en arXiv; peso científico menor que papers aceptados; alineación temática alta).

### Matices y riesgos

| Matiz | Acción editorial |
|-------|------------------|
| Estado preprint | Nota explícita en texto y, si el estilo lo permite, en el `.bib` (`eprint`, `journal = {arXiv preprint ...}`). |
| Posible aceptación futura | Antes de la entrega final, re-chequear si hubo versión peer-reviewed y actualizar venue. |
| Alcance web search | No comprometer al prototipo a buscar en Internet si el TFC es corpus cerrado. |
| Overlap con Self-RAG | Citar ambos con roles distintos (crítica internalizada vs corrección de retrieval). |
| Complejidad de implementación | En §6, presentarlo como opción de diseño / trabajo relacionado, no como deliverable obligatorio. |
| Evaluación | Cualquier réplica parcial debe medirse con RAGAS/ARES + humanos; no afirmar “CRAG mejora” sin experimento. |

### Frase de cierre

> Usar `yan2024crag` para decir: “hay una línea preprint que corrige el retrieval filtrando/recomponiendo conocimiento; en ElMisio motiva poda post-retrieval y control de tokens, citada con cautela metodológica”.
