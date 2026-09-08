# malkov2018efficient — Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs (HNSW)

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `johnson2019billion` (FAISS) | Ambos son pilares de **búsqueda por similitud / nearest neighbors a gran escala**, indispensables en retrieval denso: dado el embedding de la consulta, hallar los vectores (chunks) más cercanos. En §6 del AnteProyecto, FAISS es la librería del prototipo; HNSW es el **algoritmo de grafo** que FAISS (y otras libs) exponen como índice. | **FAISS** es la **biblioteca/plataforma** de similitud (CPU/GPU, muchos tipos de índice). **HNSW** es el **algoritmo** de grafos jerárquicos navegables (IEEE TPAMI / arXiv) que implementa búsqueda aproximada eficiente; se usa *dentro* de FAISS (`IndexHNSW*`) y en otros motores. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `malkov2018efficient` |
| **Título** | Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs |
| **Acrónimo** | **HNSW** |
| **Autores** | Yu A. Malkov, D. A. Yashunin |
| **Año** | 2018 (revista); preprint arXiv 2016 |
| **Venue** | IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI), 2018 |
| **arXiv** | [https://arxiv.org/abs/1603.09320](https://arxiv.org/abs/1603.09320) (arXiv:1603.09320) |
| **DOI** | Verificar en IEEE Xplore a partir del título/autores (TPAMI 2018) |

### Checklist de verificación

1. Abrir arXiv `1603.09320` y confirmar título HNSW / Hierarchical Navigable Small World.
2. Verificar autores Malkov & Yashunin.
3. Confirmar publicación formal **IEEE TPAMI 2018** (no quedarse solo en el preprint si el `.bib` apunta a la revista).
4. Relacionar con FAISS: documentación de índices HNSW en Faiss.
5. No confundir HNSW con el paper FAISS (`johnson2019billion`).

### Peer-reviewed vs preprint

**Peer-reviewed.** IEEE TPAMI 2018 (arXiv histórico 1603.09320).

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

**HNSW** (*Hierarchical Navigable Small World*) es un algoritmo de **búsqueda aproximada de vecinos más cercanos (ANN)** basado en un **grafo jerárquico** con propiedades de small-world. Construye capas de enlaces que permiten “entrar” desde nodos de grado alto/coarse y descender a capas más densas para refinar vecinos.

En RAG denso, HNSW responde: *¿cómo encuentro rápido los chunks cuyo embedding se parece al de la pregunta?*

### Qué NO es

- **No** es FAISS (`johnson2019billion`): FAISS es la librería; HNSW es un algoritmo indexable en FAISS.
- **No** es un modelo de embeddings (SBERT/E5): HNSW indexa vectores ya calculados.
- **No** es re-ranking cross-encoder.
- **No** es una técnica de reducción de tokens: acelera retrieval; el ahorro de tokens viene de recuperar menos/mejor y comprimir después.
- **No** garantiza recall perfecto: es **aproximado** (ANN), con trade-off velocidad/recall.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Nearest neighbor search** | Hallar los vectores más cercanos a una query. |
| **ANN** | Aproximado: no examina todo el espacio. |
| **Embedding** | Vector denso de consulta/pasaje. |
| **Similitud coseno / L2** | Métricas típicas en índices. |
| **FAISS** | Librería que implementa HNSW y otros índices (`johnson2019billion`). |
| **Grafo small-world** | Caminos cortos entre nodos con enlaces locales + atajos. |
| **efConstruction / efSearch / M** | Hiperparámetros típicos de HNSW (calidad vs velocidad/memoria). |
| **Recall@k** | Fracción de vecinos verdaderos recuperados. |
| **Chunk / pasaje** | Unidad indexada en ElMisio. |
| **RAG** | Retrieval + generación (`lewis2020retrieval`). |

---

## 4. Explicación detallada del trabajo

### Problema

La búsqueda exacta de vecinos en millones de vectores es costosa. Hace falta ANN con alto recall y baja latencia.

### Idea HNSW

1. Construir un grafo multicapa.
2. La capa superior permite navegación rápida/coarse.
3. Se desciende de capa en capa refinando vecinos.
4. Resultado: consulta sublineal empírica con buen recall.

### Encaje con FAISS en el prototipo

```text
PDF trámites → chunking → embeddings → índice FAISS (p.ej. HNSW)
                                              ↑
                                      algoritmo Malkov & Yashunin
```

Citar **ambos** es correcto y pedagógico: Johnson et al. = stack; Malkov et al. = algoritmo.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§6 FAISS / indexación** (también refuerzo en §5.3 retrieval) — como **trabajo similar / algoritmo usado dentro de FAISS** respecto a `johnson2019billion`.

### Qué complementa

Profundiza la caja negra “usamos FAISS”. Dialoga con DPR/SBERT/E5 (quién genera vectores).

### Texto sugerido (citar como trabajo similar)

```latex
La etapa de recuperación densa del prototipo utiliza FAISS \cite{johnson2019billion} para indexar embeddings de fragmentos documentales.
Como trabajo similar y fundamento algorítmico, la búsqueda aproximada basada en grafos HNSW \cite{malkov2018efficient} ---implementada entre los tipos de índice disponibles en FAISS y en otras bibliotecas--- explica cómo se obtienen vecinos cercanos con alto recall a baja latencia.
Esta precisión/eficiencia del \emph{top-k} es condición previa a las estrategias de reducción de tokens: comprimir un contexto mal recuperado no corrige la evidencia faltante.
```

### Refs existentes relacionadas

`johnson2019billion`, `karpukhin2020dpr`, `reimers2019sentence`, `lewis2020retrieval`.

---

## 6. Función que cumple

1. Gemelo algorítmico de FAISS en §6.
2. Evitar citar solo la librería sin el método ANN.
3. Explicitar trade-offs de índices aproximados.
4. Cumplir duplicación bibliográfica de trabajos similares.

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio indexa documentos de trámites (~45k tokens de corpus) en FAISS.

- HNSW afecta **latencia y recall del retrieval**, no el conteo de tokens del LLM directamente.
- Indirectamente: mejor top-k → se pueden inyectar **menos** chunks con igual utilidad → menos tokens.
- Tras HNSW, siguen actuando pruning/summarization/compresión.

**Práctica:** documentar tipo de índice FAISS (Flat vs HNSW) y métrica (coseno/IP/L2).

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** a FAISS en §6 (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta.**

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Decir “HNSW = FAISS” | Son capas distintas. |
| Índice Flat en prototipo | Si el corpus es chico, puede usarse Flat; igual se cita HNSW como método estándar escalable. |
| Hiperparámetros opacos | Mencionar que existen y afectan recall. |
| Año arXiv vs TPAMI | Preferir cita TPAMI 2018 en `.bib` formal. |
| Confundir con clustering IVF | Otros índices FAISS no son HNSW. |

### Frase de cierre

> Usar `malkov2018efficient` para decir: “HNSW es el algoritmo ANN gemelo detrás de muchos índices FAISS; lo citamos como trabajo similar en §6”.
