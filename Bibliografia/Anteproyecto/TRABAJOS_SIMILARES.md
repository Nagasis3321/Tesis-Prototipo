# Trabajos similares — duplicación bibliográfica (recomendación del director)

Este documento responde a: **“duplicar las referencias bibliográficas, agregar trabajos similares o parecidos”**.

No es otra lista temática suelta: es un **emparejamiento 1→N**. Para cada referencia **ya usada** (o prevista) en el AnteProyecto, se propone al menos un **trabajo similar** que:

- trata el **mismo problema / misma familia técnica**,
- se puede citar en la **misma sección**,
- permite al lector ver que el tema está **respaldado por más de una fuente**.

**Cómo usarlo**

1. Buscá la fila de la referencia que ya tenés.
2. Abrí la ficha del **similar** (hipervínculo).
3. Verificá existencia con el checklist de la ficha.
4. En el texto, citá ambos juntos: *“…\cite{existente,similar}…”* o en frases paralelas (“en la misma línea…”, “de modo análogo…”).

BibTeX de los **nuevos** similares: [`referencias_similares.bib`](referencias_similares.bib)  
(Los que ya estaban en [`referencias_adicionales.bib`](referencias_adicionales.bib) se reutilizan.)

---

## Tabla maestra: Existente → Similar(es)

| # | Ya en el proyecto (o citada en `main.tex`) | Tema | Trabajo(es) similar(es) | Ficha / links | Sección | Por qué son “parecidos” | Diferencia clave |
|---|--------------------------------------------|------|-------------------------|---------------|---------|-------------------------|------------------|
| 1 | `vaswani2017attention` | Transformer / atención | `brown2020language` (GPT-3) | [ficha](documentacion/brown2020language.md) · [arXiv](https://arxiv.org/abs/2005.14165) | §5.1 | Escala el paradigma Transformer a LLMs few-shot | Vaswani = arquitectura; Brown = modelo a escala + uso |
| 2 | `chowdhery2022palm` | LLM foundation a escala | `touvron2023llama` (LLaMA) | [ficha](documentacion/touvron2023llama.md) · [arXiv](https://arxiv.org/abs/2302.13971) | §5.1 | Otro foundation model de gran escala; misma familia de discurso | PaLM cerrado Pathways; LLaMA abierto/eficiente |
| 3 | `sennrich2016neural` | Tokenización subword (BPE) | `kudo2018sentencepiece` | [ficha](documentacion/kudo2018sentencepiece.md) · [ACL](https://aclanthology.org/D18-2012/) | §5.2 Token | Implementa/opera BPE (+ unigram) como tokenizer end-to-end | Sennrich = algoritmo BPE; SentencePiece = herramienta + pipeline |
| 4 | `press2021train` / `press2022alibi` | Extrapolación de longitud | `su2021roformer` (RoPE) | [ficha](documentacion/su2021roformer.md) · [arXiv](https://arxiv.org/abs/2104.09864) · + [press2022alibi](documentacion/press2022alibi.md) | §5.2 Context window | Ambos atacan posiciones/longitud en Transformers | ALiBi = bias lineal; RoPE = rotaciones |
| 5 | `liu2024lost` *(biblio pegada / a unificar)* | Sesgo de posición / long context | `xiao2023efficient` (Attention Sinks) | [ficha](documentacion/xiao2023efficient.md) · [arXiv](https://arxiv.org/abs/2309.17453) | §5.2 | Fenómenos de atención en contextos largos | Lost-in-middle = U-shape; sinks = tokens iniciales ancla |
| 6 | `lewis2020retrieval` | RAG fundacional | `guu2020realm`, `izacard2021fid` | [REALM](documentacion/guu2020realm.md) · [FiD](documentacion/izacard2021fid.md) | §5.3 | Misma familia retrieval + generación | REALM = pretrain; FiD = fusión en decoder; Lewis = RAG clásico |
| 7 | `gao2023ragsurvey` *(biblio pegada)* | Survey RAG | *(usar como ancla; complementar con línea histórica REALM→RAG→FiD)* | — | §5.3 | Contexto de panorama | Survey vs papers de método |
| 8 | `goyal2020unified` *(citada para Summarization)* | Resumen / condensación | `lewis2020bart` + `sarthi2024raptor` | [BART](documentacion/lewis2020bart.md) · [RAPTOR](documentacion/sarthi2024raptor.md) | §5.4 Summarization | **BART** es el par correcto de resumen seq2seq; RAPTOR resume jerárquicamente para RAG | `goyal2020unified` es diálogo, no el paper típico de summarization |
| 9 | `asai2023learning` *(citada para Semantic Pruning)* | Selección / poda de contexto | `li2023selective` + `asai2024selfrag` | [Selective](documentacion/li2023selective.md) · [Self-RAG](documentacion/asai2024selfrag.md) | §5.4 Pruning | Misma intención: no mandar todo el contexto al LLM | Selective = poda por info; Self-RAG = retrieve+critique |
| 10 | `humeau2020poly` | Arquitecturas de retrieval / late interaction | `khattab2020colbert`, `nogueira2019passage` | [ColBERT](documentacion/khattab2020colbert.md) · [Nogueira](documentacion/nogueira2019passage.md) | §5.4 re-ranking | Ranking fino de pasajes con interacción query–documento | Poly-encoders vs ColBERT late interaction vs cross-encoder BERT |
| 11 | `cheng2024xrag` *(biblio pegada; mal descrito en texto)* | Compresión extrema de contexto | `ge2024icae` (ICAE) | [ficha](documentacion/ge2024icae.md) · [OpenReview](https://openreview.net/forum?id=uREj4ZuGJE) · [arXiv](https://arxiv.org/abs/2307.06945) | §5.4 | Comprimir contexto a representaciones/slots compactos | xRAG ≈ 1 token; ICAE ≈ memory slots (p.ej. 4×) |
| 12 | `jiang2023llmlingua` / `xu2024recomp` | Compresión de prompts | `jiang2024longllmlingua`, `pan2024llmlingua2`, `li2023selective` | [LongLLMLingua](documentacion/jiang2024longllmlingua.md) · [LLMLingua-2](documentacion/pan2024llmlingua2.md) | §5.4 | Misma familia: reducir tokens del prompt manteniendo utilidad | Variants: long-context / task-agnostic / selective |
| 13 | `long2023longrag` / `jiang2024longrag` | RAG + contexto largo | `xu2024retrievalmeets` | [ficha](documentacion/xu2024retrievalmeets.md) · [arXiv](https://arxiv.org/abs/2310.03025) | §5.4 LongRAG | Compara/combina retrieval vs extender ventana | Enfoque NVIDIA ICLR 2024 vs LongRAG del texto |
| 14 | `liu2023chunking` | Chunking / segmentación | `gunther2024late`, `sarthi2024raptor` | [Late Chunking](documentacion/gunther2024late.md) · [RAPTOR](documentacion/sarthi2024raptor.md) | §5.3 Indexación | Cómo partir y representar documentos para retrieval | Late chunking vs árbol de resúmenes |
| 15 | `es2024ragas` | Evaluación automática RAG | `ru2024ragchecker` + `saadfalcon2024ares` | [RAGChecker](documentacion/ru2024ragchecker.md) · [ARES](documentacion/saadfalcon2024ares.md) | §5.5 | Frameworks de evaluación RAG (métricas de retrieval+generación) | RAGAS vs RAGChecker (claim-level) vs ARES |
| 16 | `johnson2019billion` | Búsqueda por similitud / ANN | `malkov2018efficient` (HNSW) | [ficha](documentacion/malkov2018efficient.md) · [arXiv](https://arxiv.org/abs/1603.09320) · [IEEE](https://doi.org/10.1109/TPAMI.2018.2889473) | §6 | Algoritmos de vecinos cercanos aproximados en índices vectoriales | FAISS = biblioteca/GPU; HNSW = grafo (usado también en FAISS) |
| 17 | `chase2022langchain` | Orquestación RAG en software | *(par práctico)* LlamaIndex docs — ver nota abajo | — | §6 | Mismo rol: frameworks de apps LLM+RAG | No es paper peer-reviewed; citar como software si se incluye |
| 18 | `likert1932technique` | Escala de actitudes / eval cualitativa | *(mantener + justificar en metodología; el “similar” aquí es metodológico, no NLP)* | — | §6 Eval cualitativa | Escalas de percepción de usuarios | No forzar un paper NLP artificial |

---

## Pares prioritarios para “duplicar” ya (acción concreta)

Si el director pidió **duplicar** lo ya citado, estos son los pares mínimos a agregar primero:

| Existente en `main.tex` hoy | Agregar como similar | Acción en el texto |
|-----------------------------|----------------------|--------------------|
| `vaswani2017attention` | `brown2020language` | Tras Transformer, una oración sobre LLMs few-shot |
| `sennrich2016neural` | `kudo2018sentencepiece` | Token: BPE y herramientas modernas (SentencePiece) |
| `press2021train` | `press2022alibi` + `su2021roformer` | Unificar cita ALiBi (ICLR) y contrastar con RoPE |
| `lewis2020retrieval` | `guu2020realm` o `izacard2021fid` | “En la misma línea de retrieval-augmented…” |
| `goyal2020unified` | **`lewis2020bart`** (recomendado) | Corregir ancla de Summarization |
| `asai2023learning` | `li2023selective` | Anclar Semantic Pruning a poda/compresión real |
| `humeau2020poly` | `khattab2020colbert` o `nogueira2019passage` | Re-ranking / late interaction |
| `long2023longrag` | `xu2024retrievalmeets` | Long context vs retrieval |
| `es2024ragas` | `ru2024ragchecker` o `saadfalcon2024ares` | Evaluación RAG |
| `liu2023chunking` | `sarthi2024raptor` o `gunther2024late` | Chunking |

Si además usás el bloque BibTeX pegado (LLMLingua, xRAG, RECOMP, FAISS, etc.):

| Existente (biblio pegada) | Similar a agregar |
|---------------------------|-------------------|
| `jiang2023llmlingua` | `jiang2024longllmlingua`, `pan2024llmlingua2` |
| `xu2024recomp` | `li2023selective` / familia LLMLingua |
| `cheng2024xrag` | `ge2024icae` |
| `johnson2019billion` | `malkov2018efficient` |
| `liu2024lost` | `xiao2023efficient` |
| `chowdhery2022palm` | `touvron2023llama` |

---

## Cómo citar un “trabajo similar” (plantilla)

> …como muestra el trabajo seminal de … \cite{existente}. En la misma línea, … \cite{similar} propone un enfoque análogo orientado a …, lo que refuerza la validez de considerar esta familia de técnicas en el caso ElMisio.

Evitar: citar el similar como si fuera el mismo paper o copiar abstracts sin contrastar diferencias.

---

## Archivos relacionados

- Listado temático (inclusiones posibles): [`LISTADO_POSIBLES_INCLUSIONES.md`](LISTADO_POSIBLES_INCLUSIONES.md)
- Selección personal del autor: [`Listados_a_Incluir`](Listados_a_Incluir)
- Fichas: [`documentacion/`](documentacion/)
- BibTeX similares nuevos: [`referencias_similares.bib`](referencias_similares.bib)
- BibTeX adicionales previos: [`referencias_adicionales.bib`](referencias_adicionales.bib)
