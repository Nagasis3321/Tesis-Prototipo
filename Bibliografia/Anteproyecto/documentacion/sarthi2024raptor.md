# sarthi2024raptor — RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `sarthi2024raptor` |
| **Título** | RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval |
| **Autores** | Parth Sarthi, Salman Abdullah, Aditi Tuli, Shubh Khanna, Anna Goldie, Christopher D. Manning |
| **Año** | 2024 |
| **Venue** | The Twelfth International Conference on Learning Representations (ICLR 2024) |
| **OpenReview** | [https://openreview.net/forum?id=4wRj9kQjai](https://openreview.net/forum?id=4wRj9kQjai) |
| **Nota** | Incluye a Christopher D. Manning (Stanford); verificar en OpenReview |

### Checklist de verificación

1. Abrir OpenReview `4wRj9kQjai` y confirmar aceptación ICLR 2024.
2. Verificar el acrónimo RAPTOR expandido en el título.
3. Confirmar lista de autores (Sarthi et al.).
4. Cruzar con `referencias_adicionales.bib`.
5. Opcional: revisar figuras del árbol de resúmenes en el PDF para citar visualmente la idea en el AnteProyecto (sin copiar figuras con copyright; describirlas).

### Peer-reviewed vs preprint

**Peer-reviewed.** ICLR 2024.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

RAPTOR es un método de **organización jerárquica del corpus para retrieval**. Parte de chunks de hoja, los **agrupa (clustering)** y genera **resúmenes abstractivos** de cada grupo; repite el proceso de forma **recursiva**, construyendo un **árbol** (o árbol de capas) donde:

- las hojas son fragmentos originales,
- los nodos internos son resúmenes de clusters,
- la raíz (o niveles altos) captura temas más globales.

En consulta, el retriever puede buscar no solo en hojas sino en nodos de distintos niveles, permitiendo responder tanto preguntas locales (“¿qué formulario?”) como preguntas que requieren visión de conjunto (“¿cómo se relaciona el procedimiento A con B?”) sin concatenar todo el documento.

### Qué NO es

- **No** es solo “hacer un summary del PDF y listo”: es un índice multi-nivel con retrieval sobre el árbol.
- **No** es LLMLingua (no comprime el prompt en inferencia token a token).
- **No** es Late Chunking (eso mejora embeddings de chunks; RAPTOR cambia la representación documental vía resúmenes jerárquicos).
- **No** elimina la necesidad de un generador LLM; cambia **qué** se recupera.
- **No** garantiza por sí mismo corrección legal: un resumen abstractivo puede suavizar o omitir condiciones; hay que evaluar faithfulness.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Chunk** | Segmento de documento indexado (por tokens, oraciones, estructura). |
| **Clustering de embeddings** | Agrupar chunks cercanos en el espacio vectorial. |
| **Summarization abstractiva** | Generar texto nuevo que condensa significado (no solo extractivo). |
| **Índice jerárquico / árbol** | Estructura multi-nivel de nodos recuperables. |
| **Retrieval multi-granular** | Buscar a nivel de detalle fino o de resumen amplio según la query. |
| **Leaf vs internal node** | Original vs resumen agregado. |
| **Collapsed tree retrieval** | Variante en la que se aplanan nodos candidatos para buscar en un mismo espacio (concepto presentado en el espíritu del método). |
| **Context builder** | Cómo se eligen nodos del árbol para armar el prompt. |
| **Trade-off fidelidad–compresión** | Todo resumen pierde detalle; el árbol mitiga ofreciendo hojas cuando hace falta. |
| **Costo offline vs online** | Construir el árbol es caro una vez; las consultas pueden traer menos tokens. |
| **Documentos institucionales largos** | PDFs de trámites con secciones, anexos y repeticiones: caso natural para RAPTOR. |

---

## 4. Explicación detallada del trabajo

### Motivación

El chunking plano tiene un dilema:

- chunks chicos ⇒ buena precisión local, mala cobertura de temas transversales;
- chunks grandes ⇒ más contexto, más tokens y más ruido;
- top-k de hojas ⇒ puede no reunir la “historia completa” sin disparar *k*.

RAPTOR responde construyendo **capas de abstracción** que el retrieval puede usar como atajos.

### Pipeline (explicación paso a paso)

1. **Segmentar** el corpus en hojas.
2. **Embeddear** las hojas.
3. **Clusterizar** embeddings.
4. **Resumir** cada cluster con un modelo generativo (abstractive).
5. **Embeddear** esos resúmenes y repetir hasta un criterio de parada.
6. En **query time**, recuperar nodos relevantes (hojas y/o resúmenes) y pasarlos al LLM.

### Lectura para §5.4 (Summarization)

En el AnteProyecto, Summarization aparece como estrategia de reducción. RAPTOR es la cita ideal para decir:

> No solo resumimos el prompt; podemos resumir el **conocimiento indexado** de forma recursiva y recuperar a la granularidad adecuada.

Eso reduce tokens **en el momento de la consulta** porque un nodo resumen puede reemplazar docenas de hojas cuando la pregunta es de alto nivel.

### Riesgo específico del abstractive en dominio legal-administrativo

Los resúmenes pueden:

- omitir excepciones,
- generalizar umbrales numéricos,
- fusionar trámites distintos del mismo organismo.

Por eso RAPTOR en ElMisio debe evaluarse con métricas de faithfulness y, preferentemente, permitir **descender a hojas** cuando la query pide detalle normativo.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **§5.3 RAG/chunking** — indexación y segmentación del DataSet.
2. **§5.4 Estrategias → Summarization** — summarization multi-nivel / jerárquica.
3. **Dataset ElMisio / Fase de indexación** — PDFs institucionales extensos.
4. Mención en **§6** si se implementa o se deja como variante experimental.

### Qué complementa

Complementa `lewis2020retrieval` (RAG) y la estrategia de Summarization frente a `xu2024recomp` (compresión/resumen orientado a lo recuperado) y `jiang2023llmlingua` (compresión de prompt). Dialoga con `gunther2024late` en la capa de chunking/embeddings.

### Texto sugerido

```latex
En documentos extensos, el chunking plano obliga a recuperar muchos fragmentos para reconstruir una visión global, elevando el consumo de tokens.
RAPTOR \cite{sarthi2024raptor} propone un procesamiento abstractivo recursivo que organiza el corpus en un árbol de resúmenes, habilitando retrieval multi-granular.
Esta estrategia de \emph{summarization} jerárquica es particularmente pertinente para el DataSet ElMisio, donde reglamentos y guías de trámites combinan detalle local con preguntas de orientación general.
Con todo, su adopción experimental debe controlarse con métricas de fidelidad, dado el riesgo de omisiones en resúmenes abstractivos de texto normativo.
```

### Refs existentes relacionadas

`lewis2020retrieval`, `xu2024recomp`, `jiang2023llmlingua`, `liu2024lost`, `es2024ragas`.

---

## 6. Función que cumple

1. **Anclar académicamente** la summarization jerárquica como vía de reducción de contexto.
2. **Enriquecer el diseño de indexación** más allá de FAISS + chunks planos.
3. **Explicar** cómo se pueden responder queries globales sin mandar ~45k tokens al LLM.
4. **Conectar** costo offline (construir árbol) vs beneficio online (menos tokens/consulta).

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio reúne materiales de trámites (formularios, requisitos, instructivos). Un usuario puede preguntar:

- *Detalle*: “¿Qué fotocopias pide el trámite X?” → ideal recuperar hojas.
- *Panorama*: “¿Cuáles son las etapas generales para habilitar Y?” → un nodo resumen puede bastar.

**Efecto sobre tokens:**

| Enfoque | Tokens típicos al LLM |
|---------|------------------------|
| RAG plano con k alto | Alto (muchas hojas) |
| RAPTOR con nodos internos | Menor para queries globales |
| RAPTOR + hojas para detalle | Variable, pero controlable por política de profundidad |

**Sobre ~45k tokens:** RAPTOR ataca el problema en la **representación del corpus**, no solo en el prompt. Es una de las estrategias más alineadas al “caso volumen ElMisio”.

**Costo a declarar en metodología:** clustering + muchas llamadas de summarization al construir el índice; no es gratis. El AnteProyecto debe explicitar si RAPTOR es:

- variante a implementar,
- o trabajo relacionado que justifica summarization multi-nivel.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir** (prioridad alta en chunking/summarization).

### Confianza

**Alta**.

### Matices y riesgos

| Riesgo | Mitigación |
|--------|------------|
| Alucinación en resúmenes | Evaluar nodos internos; permitir fallback a hojas; métricas RAGAS. |
| Costo de construcción | Medirlo; cachear árbol; acotar a subset del DataSet en piloto. |
| Desactualización | Si cambia un PDF, hay que re-resumir clusters afectados. |
| Lenguaje jurídico | Prompt de summarization conservador (“no inventar plazos”). |
| Confusión con compresión online | En el texto, separar RAPTOR (índice) de LLMLingua (prompt). |
| Complejidad de ingeniería | En un TFC, puede ser “diseño/evaluación parcial” vs full production. |

### Frase de cierre

> Usar `sarthi2024raptor` para decir: “la summarization jerárquica tipo árbol permite recuperar a distintas granularidades y bajar tokens en consultas sobre el corpus extenso de trámites ElMisio, con control estricto de fidelidad”.
