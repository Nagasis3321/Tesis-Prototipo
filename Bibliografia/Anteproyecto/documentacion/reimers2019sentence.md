# reimers2019sentence — Sentence-BERT (SBERT)

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `reimers2019sentence` |
| **Título completo** | Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks |
| **Autores** | Nils Reimers, Iryna Gurevych |
| **Año** | 2019 |
| **Venue** | EMNLP-IJCNLP 2019 (Hong Kong, China) |
| **Páginas** | 3982–3992 |
| **DOI** | [10.18653/v1/D19-1410](https://doi.org/10.18653/v1/D19-1410) |
| **URL oficial (ACL Anthology)** | https://aclanthology.org/D19-1410/ |
| **PDF** | https://aclanthology.org/D19-1410.pdf |
| **arXiv** | [1908.10084](https://arxiv.org/abs/1908.10084) |
| **Código / ecosistema** | Biblioteca `sentence-transformers` (Hugging Face / UKPLab); modelos publicados como `all-MiniLM-*`, `multi-qa-*`, etc. |

### Checklist de verificación

1. Abrir ACL Anthology `D19-1410` y confirmar título exacto *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*.
2. Verificar autores (Reimers & Gurevych), año 2019 y venue EMNLP-IJCNLP.
3. Contrastar DOI `10.18653/v1/D19-1410` con la página ACL.
4. Abrir arXiv `1908.10084` y comprobar correspondencia título/autores con la versión de conferencia.
5. Confirmar en documentación de `sentence-transformers` que el paper es la cita fundacional del proyecto.

**Estado de verificación:** Paper de conferencia peer-reviewed (EMNLP-IJCNLP 2019). Preprint arXiv disponible; citar la versión ACL en el AnteProyecto.

---

## 2. Qué es (definición precisa)

**Sentence-BERT (SBERT)** es un método para obtener **embeddings de oraciones (o textos cortos) de longitud fija** a partir de BERT (u otros transformers), entrenado con redes **siamesas / triplet** de modo que textos semánticamente similares queden cerca en el espacio vectorial. Permite comparar \(N\) oraciones en tiempo casi lineal mediante similitud coseno, en lugar del costo cuadrático de un cross-encoder BERT sobre todos los pares.

**Qué NO es:**

- No es el BERT original de Devlin et al.: BERT *puede* embeddear, pero el `[CLS]` sin fine-tuning siamesa **no** es óptimo para similitud semántica.
- No es un cross-encoder de re-ranking (Nogueira): SBERT es dual/siamesa; el score es coseno entre dos vectores independientes.
- No es un LLM generativo ni un compresor de prompts.
- No reemplaza por sí solo a DPR: DPR es un dual-encoder *especializado en retrieval QA*; SBERT es la familia práctica más usada en prototipos de similitud y RAG livianos.

---

## 3. Conceptos previos necesarios

| Concepto | Definición |
|----------|------------|
| **Embedding** | Vector \(\mathbf{e} \in \mathbb{R}^d\) que representa un texto; la proximidad refleja semántica (según el entrenamiento). |
| **BERT** | Encoder Transformer bidireccional; contextualiza cada token, pero no produce de fábrica embeddings oracionales calibrados para coseno. |
| **Pooling** | Agregar estados ocultos de tokens en un solo vector: mean pooling, max pooling o vector `[CLS]`. SBERT suele preferir **mean pooling**. |
| **Red siamesa** | Misma red (pesos compartidos) procesa dos entradas \(a\) y \(b\); se optimiza una función de distancia/similitud entre \(E(a)\) y \(E(b)\). |
| **Triplet loss** | Dado ancla \(a\), positivo \(p\) y negativo \(n\): se pide \(d(a,p) + \mathrm{margin} < d(a,n)\). |
| **NLI (Natural Language Inference)** | Datos de premisas/hipótesis (entailment, contradiction, neutral) usados para entrenar SBERT. |
| **Similitud coseno** | \( \mathrm{cos}(\mathbf{u},\mathbf{v}) = \frac{\mathbf{u}\cdot\mathbf{v}}{\|\mathbf{u}\|\|\mathbf{v}\|} \in [-1,1] \) (en práctica a menudo \([0,1]\) tras normalizar). |
| **Complejidad de pares** | Cross-encoder sobre \(n\) oraciones: \(O(n^2)\) forward passes. SBERT: \(n\) embeddings + \(O(n^2)\) cosenos baratos (o ANN). |
| **STS (Semantic Textual Similarity)** | Benchmarks donde se correlacionan scores del modelo con juicios humanos de similitud. |
| **Semantic pruning** | En el AnteProyecto: filtrar oraciones/chunks cuya similitud con la consulta esté bajo un umbral \(\tau\). |

Umbral de poda semántica (idea operativa):

\[
\mathrm{keep}(c) \iff \mathrm{cos}\big(E(q), E(c)\big) \ge \tau
\]

donde \(c\) es un chunk u oración candidata y \(E\) es un modelo tipo SBERT.

---

## 4. Explicación detallada del trabajo

### Idea central

Usar BERT “naïf” para similitud oracional implica pasar cada par por el modelo (cross-encoder), lo cual es **prohibitivo** a escala (millones de documentos, o incluso miles de oraciones). Reimers y Gurevych proponen fine-tunear BERT con estructura siamesa/triplet para que el embedding resultante sea **directamente comparable** por coseno.

### Cómo funciona

1. Se toma un encoder BERT (o RoBERTa, etc.).
2. Se aplica **pooling** (típicamente media de token embeddings) → vector de oración.
3. Se entrenan pares/triplets con objetivos de clasificación NLI o regresión de similitud.
4. En inferencia: embeddear una vez cada texto; comparar con coseno o indexar en FAISS.

### Aportes principales

- Reduce el costo de similitud semántica de \(O(n^2)\) forwards BERT a \(O(n)\) embeddings + operaciones vectoriales.
- Establece el estándar industrial `sentence-transformers`.
- Muestra mejoras en STS y en tareas de retrieval/clustering semántico respecto a embeddings BERT sin adaptar.

### Experimentos típicos

- Correlación con scores humanos en **STS**.
- Evaluación en **SentEval** y tareas de transferencia.
- Comparación de estrategias de pooling y de pérdida (softmax NLI vs triplet).
- Tiempos de inferencia: SBERT vs BERT cross-encoder en ranking de pares.

### Relación con reducción de tokens / RAG

En Semantic Pruning y en retrieval:

- **Retrieval:** embeddings SBERT (o sucesores) + FAISS ≈ dual-encoder práctico.
- **Pruning:** tras recuperar \(k\) chunks, se pueden eliminar oraciones con baja similitud a la pregunta, reduciendo tokens del prompt **sin** reescribir el texto (a diferencia de summarization abstractiva).
- **Evaluación:** la similitud coseno entre embeddings también aparece en métricas tipo *Answer Semantic Similarity* en el AnteProyecto (RAGAS).

SBERT es, por tanto, el “pegamento semántico” entre consulta, chunks y umbrales de poda.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

- **Sección 5.3** — RAG / indexación (cómo se representan los chunks).
- **Sección 5.4** — *Estrategias de Reducción* → ítem **Semantic Pruning**.
- **Sección 5.5** — Evaluación (similitud coseno entre embeddings).
- **Sección 6** — Herramientas (LangChain embeddings, FAISS).

**Idea del texto actual que complementa:** el AnteProyecto menciona Semantic Pruning como filtrado por similitud semántica, pero no cita el mecanismo estándar de embeddings oracionales. También usa coseno en la fórmula de Answer Semantic Similarity sin anclar SBERT/sentence embeddings.

**Texto sugerido:**

> La representación densa de consultas y fragmentos se materializa mediante embeddings oracionales del estilo Sentence-BERT \cite{reimers2019sentence}, que permiten ranking y filtrado por similitud coseno a bajo costo computacional. Esta base es la que habilita la poda semántica del contexto recuperado: se retienen únicamente aquellas unidades cuya similitud con la consulta supera un umbral experimental. En el prototipo, dichos embeddings se indexan con FAISS \cite{johnson2019billion} y se combinan con el flujo RAG \cite{lewis2020retrieval}.

**Complementa a:**

| Key | Por qué |
|-----|---------|
| `karpukhin2020dpr` | Misma familia dual-encoder; SBERT es la vía práctica en muchos prototipos. |
| `johnson2019billion` | Índice sobre vectores SBERT. |
| `es2024ragas` | Métricas que usan similitud semántica. |
| `humeau2020poly` | Contraste con arquitecturas de interacción más ricas. |

---

## 6. Función que cumple

- Fundamentar **embeddings oracionales** y similitud coseno en el marco teórico.
- Justificar técnicamente **Semantic Pruning** (5.4).
- Explicar por qué el prototipo puede hacer retrieval semántico **sin** cross-encoder en cada par.
- Apoyar la interpretación de métricas basadas en embeddings (5.5).
- Contrastar dual-encoder (rápido) vs cross-encoder (preciso, caro).
- Dar base bibliográfica a la elección de modelos `sentence-transformers` en Python/LangChain.

---

## 7. Relación con ElMisio y el objetivo de reducción de tokens

Los PDFs de trámites contienen párrafos largos, listas de requisitos y texto burocrático repetitivo. Flujo típico:

1. Chunking del PDF → embedding SBERT por chunk → FAISS.
2. Pregunta del ciudadano (“¿cómo renuevo el DNI?”) → embedding → top-\(k\).
3. **Poda:** dentro de cada chunk, oraciones con \(\mathrm{cos} < \tau\) se descartan → menos tokens al API.
4. El ahorro es **directamente financiero** en Groq/OpenAI: menos tokens de prompt por consulta.

En un prototipo modular, SBERT (o un modelo de la misma familia) es el módulo `embedder` intercambiable; la tesis puede medir cómo varía el gasto de tokens al cambiar \(\tau\) y \(k\), reportando Context Precision/Recall (RAGAS) vs costo.

---

## 8. Matices, riesgos y decisión

### Malentendidos a evitar

- Decir que “BERT ya da embeddings de oración”: sin fine-tuning siamesa, el rendimiento en STS/retrieval cae.
- Confundir SBERT con el LLM que responde: SBERT **no genera** texto del trámite.
- Usar un modelo monolingüe inglés sin probar español rioplatense/administrativo: riesgo de retrieval pobre en ElMisio.
- Igualar Semantic Pruning con xRAG o LLMLingua: pruning por coseno **no** comprime a nivel de tokens informativos con un LM de compresión.

### Decisión sugerida

**Incluir** (alta prioridad para 5.4 Semantic Pruning y para herramientas).

**Confianza:** Alto.

### Diseño experimental sugerido para Semantic Pruning

1. Embeddings: modelo multilingüe de sentence-transformers evaluado en español.
2. Barrido de umbral tau en {0.2, 0.35, 0.5, 0.65} sobre oraciones de los chunks recuperados.
3. Reportar tokens residuales, Context Recall/Precision (RAGAS) y costo API estimado.
4. Comparar contra truncado ingenuo (primeras N oraciones) y contra Selective Context.
5. Inspección manual de 10 consultas: ¿se eliminó algún requisito normativo?

### Límites prácticos en PDFs institucionales

- Tablas y listas numeradas pueden fragmentarse mal al sentence-split; conviene preservar ítems enteros.
- Encabezados repetidos (“Gobierno de…”) suelen tener baja similitud con la query: buenos candidatos a poda, pero verificar que no porten el nombre del trámite.
- Un umbral alto ahorra tokens pero puede dejar el prompt sin la excepción legal (“no aplica a…”).

