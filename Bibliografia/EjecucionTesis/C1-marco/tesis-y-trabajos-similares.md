# Trabajos similares = comparar técnicas de compresión

**Criterio (pedido explícito):** un trabajo es *similar* si toma un dataset (cualquier dominio) y **compara el rendimiento de múltiples técnicas de compresión de contexto** para sistemas RAG / long-context, con tabla técnica × métrica.

No basta un chatbot RAG institucional. Un ayuntamiento o un Nachabot **no** son el experimento de ElMisio si no contrastan truncate vs LLMLingua vs resumen vs pruning sobre las mismas queries.

Citas en [`catalogo.yaml`](catalogo.yaml). Chatbots RAG (producto, no experimento S5): ver la sección final.

---

## A. Estudios comparativos (los más cercanos)

Estos son el análogo metodológico: **mismo banco de pruebas, varias técnicas, informe de trade-off**.

| Trabajo | Dataset | Técnicas que compara | Qué se parece | Qué no es ElMisio |
|---------|---------|----------------------|---------------|-------------------|
| [`jha2024characterizing`](https://arxiv.org/abs/2407.08892) Jha et al., ICML 2024 WS ES-FoMo | LongBench: NarrativeQA, Qasper, HotpotQA, 2Wiki, MuSiQue, GovReport, QMSum, MultiNews | **Extractivo** vs **abstractivo** vs **token pruning**; query-aware vs query-agnostic. Incluye RECOMP, LongLLMLingua, Selective Context, rerank | Protocolo idéntico en espíritu: familias S5 sobre el mismo contexto, métrica de calidad vs ratio. Hallazgo: extractivo suele ganar; el pruning por tokens a menudo pierde | Benchmark académico inglés, no 8 PDFs de trámites; no Likert; no Groq institucional |
| [`li2025empiricalpc`](https://arxiv.org/abs/2505.00019) Zhang, Li, Lan et al. | 13 datasets (LongBench, news, GSM8K, BBH, VQA…) | 6 métodos (Selective Context, LLMLingua, LongLLMLingua, LLMLingua-2, SCRL, KiS) | Pregunta “¿cuál comprime mejor?” + efecto en **alucinaciones** (relevante a trámites) | APIs GPT/Claude, no ElMisio; multimodal fuera de alcance |
| [`zhang2025pctoolkit`](https://arxiv.org/abs/2403.17411) + [`repo_pctoolkit`](https://github.com/3DAgentWorld/Toolkit-for-Prompt-Compression) | LongBench, GSM8K, BBH, summarization | Los mismos 6, interfaz unificada | Artefacto reproducible: *plug-and-play* de compresores, datasets y métricas (como el `compare` del prototipo) | No es un caso institucional; no ficha ciega |
| [`wang2024bestrag`](https://aclanthology.org/2024.emnlp-main.981/) Wang et al., EMNLP 2024 | NQ, TriviaQA, HotpotQA | RECOMP vs LongLLMLingua (módulo de summarization/compresión dentro de un barrido de “best practices” RAG) | Mismo tipo de tabla S5 sobre QA; recomienda RECOMP; LongLLMLingua generaliza mejor sin train in-domain | Barrido de todo el pipeline RAG, no solo S5; no Likert; no trámites |
| [`verma2024contextualsurvey`](https://arxiv.org/abs/2409.13385) Verma 2024 | panorama | Taxonomía de compresión contextual en RAG | Mapa del campo (complementa el survey de prompt compression de Li) | Preprint; no experimento propio |

Dataset canónico de casi todos: [`bai2023longbench`](https://aclanthology.org/2024.acl-long.172/) (ACL 2024). El TFC **no** usa LongBench: usa la KB ElMisio (C4).

---

## B. Papers de método con tabla vs baselines (similar parcial)

No son “solo un método”: en la sección experimental **corren varias técnicas sobre el mismo split**. Sirven para citar el diseño de tabla, no como TFC hermano.

| Trabajo | Dataset típico | Vs qué |
|---------|----------------|--------|
| [`jiang2024longllmlingua`](https://aclanthology.org/2024.acl-long.91/) | Multi-doc QA (20 docs, Contriever) + LongBench | Selective Context, LLMLingua, retrieval-only |
| [`pan2024llmlingua2`](https://aclanthology.org/2024.findings-acl.57/) | MeetingBank, LongBench, GSM8K | LLMLingua, LongLLMLingua, Selective Context |
| [`xu2024recomp`](https://openreview.net/forum?id=mlJLVigNHp) | NQ, TriviaQA, HotpotQA | Extractivo vs abstractivo vs documentos enteros vs oráculo |
| [`yoon2024compact`](https://aclanthology.org/2024.emnlp-main.1194/) | HotpotQA, MuSiQue, 2Wiki, NQ, TriviaQA | AutoCompressor, LongLLMLingua, RECOMP extractivo |
| [`luo2025attncomp`](https://aclanthology.org/2025.findings-emnlp.449/) | HotpotQA, 2Wiki, MuSiQue | RECOMP, CompAct, LongLLMLingua, EXIT, Provence |
| [`yun2026itercomp`](https://aclanthology.org/2026.acl-long.1559/) | HotpotQA, 2Wiki, MuSiQue | LLMLingua, LongLLMLingua, LLMLingua-2, RECOMP, Selective Context, R2C |
| [`li2023selective`](https://aclanthology.org/2023.emnlp-main.391/) | Varios | Baseline de poda; los demás lo usan como rival |
| [`yang2023prca`](https://aclanthology.org/2023.emnlp-main.36/) | RAG-QA caja negra | Adapter abstractivo; baseline en Jha 2024 |

---

## C. Qué **no** entra en “trabajo similar” (con este criterio)

Los chatbots RAG de ayuntamiento, universidad o INDECOPI (`rodriguez2026ayuntamiento`, `tafur2025nachabot`, `marroquin2024indecopi`, UBA, UPM, etc.) comparan a veces **LLM vs LLM** o **fine-tune vs RAG**. No comparan **compresores S5**. Quedan como *aplicaciones RAG*, no como réplica del experimento.

Turrini 2025 (Unimore) y Teklehaimanot 2025 (KTH) comparan **chunking / VectorRAG vs GraphRAG** + RAGAS: cerca de C3/C5, **no** de S5.

---

## Hueco que cubre ElMisio

Nadie en A–B hace **las tres cosas juntas**:

1. Dataset de **trámites institucionales** versionado (8 PDFs, C4).
2. Mismo `CandidateSet` (S4 fijo) × ≤3 ramas S5 (truncate, rerank+n, LLMLingua-2, summary, pruning).
3. Métricas de paper **más** Likert ciego sobre Groq caja negra.

Jha / PCToolkit / LongLLMLingua son la plantilla de **cómo reportar** la tabla técnica × métrica. ElMisio cambia el corpus, el stack (FAISS+BM25+Groq) y el instrumento cualitativo.

## Lectura mínima para el capítulo de relacionados

1. Jha et al. 2024 (caracterización de familias).  
2. Wang et al. 2024 (RECOMP vs LongLLMLingua en QA; “best practices” RAG).  
3. Zhang et al. 2025 empirical + PCToolkit (6 métodos, alucinaciones).  
4. LongLLMLingua + RECOMP + CompAct (tablas RAG concretas).  
5. Fei et al. 2025 / AttnComp / IterCOMP solo si se discute un método nuevo o latencia.

Qué falta vs qué ya alcanza: [`huecos-bibliografia.md`](huecos-bibliografia.md).
