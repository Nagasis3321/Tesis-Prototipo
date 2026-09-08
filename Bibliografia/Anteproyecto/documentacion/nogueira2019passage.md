# nogueira2019passage — Passage Re-ranking with BERT

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `nogueira2019passage` |
| **Título completo** | Passage Re-ranking with BERT |
| **Autores** | Rodrigo Nogueira, Kyunghyun Cho |
| **Año** | 2019 |
| **Venue** | **Preprint arXiv** (no es, en la forma citada, un proceedings ACL/SIGIR con DOI de conferencia en el `.bib` actual) |
| **Identificador** | arXiv:1901.04085 |
| **URL** | https://arxiv.org/abs/1901.04085 |
| **PDF** | https://arxiv.org/pdf/1901.04085 |
| **DOI de conferencia** | No aplicar como si fuera EMNLP/SIGIR sin verificar una versión publicada equivalente; el AnteProyecto debe etiquetarlo honestamente como preprint influyente. |
| **Código** | Varias reimplementaciones de BERT re-ranker / monoBERT en la comunidad IR (MS MARCO baselines); no hay un único “repo oficial” tan canónico como DPR. |

### Checklist de verificación

1. Abrir https://arxiv.org/abs/1901.04085 y confirmar título *Passage Re-ranking with BERT*, autores Nogueira & Cho, año 2019.
2. Leer el abstract: BERT como **re-ranker** sobre candidatos de un primer stage (p. ej. BM25).
3. Verificar en arXiv la categoría `cs.IR` (Information Retrieval).
4. Buscar citas posteriores (monoBERT, duoBERT, etc.) para contextualizar influencia, sin inventar un venue peer-reviewed si no se confirma.
5. En el texto del AnteProyecto, marcar explícitamente el carácter **preprint** (transparencia metodológica).

**Estado de verificación:** **Preprint arXiv** de alto impacto en IR/NLP. No presentar como “paper EMNLP/SIGIR peer-reviewed” salvo que se localice y cite una versión formal distinta. Matiz obligatorio en la ficha y en el AnteProyecto.

---

## 2. Qué es (definición precisa)

El trabajo propone usar **BERT como cross-encoder** para **re-rankear** pasajes: un primer recuperador (sparse/denso) aporta candidatos, y BERT recibe el par *(consulta, pasaje)* concatenado para producir un score de relevancia. Fue de los primeros resultados fuertes que mostraron el salto de calidad al aplicar transformers al passage ranking (p. ej. MS MARCO).

**Qué NO es:**

- No es un retriever de primera etapa sobre todo el corpus (sería inviable aplicar BERT a millones de pasajes por query).
- No es Sentence-BERT: aquí el modelo **sí** ve consulta y pasaje juntos (cross-encoder).
- No es ColBERT (late interaction): Nogueira & Cho son el extremo “full interaction”.
- No es xRAG (`cheng2024xrag`).
- No garantiza por sí solo reducción de tokens: reduce tokens solo si, tras re-rankear, se **trunca** a un \(k\) menor de mejor calidad.

---

## 3. Conceptos previos necesarios

| Concepto | Definición |
|----------|------------|
| **Re-ranking (reranking)** | Reordenar un conjunto pequeño de candidatos ya recuperados con un modelo más costoso/preciso. |
| **Two-stage retrieval** | Stage-1 barato (BM25/DPR) → Stage-2 caro (BERT cross-encoder). |
| **Cross-encoder** | Entrada típica: `[CLS] query [SEP] passage [SEP]`; el vector `[CLS]` (o un head) predice relevancia. |
| **Punto de decisión binaria / score** | A menudo se entrena como clasificación de relevancia o se usa la probabilidad de clase “relevant”. |
| **MS MARCO** | Benchmark de pasajes/queries a gran escala; escenario clásico de este paper. |
| **MRR / MRR@10** | Mean Reciprocal Rank: mide en qué posición aparece el primer pasaje relevante. |
| **Costo inferencial** | \(O(k)\) forwards BERT por consulta si hay \(k\) candidatos; por eso \(k\) se mantiene moderado (p. ej. 50–1000 según sistema). |
| **monoBERT** | Nombre habitual en la literatura para este estilo de re-ranker BERT punto a punto. |

Score conceptual:

\[
s(q,p) = \mathrm{BERT}_{\mathrm{cls}}\big([q;\,p]\big)
\]

o una proyección \(\sigma(W h_{[CLS]})\).

---

## 4. Explicación detallada del trabajo

### Idea central

Los rankeadores neurales previos a BERT ya existían, pero Nogueira y Cho muestran que un BERT fine-tuneado sobre pares query–passage produce mejoras notables en re-ranking, estableciendo un baseline que dominó MS MARCO y derivados durante años.

### Cómo funciona

1. Recuperar top-\(N\) pasajes con BM25 (u otro).
2. Para cada pasaje, ejecutar BERT sobre la concatenación con la query.
3. Ordenar por score BERT.
4. Entregar top-\(k\) al usuario o al lector/generador.

### Aportes principales

- Demostración clara del poder de **transformers en IR** (passage ranking).
- Patrón industrial **retrieve → BERT rerank** aún vigente en RAG (a veces con cross-encoders más chicos o destilados).
- Base para trabajos posteriores (duoBERT, multi-stage, etc.).

### Experimentos típicos

- MRR@10 y métricas MS MARCO.
- Comparación contra baselines neurales no-BERT.
- Análisis de profundidad de re-ranking (cuántos candidatos re-scorar).

### Relación con reducción de tokens / RAG

En ElMisio / AnteProyecto, el re-ranker es una **estrategia de selección**:

- Sin re-rank: se mandan al LLM los top-10 del dual-encoder (más ruido, más tokens inútiles).
- Con re-rank: se mandan top-3–5 de alta precisión → **menos tokens** y mejor *Context Precision*.

Es exactamente el rol que el borrador de `main.tex` atribuye erróneamente a “xRAG”. La cita correcta para cross-encoder re-ranking es esta (`nogueira2019passage`), complementada por `humeau2020poly` / `khattab2020colbert` según el punto del espectro eficiencia–efectividad.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

- **Sección 5.4** — reemplazar o matizar el ítem “xRAG (Cross-Encoder Re-Ranking)” con re-ranking BERT + cita `\cite{nogueira2019passage}`.
- **Sección 5.3** — pipeline retrieve → rerank → generate.
- **Sección 6** — módulo opcional en LangChain (`CrossEncoder` / re-rankers de Hugging Face).

**Idea del texto actual que complementa:** el bullet de xRAG descrito como cross-encoder. Hay que **separar**:

1. Re-ranking cross-encoder → Nogueira & Cho.
2. Late interaction → ColBERT.
3. xRAG real → Cheng et al. (`cheng2024xrag`).

**Texto sugerido:**

> Una vía para reducir el volumen de contexto inyectado al LLM consiste en reordenar los fragmentos recuperados con un *cross-encoder* basado en BERT, en la línea de Nogueira y Cho \cite{nogueira2019passage}, y conservar únicamente los de mayor puntuación. Este mecanismo mejora la precisión del contexto a costa de un cómputo adicional acotado al *top-N* inicial, y debe distinguirse tanto de la interacción tardía tipo ColBERT \cite{khattab2020colbert} como de la compresión xRAG \cite{cheng2024xrag}. En el prototipo modular, el re-ranking se implementa como etapa opcional previa a las técnicas de poda o compresión.

**Complementa a:**

| Key | Por qué |
|-----|---------|
| `humeau2020poly` | Ya citado en el borrador en el bullet xRAG; Nogueira es el cross-encoder clásico. |
| `khattab2020colbert` | Alternativa más eficiente. |
| `cheng2024xrag` | Corrección terminológica. |
| `karpukhin2020dpr` / `reimers2019sentence` | Stage-1 denso antes del re-rank. |

---

## 6. Función que cumple

- Fundamentar **cross-encoder re-ranking** con la cita histórica adecuada.
- Justificar reducción de tokens por **mejor selección del top-k**.
- Contrastar costo/calidad vs dual-encoder y ColBERT.
- Corregir la atribución errónea de “xRAG = cross-encoder” en `main.tex`.
- Apoyar el diseño modular del prototipo (flag `use_reranker`).
- Relacionar con Context Precision en RAGAS (5.5).

---

## 7. Relación con ElMisio y el objetivo de reducción de tokens

Ejemplo de consulta: “¿Qué documentación necesito para el permiso X?”. Stage-1 puede devolver chunks de permisos parecidos. El cross-encoder BERT compara *la pregunta completa* con *cada chunk* y prioriza el permiso correcto.

Impacto en costo API:

- Re-rankear 20 chunks en CPU/GPU local (o inference barata) puede ser más económico que enviar 20 chunks al LLM comercial.
- Luego se envían 3 chunks → ahorro neto de tokens de prompt.

Riesgo: modelos cross-encoder en inglés; hay que validar en español administrativo o usar un cross-encoder multilingüe fine-tuneado/evaluado sobre preguntas de ElMisio.

---

## 8. Matices, riesgos y decisión

### Malentendidos a evitar

- Citarlo como paper de conferencia peer-reviewed sin evidencia: es **preprint arXiv**.
- Confundirlo con SBERT o con xRAG.
- Asumir que “más re-ranking” siempre baja costos: si \(N\) es enorme o no se reduce \(k\) final, solo suma latencia.
- Ignorar límites de longitud de BERT (512 tokens) al concatenar query+passage: chunks de PDF muy largos deben truncarse o pre-segmentarse.

### Decisión sugerida

**Incluir con matiz:** sí, como referencia canónica de cross-encoder re-ranking, etiquetando el carácter preprint y corrigiendo el bullet de xRAG en el texto.

**Confianza:** Alto sobre el contenido e influencia; **Medio-Alto** sobre “formalidad bibliográfica” (preprint vs journal/proceedings). Transparencia = buena práctica en el AnteProyecto.

### Nota bibliográfica obligatoria (preprint)

A diferencia de DPR, SBERT, ColBERT, FiD, Selective Context o LongLLMLingua, esta entrada se cita como **arXiv preprint 1901.04085**. Eso no le quita influencia histórica (es un clásico de re-ranking con BERT), pero el AnteProyecto debe:

1. Declarar el carácter preprint en el marco teórico o en la bibliografía.
2. No inventar un DOI de conferencia inexistente en el `.bib` actual.
3. Apoyarse, si se desea mayor “peso peer-reviewed”, en trabajos posteriores de re-ranking que sí estén en actas, manteniendo a Nogueira & Cho como origen del patrón monoBERT.

### Integración LangChain / prototipo

- Stage-1: FAISS top-N (N=20–50).
- Stage-2: cross-encoder (`sentence-transformers` CrossEncoder o equivalente) → top-k (k=3–5).
- Stage-3 opcional: LongLLMLingua / Selective Context.
- Bitácora: latencia stage-2, tokens finales, RAGAS, costo API.

Regla de decisión económica: si el costo de re-rankear N pasajes localmente es menor que enviar (N−k) pasajes al LLM, el módulo se justifica también en el modelo de overhead (sección 5.5).

