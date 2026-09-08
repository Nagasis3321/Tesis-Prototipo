# Mapa de relevancia temática — referencias adicionales

Agrupación de las 20 entradas de `referencias_adicionales.bib` según los ejes del AnteProyecto (LLM + RAG + reducción de tokens + evaluación + prototipo ElMisio).

---

## 1. Fundamentos LLM / ventana de contexto

| Key | Aporte breve |
|-----|--------------|
| `press2022alibi` | Extrapolación de longitud (ALiBi) y costo de contextos largos; ancla teórica de la *context window*. |

*Relacionado ya en el proyecto:* `vaswani2017attention`, `sennrich2016neural`, `chowdhery2022palm`, `liu2024lost`.

---

## 2. RAG clásico y evolución arquitectónica

| Key | Aporte breve |
|-----|--------------|
| `guu2020realm` | Preentrenamiento con retrieval (precursor RAG). |
| `izacard2021fid` | Fusion-in-Decoder: fusión de muchos pasajes en generación. |
| `ram2023incontext` | RALM in-context sin modificar el LM (apto para APIs). |
| `shi2024replug` | RAG sobre LLM caja negra; prepend + ensamble. |
| `asai2024selfrag` | Recuperación y crítica adaptativas (Self-RAG). |
| `yan2024crag` | Corrección del retrieval y filtrado de contexto irrelevante. |
| `jeong2024adaptive` | Selección de estrategia según complejidad de la consulta. |

*Relacionado ya en el proyecto:* `lewis2020retrieval`, `gao2023ragsurvey`, `jiang2024longrag`.

---

## 3. Compresión de prompts / reducción de tokens

| Key | Aporte breve |
|-----|--------------|
| `li2023selective` | Selective Context: poda por autoinformación. |
| `jiang2024longllmlingua` | Compresión *question-aware* en contextos largos. |
| `pan2024llmlingua2` | Compresión extractiva *task-agnostic* y de baja latencia. |
| `sarthi2024raptor` | Resúmenes jerárquicos (árbol) como forma de condensar conocimiento. |

*Relacionado ya en el proyecto:* `jiang2023llmlingua`, `xu2024recomp`, `cheng2024xrag`.

---

## 4. Embeddings, retrieval denso y re-ranking

| Key | Aporte breve |
|-----|--------------|
| `karpukhin2020dpr` | Dual-encoder denso (DPR) para QA/RAG. |
| `reimers2019sentence` | Sentence-BERT y similitud coseno. |
| `wang2022e5` | Embeddings E5 de alto rendimiento en BEIR/MTEB. |
| `khattab2020colbert` | Late interaction (ColBERT) para ranking eficiente. |
| `nogueira2019passage` | Cross-encoder BERT para re-ranking de pasajes. |

*Relacionado ya en el proyecto:* `johnson2019billion` (FAISS), `humeau2020poly` (poly-encoders / late interaction conceptual).

---

## 5. Chunking e indexación

| Key | Aporte breve |
|-----|--------------|
| `gunther2024late` | Late chunking: embeddings de chunk con contexto documental completo. |
| `sarthi2024raptor` | Chunks + clustering + resumen recursivo (también compresión). |

*Uso en el documento:* sección *Fase de Indexación: Segmentación (Chunking)* y análisis volumétrico del DataSet ElMisio.

---

## 6. Evaluación de RAG y calidad de generación

| Key | Aporte breve |
|-----|--------------|
| `saadfalcon2024ares` | Framework ARES (contexto, faithfulness, relevancia). |
| `zhang2020bertscore` | BERTScore como métrica semántica complementaria. |

*Relacionado ya en el proyecto:* `es2024ragas`, `likert1932technique` (evaluación cualitativa).

---

## 7. Herramientas / prototipo (APIs, LangChain, FAISS)

Estas refs no son “librerías”, pero **justifican decisiones de diseño** del prototipo Python (API black-box, retrieval prepend, embeddings, re-ranking):

| Key | Por qué encaja con Herramientas / Metodología |
|-----|-----------------------------------------------|
| `shi2024replug` | Uso de Groq/OpenAI como LLM congelado + retrieval externo. |
| `ram2023incontext` | Pipeline modular sin fine-tuning del generador. |
| `karpukhin2020dpr` + `wang2022e5` + `reimers2019sentence` | Elección de embeddings / retriever denso + FAISS. |
| `nogueira2019passage` / `khattab2020colbert` | Módulo opcional de re-ranking antes del prompt. |
| `pan2024llmlingua2` / `li2023selective` | Módulos de compresión plug-and-play. |

*Relacionado ya en el proyecto:* `chase2022langchain`, `johnson2019billion`.

---

## Diagrama rápido (flujo del AnteProyecto → refs)

```text
Documentos ElMisio (PDF)
        │
        ▼
  Chunking / Indexación ── gunther2024late, sarthi2024raptor
        │
        ▼
  Embeddings + Vector DB ── reimers2019sentence, wang2022e5, karpukhin2020dpr
        │
        ▼
  Retrieval (+ re-rank) ─── nogueira2019passage, khattab2020colbert
        │
        ▼
  Reducción de tokens ───── li2023selective, jiang2024longllmlingua,
                            pan2024llmlingua2, yan2024crag, asai2024selfrag,
                            jeong2024adaptive
        │
        ▼
  LLM vía API (prompt) ──── ram2023incontext, shi2024replug, press2022alibi
        │
        ▼
  Evaluación ────────────── saadfalcon2024ares, zhang2020bertscore
                            (+ es2024ragas ya existente)
```

Línea histórica RAG (marco teórico): `guu2020realm` → `lewis2020retrieval` (existente) → `izacard2021fid` → variantes adaptativas/correctivas (`asai2024selfrag`, `yan2024crag`, `jeong2024adaptive`).
