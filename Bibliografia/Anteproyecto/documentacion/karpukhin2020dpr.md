# karpukhin2020dpr — Dense Passage Retrieval (DPR)

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `karpukhin2020dpr` |
| **Título completo** | Dense Passage Retrieval for Open-Domain Question Answering |
| **Autores** | Vladimir Karpukhin, Barlas Oguz, Sewon Min, Patrick Lewis, Ledell Wu, Sergey Edunov, Danqi Chen, Wen-tau Yih |
| **Año** | 2020 |
| **Venue** | EMNLP 2020 (Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing) |
| **Páginas** | 6769–6781 |
| **DOI** | [10.18653/v1/2020.emnlp-main.550](https://doi.org/10.18653/v1/2020.emnlp-main.550) |
| **URL oficial (ACL Anthology)** | https://aclanthology.org/2020.emnlp-main.550/ |
| **PDF** | https://aclanthology.org/2020.emnlp-main.550.pdf |
| **arXiv** | [2004.04906](https://arxiv.org/abs/2004.04906) |
| **Código / repo** | [facebookresearch/DPR](https://github.com/facebookresearch/DPR) |

### Checklist de verificación

1. Abrir la entrada en ACL Anthology (`2020.emnlp-main.550`) y confirmar título, autores y páginas 6769–6781.
2. Contrastar el DOI `10.18653/v1/2020.emnlp-main.550` con la ficha de ACL (mismo identificador).
3. Abrir arXiv `2004.04906` y verificar que el título y la lista de autores coinciden con la versión de conferencia.
4. Revisar el repositorio `facebookresearch/DPR` (README y licencia) para confirmar que es el código oficial asociado al paper.
5. En el `.bib` del AnteProyecto, comprobar que la key `karpukhin2020dpr` no colisiona con keys ya usadas (`lewis2020retrieval`, `johnson2019billion`, etc.).

**Estado de verificación:** Paper de conferencia peer-reviewed (EMNLP 2020). Existe preprint arXiv previo, pero la cita canónica del AnteProyecto debe ser la versión de conferencia ACL.

---

## 2. Qué es (definición precisa)

**Dense Passage Retrieval (DPR)** es un *retriever* denso basado en un **dual-encoder** de BERT: un encoder de preguntas y un encoder de pasajes que mapean ambos al mismo espacio vectorial, de modo que la relevancia se aproxima con un **producto interno** (o similitud coseno) entre embeddings. En open-domain QA, DPR reemplaza o supera a BM25 al recuperar los *top-k* pasajes que luego alimentan un lector/generador.

**Qué NO es:**

- No es un generador de respuestas ni un LLM completo (no “escribe” la respuesta final).
- No es un *cross-encoder* que concatena pregunta+pasaje en una sola pasada BERT (eso es re-ranking fino, p. ej. Nogueira & Cho).
- No es FAISS en sí: FAISS es el índice aproximado; DPR es el modelo que produce los vectores indexados.
- No es “compresión de tokens” directa: reduce *candidatos* de contexto, no acorta el texto de un pasaje ya elegido.

---

## 3. Conceptos previos necesarios

| Concepto | Definición (nivel ingeniería) |
|----------|-------------------------------|
| **Open-domain QA** | Responder preguntas sobre un corpus grande (Wikipedia, PDFs institucionales, etc.) sin asumir un documento único ya seleccionado. |
| **Pasaje / passage** | Fragmento de texto de longitud fija o acotada (p. ej. 100 tokens) que actúa como unidad de indexación y recuperación. |
| **Retriever** | Componente que, dada una consulta \(q\), devuelve los \(k\) pasajes más relevantes \(\{p_1,\ldots,p_k\}\). |
| **Sparse retrieval (BM25)** | Ranking por solapamiento léxico ponderado (TF-IDF / BM25); fuerte en coincidencia exacta de términos, débil en paráfrasis. |
| **Dense retrieval** | Ranking por similitud de embeddings aprendidos; captura semántica más allá del matching literal. |
| **Dual-encoder** | Dos redes (o dos torres) \(E_Q\) y \(E_P\) que embeddean consulta y documento por separado; el score es barato: \(s(q,p)=E_Q(q)^\top E_P(p)\). |
| **Cross-encoder** | Una sola red que recibe \([q;p]\) juntos; más preciso pero \(O(|Q|\cdot|P|)\) costoso en inferencia. |
| **Producto interno** | \( \langle \mathbf{u}, \mathbf{v} \rangle = \sum_i u_i v_i \). En DPR suele usarse como score de relevancia. |
| **Similitud coseno** | \( \mathrm{cos}(\mathbf{u},\mathbf{v}) = \frac{\langle \mathbf{u},\mathbf{v}\rangle}{\|\mathbf{u}\|\|\mathbf{v}\|} \). Equivalente al producto interno si los vectores están normalizados. |
| **In-batch negatives** | Durante el entrenamiento, otros pasajes del mismo batch actúan como negativos; mejora contraste sin muestreo externo costoso. |
| **Hard negatives** | Pasajes difíciles (p. ej. BM25 altos pero no correctos) para endurecer el aprendizaje del ranking. |
| **Top-k** | Los \(k\) pasajes con mayor score; en RAG suelen concatenarse al prompt (de ahí el costo en tokens). |
| **Índice vectorial (FAISS)** | Estructura para búsqueda aproximada de vecinos más cercanos (ANN) sobre millones de embeddings. |

Fórmula típica de score en dual-encoder (DPR):

\[
\mathrm{sim}(q, p) = E_Q(q)^\top E_P(p)
\]

donde \(E_Q\) y \(E_P` son BERT finos independientes (o compartidos con cabezas distintas según la variante).

---

## 4. Explicación detallada del trabajo

### Idea central

Antes de DPR, el estado del arte en open-domain QA a menudo usaba **BM25** (o híbridos) para recuperar pasajes y luego un lector extractivo. Karpukhin et al. demuestran que un retriever **denso** entrenado de punta a punta con pares pregunta–pasaje positivo (y negativos) puede superar a BM25 de forma clara en benchmarks como Natural Questions, TriviaQA, WebQuestions y CuratedTREC.

### Arquitectura

1. **Encoder de pregunta** \(E_Q\): BERT; se toma el vector `[CLS]` (o proyección) como embedding de la consulta.
2. **Encoder de pasaje** \(E_P\): BERT análogo; cada pasaje del corpus se embeddea **offline** una sola vez.
3. **Indexación**: todos los \(E_P(p)\) se guardan en un índice denso (en la práctica, FAISS u otro ANN).
4. **Inferencia**: se embeddea \(q\) online, se buscan los \(k\) vecinos más cercanos por producto interno, y esos pasajes pasan al lector.

### Aportes principales

- Evidencia sólida de que **dense retrieval** puede superar a sparse en QA abierto cuando hay supervisión de pasajes relevantes.
- Diseño de entrenamiento práctico: **in-batch negatives** + hard negatives de BM25.
- Liberación de código y modelos (`facebookresearch/DPR`), lo que consolidó el patrón dual-encoder + índice vectorial en la industria y en frameworks tipo LangChain.

### Experimentos típicos (qué midieron)

- **Recall@k / top-k retrieval accuracy**: ¿está el pasaje de oro entre los \(k\) recuperados?
- Impacto en el **end-to-end QA** (Exact Match / F1 del lector) al mejorar el retriever.
- Comparación contra BM25 y variantes densas previas.
- Análisis de negativos: calidad del ranking según estrategia de muestreo.

### Relación con reducción de tokens / RAG

DPR no comprime texto; **elige mejor qué texto entra al LLM**. En un pipeline RAG, recuperar \(k=20\) pasajes irrelevantes infla el prompt (~tokens) y empeora la generación (*lost in the middle*). Un retriever denso de calidad permite bajar \(k\) o subir la densidad de evidencia útil por token gastado. En el AnteProyecto, DPR fundamenta el *retriever* semántico detrás de FAISS + embeddings, previo a estrategias de poda/compresión (`li2023selective`, `jiang2023llmlingua`, etc.).

### Lectura crítica para el estudiante

| Pregunta que debe poder responder | Respuesta esperada breve |
|-----------------------------------|--------------------------|
| ¿Dónde vive el costo de tokens? | En los \(k\) pasajes concatenados al prompt del LLM, no en el forward del retriever. |
| ¿Qué mejora DPR respecto de BM25? | Mejor recall semántico ante paráfrasis; BM25 sigue útil en nombres propios/códigos de trámite. |
| ¿Hay que reimplementar el paper? | No: basta embeddings + FAISS con la *misma filosofía* dual-encoder. |
| ¿Qué métrica local conviene? | Recall@k / hit rate sobre un set de preguntas–pasaje de oro de ElMisio. |

**Híbrido recomendable en dominio administrativo:** BM25 ∪ denso (o fusión de scores) cuando los trámites citan códigos, resoluciones o siglas exactas que el embedding puede diluir.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

- **Sección 5.3** — *Recuperación Aumentada por Generación (RAG)* → subsección *Definición y Arquitectura* e *Indexación*.
- **Sección 6** — *Herramientas a Utilizar y Metodología* (justificación de FAISS + embeddings densos).
- Complementa también el **planteamiento (1.1)** al explicar *por qué* el contexto recuperado crece en tokens: el retriever decide el volumen de evidencia inyectada.

**Idea del texto actual que complementa:** el AnteProyecto define RAG citando `lewis2020retrieval` y usa FAISS (`johnson2019billion`), pero no detalla el dual-encoder denso que produce los vectores. DPR es la referencia canónica de ese eslabón.

**Texto sugerido (adaptar a LaTeX):**

> En la fase de recuperación, el prototipo adopta un esquema de *dense retrieval* dual-encoder, en la línea de Dense Passage Retrieval \cite{karpukhin2020dpr}, donde consultas y pasajes se representan en un espacio vectorial compartido y se rankean por similitud. Esta elección se alinea con el uso de índices aproximados tipo FAISS \cite{johnson2019billion} y con la arquitectura RAG de Lewis et al. \cite{lewis2020retrieval}. Mejorar la precisión del *top-k* es condición previa a cualquier estrategia de reducción de tokens: un contexto mal recuperado no se “arregla” solo comprimiendo.

**Referencias existentes que complementa:**

| Key | Por qué |
|-----|---------|
| `lewis2020retrieval` | RAG end-to-end; DPR es el estilo de retriever denso más citado en esa línea. |
| `johnson2019billion` | FAISS indexa los embeddings que DPR (o SBERT/E5) generan. |
| `humeau2020poly` | Contraste dual vs. late interaction / poly-encoders. |
| `reimers2019sentence` | Embeddings oracionales prácticos en prototipos; DPR es el precedente QA-denso. |

---

## 6. Función que cumple

- Fundamentar el **retriever denso** del pipeline RAG del prototipo.
- Justificar **FAISS + embeddings** como diseño estándar (no ad hoc).
- Contrastar **sparse (BM25) vs dense** en la revisión conceptual.
- Argumentar que la **calidad del top-k** impacta el gasto de tokens y la métrica *Context Precision/Recall* (RAGAS).
- Anclar históricamente la línea que luego lleva a FiD, ColBERT y re-rankers.
- Servir de puente entre marco teórico (5.3) y herramientas (6).

---

## 7. Relación con ElMisio y el objetivo de reducción de tokens

ElMisio indexa **PDFs de trámites públicos** (órdenes de ~45k tokens totales en la base). En cada consulta ciudadana no se envían los 45k tokens: se recuperan *chunks*. DPR (o un dual-encoder equivalente en LangChain) decide cuáles chunks entran al prompt enviado a Groq/OpenAI.

Concreto para el prototipo modular:

1. **Offline:** chunking de PDFs → embeddings → índice FAISS (análogo a \(E_P\) de DPR).
2. **Online:** embeddear la pregunta del ciudadano → top-\(k\) → (opcional) re-rank / prune / compress → LLM API.
3. **Costo API:** cada chunk recuperado de más multiplica tokens de *prompt*; un retriever denso bien calibrado permite reducir \(k\) sin perder trámites relevantes (requisitos, plazos, formularios).
4. **Módulo intercambiable:** la ficha justifica documentar el retriever como componente medible (Recall@k sobre un set de preguntas de trámites) *antes* de comparar summarization vs pruning vs compresión.
5. **Híbrido opcional:** combinar BM25 (códigos, resoluciones, siglas exactas) con denso (paráfrasis ciudadanas) antes de fijar el \(k\) que alimenta la reducción de tokens.

### Mini-protocolo de medición (previo a comprimir)

1. Construir 30–50 preguntas de trámites con pasaje de oro etiquetado.
2. Variar \(k \in \{3,5,10,20\}\) y reportar hit rate / Recall@k.
3. Elegir el menor \(k\) que mantenga Recall aceptable; ese \(k\) es el *baseline de tokens* contra el que se comparan poda y compresión.
4. Solo entonces activar Selective Context / LongLLMLingua / summarization.

---

## 8. Matices, riesgos y decisión

### Malentendidos a evitar

- Confundir DPR con “el paper de RAG” (`lewis2020retrieval`): relacionados, pero DPR es específicamente el retriever denso.
- Asumir que hay que reentrenar BERT de Meta sobre PDFs misioneros: en el TFC basta un embedding off-the-shelf (SBERT/E5) con la *misma idea* dual-encoder.
- Creer que DPR comprime tokens: **selecciona**; la compresión es otra capa (`jiang2023llmlingua`, `li2023selective`).
- Ignorar el dominio: embeddings generales pueden fallar en jerga administrativa argentina; hay que evaluar Recall en el dataset ElMisio.
- Pensar que “más \(k\) siempre es mejor”: más \(k\) sube tokens y puede bajar la calidad generativa (*lost in the middle*).

### Lectura crítica rápida

| Pregunta | Respuesta breve |
|----------|-----------------|
| ¿Dónde se pagan los tokens? | En el prompt al LLM, no en el forward del retriever. |
| ¿BM25 sigue siendo útil? | Sí, en identificadores literales de trámites. |
| ¿Hay que clonar el repo DPR? | No; la idea dual-encoder + FAISS basta. |

### Decisión sugerida

**Incluir** en el AnteProyecto (marco teórico RAG + herramientas).

**Confianza:** Alto (venue top-tier, DOI/ACL verificables, repo oficial, alineación directa con FAISS/LangChain).

### Mini-protocolo de medición (previo a comprimir)

1. Construir 30–50 preguntas de trámites con pasaje de oro etiquetado.
2. Variar k en {3, 5, 10, 20} y reportar hit rate / Recall@k.
3. Elegir el menor k que mantenga Recall aceptable; ese k es el *baseline de tokens* contra el que se comparan poda y compresión.
4. Solo entonces activar Selective Context / LongLLMLingua / summarization.
5. Opcional: fusionar BM25 (códigos/siglas exactas) con denso (paráfrasis ciudadanas).

### Lectura crítica rápida

| Pregunta | Respuesta breve |
|----------|-----------------|
| ¿Dónde se pagan los tokens? | En el prompt al LLM, no en el forward del retriever. |
| ¿BM25 sigue siendo útil? | Sí, en identificadores literales de trámites. |
| ¿Hay que clonar el repo DPR? | No; la idea dual-encoder + FAISS basta para el TFC. |
| ¿Más k siempre es mejor? | No: sube tokens y puede degradar la generación (*lost in the middle*). |

