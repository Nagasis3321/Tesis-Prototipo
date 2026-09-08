# saadfalcon2024ares — ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `saadfalcon2024ares` |
| **Título** | ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems |
| **Autores** | Jon Saad-Falcon, Omar Khattab, Christopher Potts, Matei Zaharia |
| **Año** | 2024 |
| **Venue** | Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers) — NAACL 2024 |
| **Páginas** | 338–354 |
| **Address** | Mexico City, Mexico |
| **DOI** | [10.18653/v1/2024.naacl-long.20](https://doi.org/10.18653/v1/2024.naacl-long.20) |
| **URL** | [https://aclanthology.org/2024.naacl-long.20/](https://aclanthology.org/2024.naacl-long.20/) |

### Checklist de verificación

1. Abrir ACL Anthology en la URL y confirmar NAACL 2024 Long Papers.
2. Verificar DOI `10.18653/v1/2024.naacl-long.20`.
3. Confirmar autores (incluye Khattab y Zaharia, línea Stanford/ColBERT).
4. Descargar PDF Anthology y contrastar abstract con la ficha.
5. Cruzar con `referencias_adicionales.bib`.

### Peer-reviewed vs preprint

**Peer-reviewed.** NAACL 2024 (Long Papers).

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

ARES es un **framework de evaluación automática para sistemas RAG**. Su objetivo es estimar, con menos etiquetado humano costoso, la calidad de:

1. **Context relevance** — ¿los pasajes recuperados son pertinentes a la pregunta?
2. **Answer faithfulness** — ¿la respuesta se sostiene en el contexto? (no alucina respecto a la evidencia)
3. **Answer relevance** — ¿la respuesta efectivamente atiende la pregunta?

ARES combina **jueces basados en modelos de lenguaje** con técnicas de **Prediction-Powered Inference (PPI)** y entrenamiento/adaptación de evaluadores, para producir métricas confiables con intervalos y menor dependencia de anotación masiva.

### Qué NO es

- **No** es una estrategia de reducción de tokens (no comprime prompts).
- **No** es RAGAS (`es2024ragas`): es un framework **complementario/alternativo** de evaluación RAG, con énfasis distinto en jueces LM + PPI.
- **No** es un retriever ni un generador.
- **No** reemplaza por completo la evaluación humana (Likert); la reduce y la calibra.
- **No** debe usarse como única prueba de que “la compresión funciona” sin mirar el costo/overhead del propio juez.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **RAG evaluation** | Medir por separado (o en conjunto) retrieval y generación. |
| **Context relevance** | Relevancia de documentos/pasajes respecto al query. |
| **Faithfulness / groundedness** | Ausencia de claims no soportados por el contexto. |
| **Answer relevance** | Alineación respuesta ↔ pregunta (aunque sea fiel, podría ser irrelevante). |
| **LLM-as-a-judge** | Usar un LM para puntuar salidas según rúbricas. |
| **Annotation cost** | Costo de etiquetar manualmente triples (pregunta, contextos, respuesta). |
| **Prediction-Powered Inference (PPI)** | Marco estadístico que combina predicciones de modelo con un subconjunto de labels humanas para inferencia válida. |
| **RAGAS** | Suite popular de métricas RAG (contexto, faithfulness, etc.). |
| **Metrología del experimento** | Definir qué se mide, con qué incertidumbre y a qué costo. |
| **Overhead de evaluación** | Tokens/tiempo del juez automático; relevante en §5.5 del AnteProyecto. |
| **Calibration** | Ajustar scores automáticos para que correlacionen con humanos. |
| **False confidence** | Un juez LM puede sesgar a favor de estilos verbosos o de cierto modelo. |

---

## 4. Explicación detallada del trabajo

### Por qué hace falta ARES (y evaluación RAG en general)

En RAG, una respuesta “bonita” puede esconder:

- retrieval malo + generación elocuente,
- retrieval bueno + generación que ignora el contexto,
- compresión agresiva que destruye un hecho clave.

Por eso el AnteProyecto necesita métricas **desagregadas**, no solo accuracy booleana.

### Qué propone ARES (visión pedagógica)

1. Separar las tres dimensiones clásicas de calidad RAG (contexto, fidelidad, relevancia de respuesta).
2. Entrenar o configurar evaluadores automáticos que aproximen juicios humanos.
3. Usar un conjunto pequeño de etiquetas humanas + PPI para obtener estimaciones con garantías/intervalos más defensables que “promediar scores del LLM juez”.
4. Permitir comparar sistemas RAG de forma reproducible y más barata.

### Relación directa con el AnteProyecto (§5.5 RAGAS + overhead)

El documento ya contempla RAGAS. ARES entra como:

- **complemento metodológico** (otra familia de evaluación automática),
- **refuerzo teórico** de las mismas dimensiones que importan al comprimir contexto,
- **alerta de overhead**: evaluar con LM también consume tokens/tiempo; hay que contabilizarlo en la metodología.

### Cómo usarlo al comparar estrategias de reducción

Para cada estrategia (summarization, pruning, LLMLingua-2, etc.):

| Dimensión ARES | Pregunta experimental |
|----------------|------------------------|
| Context relevance | ¿La reducción dejó los pasajes correctos o podó de más? |
| Faithfulness | ¿La respuesta sigue anclada tras comprimir? |
| Answer relevance | ¿Sigue siendo útil para el trámite? |

Si solo baja el conteo de tokens pero cae faithfulness, la estrategia no es aceptable para ElMisio.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **§5.5 RAGAS + overhead** — complemento explícito a `es2024ragas`.
2. **§6 Herramientas/Metodología** — fases de evaluación cuantitativa automática.
3. Posible mención en **objetivos** o **diseño experimental** al listar métricas.

### Qué complementa

Complementa `es2024ragas` (métricas RAG) y `likert1932technique` (evaluación subjetiva humana). Dialoga con `zhang2020bertscore` como otra capa de similitud semántica de generación.

### Texto sugerido

```latex
Además de RAGAS \cite{es2024ragas}, el marco ARES \cite{saadfalcon2024ares} propone una evaluación automática de sistemas RAG centrada en relevancia de contexto, fidelidad de la respuesta y relevancia de la respuesta, combinando jueces basados en modelos con inferencia asistida por predicciones y supervisión humana reducida.
Incorporar ARES como complemento metrológico permite contrastar estrategias de reducción de tokens sin depender exclusivamente de anotación manual, contemplando a la vez el overhead computacional del juez automático.
Esta triangulación ---RAGAS/ARES + escala Likert \cite{likert1932technique}--- es coherente con una comparación rigurosa de calidad versus costo en el prototipo experimental.
```

### Refs existentes relacionadas

`es2024ragas`, `likert1932technique`, `lewis2020retrieval`.

---

## 6. Función que cumple

1. **Sostener el apartado de evaluación** con una cita NAACL de peso.
2. **Justificar métricas desagregadas** al medir el impacto de comprimir/podar contexto.
3. **Introducir el tema del overhead del evaluador** (paralelo al overhead de compresión).
4. **Apoyar la metodología mixta** cuantitativa + humana.

No aporta un algoritmo de chunking ni de compresión; aporta **cómo saber si la reducción dañó el sistema**.

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio exige respuestas **accionables y correctas** (requisitos, pasos, documentación). Una compresión que ahorre 40% de tokens pero omita un requisito ilegaliza prácticamente la utilidad del chatbot.

ARES ayuda a operacionalizar el criterio de éxito:

- No optimizar solo tokens/consulta.
- Optimizar una frontera: **tokens ↓** sujetos a **faithfulness y relevancia ≥ umbral**.

**Diseño sugerido para el caso:**

1. Construir un set de preguntas de trámites misioneros con respuestas de referencia y/o juicios humanos en muestra.
2. Correr baseline RAG y variantes con reducción.
3. Reportar tokens de prompt, latencia, scores tipo RAGAS/ARES, y Likert en submuestra.
4. Declarar el costo de evaluación (si el juez LM es caro, muestrear).

**Sobre ~45k tokens:** ARES no indexa el corpus; evalúa el comportamiento del sistema cuando ese corpus se recupera y se compacta.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir** (alta utilidad en §5.5 y §6).

### Confianza

**Alta**.

### Matices y riesgos

| Riesgo | Mitigación |
|--------|------------|
| Duplicar narrativa con RAGAS | Dejar claro: ARES **complementa**, no reemplaza automáticamente RAGAS en el prototipo. |
| Costo del juez | Incluir en §5.5 el overhead de evaluación; no evaluar 100% del set con LM gigante si no hace falta. |
| Sesgo del juez hacia cierto estilo | Triangular con humanos Likert y, si aplica, BERTScore. |
| PPI mal explicado | En AnteProyecto, nivel conceptual basta; no hace falta derivar el método estadístico completo. |
| Dominio español administrativo | Validar correlación juez–humano en muestra ElMisio. |
| Scope creep | No transformar el TFC en un paper de metrología; ARES es herramienta de comparación. |

### Frase de cierre

> Usar `saadfalcon2024ares` para decir: “vamos a medir el efecto de reducir tokens con un marco RAG serio (contexto/fidelidad/relevancia), complementando RAGAS y sin abandonar el juicio humano”.
