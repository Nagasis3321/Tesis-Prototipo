# Catálogo C1 — 221 citas distintas

Fuente machine-readable: [`catalogo.yaml`](catalogo.yaml) (regenerar con `_gen_catalogo.py`).
Núcleo de 12 (qué es / qué NO es): [`nucleo-reduccion.md`](nucleo-reduccion.md).
Mapa al prototipo: [`mapa-al-prototipo.md`](mapa-al-prototipo.md).
Tesis similares (comparación): [`tesis-y-trabajos-similares.md`](tesis-y-trabajos-similares.md).

**No cierra C1** en seguimiento: esto es el mapa de relevancia ampliado (criterio: set documentado + URLs). Faltan fichas largas de keys del PDF.

## Cómo contar

- Una fila = un `id` único.
- Un paper y su repo oficial son **dos** citas (ciencia vs artefacto).
- `ya_en_anteproyecto: true` = las 45 keys ya en los `.bib` del Anteproyecto.
- `peer_review`: alto (venue), medio (preprint/demo), na (software/tesis).

| Familia | N |
|---------|---|
| Fundamentos de LLM / Transformer | 10 |
| Tokenización (S2) — solo marco teórico | 2 |
| Arquitectura RAG | 20 |
| Retrieval denso/léxico e índices (S3–S4) | 13 |
| Re-ranking / late interaction | 4 |
| Compresión hard (texto que Groq puede leer) | 20 |
| Compresión soft / embeddings (límite Groq) | 9 |
| Contexto largo y KV-cache (contraste, no S5) | 13 |
| Evaluación (S7) | 11 |
| Benchmarks y datasets | 9 |
| Surveys | 14 |
| Repositorios, bibliotecas y frameworks | 67 |
| Tesis, TFC y trabajos similares | 29 |
| **Total** | **221** |

## Fundamentos de LLM / Transformer (10)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `vaswani2017attention` | paper | 2017 | transversal | [link](https://papers.nips.cc/paper/7181-attention-is-all-you-need) | Arquitectura Transformer del LLM de Groq; base de S6. |
| `chowdhery2022palm` | paper | 2022 | S6 | [link](https://arxiv.org/abs/2204.02311) | Escala y costo de atención; motiva comprimir antes de la API. |
| `brown2020language` | paper | 2020 | S6 | [link](https://arxiv.org/abs/2005.14165) | GPT-3 / in-context learning; similar a Vaswani. |
| `touvron2023llama` | paper | 2023 | S6 | [link](https://arxiv.org/abs/2302.13971) | Foundation abierto; familia del stack Groq/Llama. |
| `wei2022cot` | paper | 2022 | S6 | [link](https://arxiv.org/abs/2201.11903) | CoT alarga prompts; otra razón para comprimir. |
| `devlin2019bert` | paper | 2019 | S4 | [link](https://aclanthology.org/N19-1423/) | BERT: base de cross-encoders y SBERT. |
| `radford2019language` | preprint | 2019 | S5 | [link](https://cdn.openai.com/better-language-models/language_models_are_unsupervised_multitask_learners.pdf) | GPT-2: LM pequeño típico de LLMLingua/Selective Context. |
| `dubey2024llama3` | preprint | 2024 | S6 | [link](https://arxiv.org/abs/2407.21783) | Llama 3: familia servida por Groq. |
| `openai2023gpt4` | preprint | 2023 | S6 | [link](https://arxiv.org/abs/2303.08774) | Juez/API de referencia; Groq es el generador del TFC. |
| `raffel2020t5` | paper | 2020 | S5 | [link](https://jmlr.org/papers/v21/20-074.html) | T5: seq2seq; familia de compresores abstractivos. |

## Tokenización (S2) — solo marco teórico (2)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `sennrich2016neural` | paper | 2016 | S2 | [link](https://aclanthology.org/P16-1162/) | BPE: unidad con la que se miden los ~45k tokens de la KB ElMisio. |
| `kudo2018sentencepiece` | paper | 2018 | S2 | [link](https://aclanthology.org/D18-2012/) | Tokenizer operativo (BPE/unigram) junto a tiktoken. |

## Arquitectura RAG (20)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `lewis2020retrieval` | paper | 2020 | S4 | [link](https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html) | Definición canónica RAG; ElMisio es RAG in-context sobre API. |
| `jiang2024longrag` | preprint | 2024 | S4 | [link](https://arxiv.org/abs/2406.15319) | RAG con unidades largas; no confundir con LongLLMLingua. |
| `asai2024selfrag` | paper | 2024 | S4 | [link](https://openreview.net/forum?id=hSyW5go0v8) | Retrieve-when-needed; exige fine-tune, matiz con Groq congelado. |
| `ram2023incontext` | paper | 2023 | S6 | [link](https://aclanthology.org/2023.tacl-1.75/) | RALM por prepend; exactamente el patrón Groq. |
| `xu2024retrievalmeets` | paper | 2024 | S4 | [link](https://arxiv.org/abs/2310.03025) | Retrieval vs extender ventana; contraste con comprimir. |
| `jeong2024adaptive` | paper | 2024 | S4 | [link](https://aclanthology.org/2024.naacl-long.389/) | Routing por complejidad; ahorra tokens no recuperando. |
| `sarthi2024raptor` | paper | 2024 | S3 | [link](https://openreview.net/forum?id=4wRj9kQjai) | Índice jerárquico de resúmenes; es S3, no S5. |
| `guu2020realm` | paper | 2020 | S4 | [link](https://proceedings.mlr.press/v119/guu20a.html) | Precursor histórico de RAG (REALM). |
| `shi2024replug` | paper | 2024 | S6 | [link](https://aclanthology.org/2024.naacl-long.463/) | RAG sobre LLM black-box: mismo patrón que Groq. |
| `izacard2021fid` | paper | 2021 | S6 | [link](https://aclanthology.org/2021.eacl-main.74/) | Fusion-in-Decoder; no es reducción de tokens. |
| `yan2024crag` | preprint | 2024 | S4 | [link](https://arxiv.org/abs/2401.15884) | CRAG: corrige retrieval de baja calidad. |
| `edge2024graphrag` | preprint | 2024 | S3 | [link](https://arxiv.org/abs/2404.16130) | GraphRAG Microsoft: preguntas globales sobre corpus; costo de índice. |
| `guo2024lightrag` | preprint | 2024 | S3 | [link](https://arxiv.org/abs/2410.05779) | Grafo dual-level más barato que GraphRAG; no es S5. |
| `gutierrez2024hipporag` | paper | 2024 | S4 | [link](https://arxiv.org/abs/2405.14831) | Multi-hop con grafo + PageRank; distinto de comprimir top-k. |
| `jiang2023flare` | paper | 2023 | S4 | [link](https://aclanthology.org/2023.emnlp-main.495/) | FLARE: retrieval activo durante generación; rompe CandidateSet único (C6). |
| `trivedi2023ircot` | paper | 2023 | S4 | [link](https://aclanthology.org/2023.acl-long.557/) | IRCoT: retrieval intercalado; rompe igualdad de candidatos C6. |
| `shao2023iterretgen` | paper | 2023 | S4 | [link](https://aclanthology.org/2023.findings-emnlp.620/) | ITER-RETGEN; mismo matiz C6 que FLARE. |
| `srinivasan2022quill` | paper | 2022 | S4 | [link](https://aclanthology.org/2022.emnlp-industry.50/) | NO es S5: destila un LLM con retrieval a un student corto. |
| `izacard2023atlas` | paper | 2023 | S4 | [link](https://arxiv.org/abs/2208.03299) | RAG few-shot con retriever+LM juntos; contraste: ElMisio no fine-tunea Groq. |
| `khattab2022dsp` | preprint | 2022 | S4 | [link](https://arxiv.org/abs/2212.14024) | Precursor de DSPy; orquestar retrieve+LM sin un RAG monolítico. |

## Retrieval denso/léxico e índices (S3–S4) (13)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `johnson2019billion` | paper | 2019 | S3 | [link](https://doi.org/10.1109/TBDATA.2019.2921572) | Paper de FAISS; ElMisio ya indexa con FAISS. |
| `wang2022e5` | preprint | 2022 | S3 | [link](https://arxiv.org/abs/2212.03533) | Familia E5 de embeddings de retrieval. |
| `gunther2024late` | preprint | 2024 | S3 | [link](https://arxiv.org/abs/2409.04701) | Chunking tardío; no reescribe FAISS de ElMisio en C7. |
| `malkov2018efficient` | paper | 2018 | S3 | [link](https://doi.org/10.1109/TPAMI.2018.2889473) | HNSW (también en FAISS); similar a johnson2019billion. |
| `karpukhin2020dpr` | paper | 2020 | S4 | [link](https://aclanthology.org/2020.emnlp-main.550/) | Dual-encoder denso detrás de índices tipo FAISS. |
| `reimers2019sentence` | paper | 2019 | S3 | [link](https://aclanthology.org/D19-1410/) | SBERT: embeddings oracionales para poda y retrieval. |
| `gao2022hyde` | paper | 2023 | S4 | [link](https://aclanthology.org/2023.acl-long.99/) | HyDE: documento hipotético para retrieval; costo extra de tokens. |
| `izacard2021contriever` | paper | 2022 | S4 | [link](https://aclanthology.org/2022.tacl-1.9/) | Contriever: denso no supervisado; baseline de HyDE. |
| `formal2021splade` | paper | 2021 | S4 | [link](https://arxiv.org/abs/2107.05720) | Sparse learned; complemento a BM25 de ElMisio, no lo sustituye en C7. |
| `chen2024bgem3` | preprint | 2024 | S3 | [link](https://arxiv.org/abs/2402.03216) | BGE-M3: embedder moderno; no reindexar ElMisio salvo C3. |
| `wang2023query2doc` | paper | 2023 | S4 | [link](https://aclanthology.org/2023.emnlp-main.585/) | Expande la query; costo de tokens en S4, no comprime S5. |
| `xiong2021ance` | paper | 2021 | S4 | [link](https://arxiv.org/abs/2007.00808) | ANCE: denso con negativos; línea DPR. |
| `robertson2009bm25` | libro | 2009 | S4 | [link](https://doi.org/10.1561/1500000019) | BM25: pata léxica del híbrido ElMisio. |

## Re-ranking / late interaction (4)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `humeau2020poly` | paper | 2020 | S4 | [link](https://openreview.net/forum?id=HkfPSh05K7) | Arquitectura de scoring; el PDF original la mezcló con xRAG. |
| `nogueira2019passage` | preprint | 2019 | S4 | [link](https://arxiv.org/abs/1901.04085) | Cross-encoder canónico; lo que el PDF llamó XRAG por error. |
| `khattab2020colbert` | paper | 2020 | S4 | [link](https://dl.acm.org/doi/10.1145/3397271.3401075) | Late interaction MaxSim; alternativa al cross-encoder. |
| `santhanam2022colbertv2` | paper | 2022 | S4 | [link](https://aclanthology.org/2022.naacl-main.272/) | ColBERTv2+PLAID; evolución del ColBERT de 2020. |

## Compresión hard (texto que Groq puede leer) (20)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `xu2024recomp` | paper | 2024 | S5 | [link](https://openreview.net/forum?id=mlJLVigNHp) | Summarization extractiva/abstractiva de docs recuperados; ancla S5 ElMisio. |
| `jiang2023llmlingua` | paper | 2023 | S5 | [link](https://aclanthology.org/2023.emnlp-main.825/) | Compresión coarse-to-fine por PPL; compatible con LLM caja negra. |
| `li2023selective` | paper | 2023 | S5 | [link](https://aclanthology.org/2023.emnlp-main.391/) | Selective Context: poda por autoinformación. |
| `jiang2024longllmlingua` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.acl-long.91/) | Question-aware + reordenamiento; prioridad alta ElMisio. |
| `lewis2020bart` | paper | 2020 | S5 | [link](https://aclanthology.org/2020.acl-main.703/) | Ancla de summarization abstractiva (stub summarization). |
| `pan2024llmlingua2` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.findings-acl.57/) | Extractivo task-agnostic; candidato práctico C7. |
| `yoon2024compact` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.emnlp-main.1194/) | Compresión activa query-aware de docs RAG; familia RECOMP. |
| `chuang2024nanocapsulator` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.naacl-long.429/) | Nano-Capsulator: parafraseo a NL; salida textual usable por Groq. |
| `cao2024qgc` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.acl-long.685/) | QGC: compresor guiado por query; familia LongLLMLingua. |
| `jung2024favicomp` | preprint | 2024 | S5 | [link](https://arxiv.org/abs/2409.12468) | Comprime evidencia RAG según familiaridad del LLM. |
| `liskavets2024cpc` | preprint | 2025 | S5 | [link](https://arxiv.org/abs/2409.01227) | CPC: ranking de oraciones por embeddings; cerca del pruning semántico del anteproyecto. |
| `pu2024stylecompress` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.findings-emnlp.851/) | Elige estilo extractivo vs abstractivo; encaje trámites extractivos y Groq. |
| `hwang2025exit` | paper | 2025 | S5 | [link](https://aclanthology.org/2025.findings-acl.253/) | Compresión extractiva de oraciones plug-and-play RAG; compatible con Groq. |
| `xia2025tokenskip` | paper | 2025 | S5 | [link](https://aclanthology.org/2025.emnlp-main.165/) | Comprime tokens de razonamiento (salida), no el contexto RAG; contraste S5 input. |
| `luo2025attncomp` | paper | 2025 | S5 | [link](https://aclanthology.org/2025.findings-emnlp.449/) | Tabla vs RECOMP, CompAct, LongLLMLingua, EXIT, Provence; HotpotQA/2Wiki/MuSiQue. White-box (atención). |
| `yun2026itercomp` | paper | 2026 | S5 | [link](https://aclanthology.org/2026.acl-long.1559/) | Compara LLMLingua, LongLLMLingua, LLMLingua-2, RECOMP, Selective Context, R2C en HotpotQA/2Wiki/MuSiQue. |
| `fei2025ehpc` | paper | 2025 | S5 | [link](https://openreview.net/forum?id=yOs12gdsaL) | Tabla head-to-head vs Selective Context, LLMLingua, LongLLMLingua, LLMLingua-2 en LongBench. |
| `yang2023prca` | paper | 2023 | S5 | [link](https://aclanthology.org/2023.emnlp-main.36/) | Compresor abstractivo para RAG caja negra; se usa como baseline en Jha 2024. |
| `jung2024pcrl` | paper | 2024 | S5 | [link](https://arxiv.org/abs/2308.08758) | PCRL poda tokens discretos sin gradientes del LLM destino; aplicable a Groq. |
| `liu2023tcrallm` | paper | 2023 | S5 | [link](https://aclanthology.org/2023.findings-emnlp.655/) | Compresión de tokens RAG para bajar costo de API comercial; mismo régimen ElMisio. |

## Compresión soft / embeddings (límite Groq) (9)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `cheng2024xrag` | paper | 2024 | S5 | [link](https://openreview.net/forum?id=6pTlXqrO0p) | Compresión a 1 token vía embeddings; NO es re-ranking; Groq no lo admite. |
| `ge2024icae` | paper | 2024 | S5 | [link](https://openreview.net/forum?id=uREj4ZuGJE) | Slots de memoria; similar a xRAG, no plug-and-play Groq. |
| `chevalier2023autocompressor` | paper | 2023 | S5 | [link](https://aclanthology.org/2023.emnlp-main.232/) | AutoCompressor: vectores resumen; exige adaptar el LM (no Groq). |
| `mu2024gist` | paper | 2024 | S5 | [link](https://openreview.net/forum?id=2DtxPCL3T5) | Gist tokens; fine-tune del LLM, incompatible con API caja negra. |
| `wingate2022promptcc` | paper | 2022 | S5 | [link](https://aclanthology.org/2022.findings-emnlp.412/) | Soft prompt por KL; no generaliza sin reentrenar. |
| `li2024500xcompressor` | paper | 2025 | S5 | [link](https://aclanthology.org/2025.acl-long.1219/) | KV de tokens comprimidos; no inyectable en Groq. |
| `rau2024cocom` | preprint | 2024 | S5 | [link](https://arxiv.org/abs/2407.09252) | COCOM: embeddings de contexto para RAG; matiz API. |
| `tan2024lloco` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.emnlp-main.975/) | Compresión offline a embeddings; no es el compare API. |
| `louis2025pisco` | paper | 2025 | S5 | [link](https://aclanthology.org/2025.findings-acl.800/) | Soft compression RAG por destilación; exige fine-tune, Groq no lo permite. |

## Contexto largo y KV-cache (contraste, no S5) (13)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `liu2024lost` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.tacl-1.9/) | Sesgo U-shape: por qué LongLLMLingua reordena documentos. |
| `su2021roformer` | preprint | 2024 | S2 | [link](https://arxiv.org/abs/2104.09864) | RoPE; contraste con ALiBi. |
| `xiao2023efficient` | paper | 2024 | S6 | [link](https://arxiv.org/abs/2309.17453) | StreamingLLM / attention sinks; eficiencia de inferencia, no S5 textual. |
| `press2022alibi` | paper | 2022 | S2 | [link](https://openreview.net/forum?id=R8sQPpGCv0) | ALiBi; extrapolación de longitud. |
| `zhang2023h2o` | paper | 2023 | S6 | [link](https://openreview.net/forum?id=RkRrPp7GKO) | Evicción de KV-cache; NO es compresión textual S5. |
| `li2024snapkv` | preprint | 2024 | S6 | [link](https://arxiv.org/abs/2404.14469) | Compresión de KV sin fine-tune; exige control del runtime (no Groq). |
| `peng2023yarn` | preprint | 2023 | S2 | [link](https://arxiv.org/abs/2309.00071) | Extiende ventana; alternativa a comprimir (C3: no aplica a Groq fijo). |
| `chen2023longlora` | paper | 2024 | S6 | [link](https://arxiv.org/abs/2309.12307) | Fine-tune de contexto largo; fuera de Groq caja negra. |
| `chen2023posinterp` | preprint | 2023 | S2 | [link](https://arxiv.org/abs/2306.15595) | Position Interpolation; mismo matiz que YaRN. |
| `cai2024pyramidkv` | preprint | 2025 | S6 | [link](https://arxiv.org/abs/2406.02069) | Presupuesto KV piramidal; eficiencia de serving, no de factura Groq. |
| `tang2024quest` | paper | 2024 | S6 | [link](https://proceedings.mlr.press/v235/tang24l.html) | Selecciona páginas de KV según la query; no reduce el prompt enviado a la API. |
| `xiao2024duoattention` | paper | 2025 | S6 | [link](https://arxiv.org/abs/2410.10819) | Full KV solo en retrieval heads; ElMisio no controla heads de Llama en Groq. |
| `mohtashami2023landmark` | paper | 2023 | S6 | [link](https://arxiv.org/abs/2305.16300) | Tokens landmark; arquitectura del Transformer, no un reducer textual hacia Groq. |

## Evaluación (S7) (11)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `es2024ragas` | paper | 2024 | S7 | [link](https://aclanthology.org/2024.eacl-demo.16/) | Faithfulness / relevancias; gancho Observer del prototipo. |
| `likert1932technique` | paper | 1932 | S7 | [link](https://psycnet.apa.org/record/1933-01885-001) | Escala 1-5 de testers ciegos del TFC. |
| `saadfalcon2024ares` | paper | 2024 | S7 | [link](https://aclanthology.org/2024.naacl-long.20/) | Jueces LM + PPI; no plug-and-play en el prototipo. |
| `zhang2020bertscore` | paper | 2020 | S7 | [link](https://openreview.net/forum?id=SkeHuCVFDr) | Métrica semántica; pide gold_answer. |
| `ru2024ragchecker` | paper | 2024 | S7 | [link](https://arxiv.org/abs/2408.08067) | Diagnóstico claim-level; pide referencia. |
| `zheng2023judging` | paper | 2023 | S7 | [link](https://arxiv.org/abs/2306.05685) | LLM-as-judge; fundamento de RAGAS/ARES. |
| `liu2023geval` | paper | 2023 | S7 | [link](https://aclanthology.org/2023.emnlp-main.153/) | Protocolo de juez GPT-4 con cadena de cotas. |
| `min2023factscore` | paper | 2023 | S7 | [link](https://aclanthology.org/2023.emnlp-main.741/) | Atomicidad factual; útil si hay gold de trámites. |
| `lin2004rouge` | paper | 2004 | S7 | [link](https://aclanthology.org/W04-1013/) | ROUGE para resúmenes; baseline si se usa BART/RECOMP. |
| `papineni2002bleu` | paper | 2002 | S7 | [link](https://aclanthology.org/P02-1040/) | BLEU; limitado para trámites (n-gramas). |
| `niu2024ragtruth` | paper | 2024 | S7 | [link](https://arxiv.org/abs/2401.00396) | Corpus de alucinación RAG; útil para auditar compresión legal. |

## Benchmarks y datasets (9)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `thakur2021beir` | paper | 2021 | S7 | [link](https://openreview.net/forum?id=wCu6T5xFjeJ) | Benchmark de retrieval; no sustituye queries ElMisio. |
| `muennighoff2023mteb` | paper | 2023 | S3 | [link](https://aclanthology.org/2023.eacl-main.148/) | Comparar embedders; ElMisio no reentrena S3 en C7. |
| `yang2018hotpotqa` | paper | 2018 | S7 | [link](https://aclanthology.org/D18-1259/) | QA multi-hop; usado por CompAct/Adaptive-RAG. |
| `kwiatkowski2019nq` | paper | 2019 | S7 | [link](https://aclanthology.org/Q19-1026/) | NQ: evidencia de retrieval+QA. |
| `chen2024rgb` | paper | 2024 | S7 | [link](https://arxiv.org/abs/2309.01450) | RGB: ruido, rechazo, robustez de RAG. |
| `lyu2024crudrag` | preprint | 2024 | S7 | [link](https://arxiv.org/abs/2401.17043) | CRUD sobre docs; idea de escenarios (crear/leer/actualizar) para C5. |
| `bajaj2016msmarco` | preprint | 2016 | S7 | [link](https://arxiv.org/abs/1611.09268) | Pasajes + ranking; preentrenamiento de MiniLM/cross-encoders. |
| `bai2023longbench` | paper | 2024 | S7 | [link](https://aclanthology.org/2024.acl-long.172/) | Dataset estándar de los estudios comparativos de compresión (multi-doc QA tipo RAG). |
| `qu2025semanticchunking` | paper | 2025 | S3 | [link](https://aclanthology.org/2025.findings-naacl.114/) | Compara chunking semántico vs fixed-size; no cubre S5. |

## Surveys (14)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `gao2023ragsurvey` | survey | 2024 | transversal | [link](https://arxiv.org/abs/2312.10997) | Panorama RAG (chunking, retrieve, generate); ancla de C1. |
| `li2024promptsurvey` | survey | 2025 | S5 | [link](https://aclanthology.org/2025.naacl-long.368/) | Taxonomía hard vs soft; mapa para no mezclar familias. |
| `fan2024ragsurvey` | paper | 2024 | transversal | [link](https://doi.org/10.1145/3637528.3671470) | Survey KDD 2024; complementa gao2023ragsurvey. |
| `zhao2024ragsurvey` | survey | 2024 | transversal | [link](https://arxiv.org/abs/2402.19473) | Segundo survey RAG 2024; duplica panorama. |
| `li2025empiricalpc` | preprint | 2025 | S5 | [link](https://arxiv.org/abs/2505.00019) | Compara 6 métodos en 13 datasets (LongBench, QA, news); alerta de más alucinaciones. Mismo grupo que PCToolkit. |
| `jha2024characterizing` | paper | 2024 | S5 | [link](https://arxiv.org/abs/2407.08892) | El más cercano a ElMisio: mismo protocolo (extractivo vs abstractivo vs token pruning) sobre LongBench/HotpotQA/MuSiQue. |
| `verma2024contextualsurvey` | survey | 2024 | S5 | [link](https://arxiv.org/abs/2409.13385) | Survey centrado en compresión contextual para RAG (no el survey RAG general de Gao). |
| `wang2024bestrag` | paper | 2024 | S5 | [link](https://aclanthology.org/2024.emnlp-main.981/) | Compara RECOMP vs LongLLMLingua (y otras piezas RAG) en NQ, TriviaQA y HotpotQA; recomienda RECOMP. |
| `nagle2024fundamentallimits` | paper | 2024 | S7 | [link](https://openreview.net/forum?id=TeBKVfhP2M) | Compresión query-aware es crítica en LLMs caja negra; marco teórico del experimento. |
| `huang2024ragsurvey` | survey | 2024 | transversal | [link](https://arxiv.org/abs/2404.10981) | Pipeline IR: pre/post-retrieval; ubica compress/rerank. |
| `yu2024ragevalsurvey` | survey | 2024 | S7 | [link](https://arxiv.org/abs/2405.07437) | Marco de métricas retrieval vs generation; complementa RAGAS (C5). |
| `peng2024graphragsurvey` | survey | 2024 | S3 | [link](https://arxiv.org/abs/2408.08921) | Panorama GraphRAG; contraste con FAISS plano de ElMisio. |
| `wu2024ragnlp` | survey | 2024 | transversal | [link](https://arxiv.org/abs/2407.13193) | Retriever, fusiones, evaluación e industria. |
| `swacha2025ragedu` | survey | 2025 | transversal | [link](https://doi.org/10.3390/app15084234) | 47 chatbots RAG educativos, incl. tesis en repositorios. |

## Repositorios, bibliotecas y frameworks (67)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `chase2022langchain` | software | 2022 | S5 | [link](https://github.com/langchain-ai/langchain) | Orquestador citado en el PDF; C2: solo Context Compressors. |
| `khattab2023dspy` | preprint | 2023 | S6 | [link](https://arxiv.org/abs/2310.03714) | Paper de DSPy; C2: relevar, no implementar (toca S6). |
| `kwon2023vllm` | paper | 2023 | S6 | [link](https://arxiv.org/abs/2309.06180) | vLLM: serving local; contraste con Groq API. |
| `repo_llmlingua` | repo | 2024 | S5 | [link](https://github.com/microsoft/LLMLingua) | Implementación oficial LLMLingua/2; extra pip del prototipo. |
| `repo_faiss` | repo | 2017 | S3 | [link](https://github.com/facebookresearch/faiss) | Biblioteca del índice ElMisio; no se reemplaza en C7. |
| `repo_ragas` | repo | 2024 | S7 | [link](https://github.com/explodinggradients/ragas) | Lib del paper RAGAS; Observer pendiente de llenar. |
| `repo_sentence_transformers` | biblioteca | 2019 | S4 | [link](https://github.com/UKPLab/sentence-transformers) | Cross-encoder y embeddings; lista corta C7. |
| `repo_transformers` | biblioteca | 2020 | S5 | [link](https://github.com/huggingface/transformers) | BART/summarization y tokenizers. |
| `repo_llamaindex` | framework | 2023 | transversal | [link](https://github.com/run-llama/llama_index) | Orquestador; C2: relevar no implementar. |
| `repo_dspy` | framework | 2023 | S6 | [link](https://github.com/stanfordnlp/dspy) | Compila pipelines LM; C2: no instalar (toca S6). |
| `repo_haystack` | framework | 2023 | transversal | [link](https://github.com/deepset-ai/haystack) | Pipeline RAG industrial; contraste de arquitectura, no se monta sobre ElMisio. |
| `repo_autorag` | framework | 2024 | transversal | [link](https://github.com/Marker-Inc-Korea/AutoRAG) | AutoML de RAG; C2: relevar no implementar. |
| `repo_graphrag` | repo | 2024 | S3 | [link](https://github.com/microsoft/graphrag) | Artefacto de Edge et al.; índice grafo, no S5. |
| `repo_tiktoken` | biblioteca | 2023 | S2 | [link](https://github.com/openai/tiktoken) | Conteo BPE de modelos OpenAI/compatibles; TokenCounter real. |
| `repo_vllm` | repo | 2023 | S6 | [link](https://github.com/vllm-project/vllm) | Serving local PagedAttention; alternativa a Groq en lab, no en ElMisio prod. |
| `repo_llamacpp` | repo | 2023 | S6 | [link](https://github.com/ggerganov/llama.cpp) | Inferencia local GGUF; contraste de costo vs API. |
| `repo_ollama` | software | 2023 | S6 | [link](https://github.com/ollama/ollama) | UX local de LLMs; no es el generador del experimento. |
| `sdk_groq` | sdk | 2024 | S6 | [link](https://github.com/groq/groq-python) | Cliente oficial de la API caja negra del TFC. |
| `repo_litellm` | biblioteca | 2023 | S6 | [link](https://github.com/BerriAI/litellm) | Proxy multi-proveedor; útil si se compara Groq vs otro juez. |
| `repo_trulens` | framework | 2023 | S7 | [link](https://github.com/truera/trulens) | Eval RAG con feedback functions; alternativa a RAGAS. |
| `repo_deepeval` | biblioteca | 2024 | S7 | [link](https://github.com/confident-ai/deepeval) | Métricas G-Eval-like; candidato C5 si RAGAS no cubre. |
| `repo_phoenix` | software | 2024 | S7 | [link](https://github.com/Arize-ai/phoenix) | Observabilidad de traces RAG; no es métrica de paper. |
| `repo_langfuse` | software | 2024 | S7 | [link](https://github.com/langfuse/langfuse) | Trazas de prompts/tokens; encaje con JSONL de evaluación. |
| `repo_pymupdf` | biblioteca | 2023 | S1 | [link](https://github.com/pymupdf/PyMuPDF) | Ingesta de los 8 PDFs; usado en tesis similares (Chalmers). |
| `repo_pypdf` | biblioteca | 2023 | S1 | [link](https://github.com/py-pdf/pypdf) | Extracción PDF liviana; alternativa a PyMuPDF. |
| `repo_unstructured` | biblioteca | 2023 | S3 | [link](https://github.com/Unstructured-IO/unstructured) | Particionado de documentos; C4 versiona PDFs, no el parser. |
| `repo_docling` | biblioteca | 2024 | S3 | [link](https://github.com/docling-project/docling) | PDF a estructura; útil si C4 re-parsea trámites. |
| `repo_hnswlib` | biblioteca | 2018 | S3 | [link](https://github.com/nmslib/hnswlib) | HNSW embebible; paper malkov2018efficient. |
| `repo_flagembedding` | biblioteca | 2023 | S3 | [link](https://github.com/FlagOpen/FlagEmbedding) | BGE / rerankers; apoyo a sentence-transformers. |
| `repo_colbert` | repo | 2020 | S4 | [link](https://github.com/stanford-futuredata/ColBERT) | Código ColBERT/v2; C2 matiz: no sustituir FAISS. |
| `repo_pyserini` | biblioteca | 2021 | S4 | [link](https://github.com/castorini/pyserini) | IR reproducible (BM25/dense); referencia de laboratorio. |
| `repo_rankbm25` | biblioteca | 2020 | S4 | [link](https://github.com/dorianbrown/rank_bm25) | BM25 puro en Python; pata léxica posible del híbrido. |
| `repo_ragatouille` | biblioteca | 2024 | S4 | [link](https://github.com/AnswerDotAI/RAGatouille) | ColBERT fácil para RAG; C2 incluir con matiz. |
| `repo_chroma` | software | 2023 | S3 | [link](https://github.com/chroma-core/chroma) | Vector DB embebida; ElMisio ya tiene FAISS. |
| `repo_qdrant` | software | 2023 | S3 | [link](https://github.com/qdrant/qdrant) | Vector DB; no se migra el índice institucional. |
| `repo_pgvector` | software | 2023 | S3 | [link](https://github.com/pgvector/pgvector) | ANN en Postgres; contraste de infra, no del experimento S5. |
| `repo_langgraph` | framework | 2024 | transversal | [link](https://github.com/langchain-ai/langgraph) | Grafos de agentes; fuera de Adapter S5. |
| `repo_compact` | repo | 2024 | S5 | [link](https://github.com/dmis-lab/compact) | Código de Yoon et al. EMNLP 2024. |
| `repo_spacy` | biblioteca | 2015 | S5 | [link](https://github.com/explosion/spaCy) | Selective Context usa SpaCy para frases; dependencia del pruning. |
| `repo_survey_pc` | repo | 2024 | S5 | [link](https://github.com/ZongqianLi/Prompt-Compression-Survey) | Índice vivo del survey 2410.12388. |
| `zhang2025pctoolkit` | paper | 2025 | S7 | [link](https://arxiv.org/abs/2403.17411) | Toolkit (Selective Context, LLMLingua-1/2, LongLLMLingua, SCRL, KiS) para comparar ratios. |
| `repo_selective_context` | repo | 2023 | S5 | [link](https://github.com/liyucheng09/Selective_Context) | Código de Selective Context; baseline de los estudios comparativos. |
| `repo_pctoolkit` | repo | 2024 | S7 | [link](https://github.com/3DAgentWorld/Toolkit-for-Prompt-Compression) | Código de PCToolkit + estudio empírico; 6 compresores enchufables. |
| `repo_semantic_kernel` | framework | 2023 | transversal | [link](https://github.com/microsoft/semantic-kernel) | Orquestador .NET/Python; C2: relevar no implementar. |
| `repo_txtai` | framework | 2022 | transversal | [link](https://github.com/neuml/txtai) | Embeddings+SQL+RAG embebido; no sustituye ElMisio. |
| `repo_fastrag` | framework | 2024 | transversal | [link](https://github.com/IntelLabs/fastRAG) | Pipelines RAG Intel; archivado, no se instala. |
| `repo_verba` | software | 2024 | transversal | [link](https://github.com/weaviate/Verba) | RAG UI sobre Weaviate; no el experimento S5. |
| `repo_scann` | biblioteca | 2020 | S3 | [link](https://github.com/google-research/google-research/tree/master/scann) | ANN de Google; ElMisio ya usa FAISS. |
| `repo_annoy` | biblioteca | 2017 | S3 | [link](https://github.com/spotify/annoy) | ANN de árboles; contraste de índice, no S5. |
| `repo_milvus` | software | 2019 | S3 | [link](https://github.com/milvus-io/milvus) | Vector DB; no se migra el índice institucional. |
| `repo_weaviate` | software | 2019 | S3 | [link](https://github.com/weaviate/weaviate) | Vector DB; mismo matiz que Qdrant/Chroma. |
| `repo_elasticsearch` | software | 2010 | S4 | [link](https://github.com/elastic/elasticsearch) | BM25 industrial; ElMisio ya tiene BM25 propio. |
| `repo_opensearch` | software | 2021 | S4 | [link](https://github.com/opensearch-project/OpenSearch) | Fork OSS de ES; no se sustituye el híbrido. |
| `repo_tokenizers` | biblioteca | 2020 | S2 | [link](https://github.com/huggingface/tokenizers) | Tokenizers rápidos; apoyo a TokenCounter S2. |
| `repo_sentencepiece` | biblioteca | 2018 | S2 | [link](https://github.com/google/sentencepiece) | Artefacto de kudo2018sentencepiece. |
| `repo_ares` | repo | 2024 | S7 | [link](https://github.com/stanford-futuredata/ARES) | Código de saadfalcon2024ares; C2: relevar no implementar. |
| `repo_ragchecker` | repo | 2024 | S7 | [link](https://github.com/amazon-science/RAGChecker) | Código de ru2024ragchecker. |
| `repo_geval` | repo | 2023 | S7 | [link](https://github.com/nlpyang/geval) | Paper G-Eval; en producto se usa deepeval.metrics.GEval. |
| `sdk_openai` | sdk | 2022 | S6 | [link](https://github.com/openai/openai-python) | Cliente API; Groq es el generador del TFC, OpenAI puede ser juez. |
| `repo_llamaparse` | biblioteca | 2024 | S1 | [link](https://github.com/run-llama/llama_parse) | Parseo PDF cloud; C4 versiona los 8 PDFs, no el parser. |
| `repo_marker` | biblioteca | 2024 | S1 | [link](https://github.com/datalab-to/marker) | PDF a markdown; útil si se re-parsea C4. |
| `repo_beir` | benchmark | 2021 | S7 | [link](https://github.com/beir-cellar/beir) | Código del benchmark thakur2021beir. |
| `repo_mteb` | benchmark | 2023 | S3 | [link](https://github.com/embeddings-benchmark/mteb) | Código de muennighoff2023mteb. |
| `repo_kilt` | benchmark | 2021 | S7 | [link](https://github.com/facebookresearch/KILT) | Benchmark knowledge-intensive; no sustituye queries ElMisio. |
| `repo_cohere_rerank` | sdk | 2023 | S4 | [link](https://docs.cohere.com/docs/rerank-overview) | Rerank as-a-service; C7 prefiere cross-encoder local. |
| `repo_jina` | biblioteca | 2023 | S3 | [link](https://huggingface.co/jinaai) | Embeddings/rerankers; apoyo, no reindexar FAISS. |
| `repo_nomic` | biblioteca | 2024 | S3 | [link](https://github.com/nomic-ai/nomic) | Embeddings locales largos; mismo matiz C3. |

## Tesis, TFC y trabajos similares (29)

| id | tipo | año | etapa | URL | Relevancia ElMisio |
|----|------|------|-------|-----|-------------------|
| `luna2024usfq` | tesis_grado | 2024 | transversal | [link](http://repositorio.usfq.edu.ec/handle/23000/14572) | Chatbot institucional sobre info de universidad; no compara compresores S5. |
| `leon2026udla` | tesis_maestria | 2026 | transversal | [link](https://dspace.udla.edu.ec/jspui/bitstream/33000/19601/1/UDLA-EC-TMIAA-2026-147.pdf) | RAG sobre normativa de movilidad; prototipo Colab, sin comparación de tokens. |
| `nilsson2025chalmers` | tesis_maestria | 2025 | transversal | [link](https://odr.chalmers.se/items/879679b2-6802-4e9e-9190-e9b2ef4ee867) | RAG industrial FAISS+PyMuPDF+PDF; eval de usabilidad, no de compresión. |
| `palacios2024urjc` | tfc | 2024 | transversal | [link](https://burjcdigital.urjc.es/bitstreams/5678bfe0-6747-41bb-9691-21c83e344565/download) | RAG para requisitos de licitaciones; dominio admin. pública cercano a ElMisio. |
| `dearriba2024uva` | tfc | 2024 | transversal | [link](https://uvadoc.uva.es/bitstream/handle/10324/79181/TFG-G7643.pdf?isAllowed=y&sequence=1) | Chatbot RAG+Moodle; estudia parámetros RAG, no familias S5. |
| `rodrigues2024ulisboa` | tesis_maestria | 2024 | transversal | [link](https://repositorio.ulisboa.pt/entities/publication/e14e58be-7a48-4886-a442-055615588fab) | Evalúa RAG vs alucinación (MS MARCO + guía local); cercano a C5. |
| `marroquin2024indecopi` | tesis_maestria | 2024 | transversal | [link](https://repositorioacademico.upc.edu.pe/handle/10757/684330) | Chatbot gubernamental legal (resoluciones); chunk/summary, no experimento de tokens. |
| `husain2025brilliance` | paper_aplicado | 2025 | S7 | [link](https://doi.org/10.47709/brilliance.v5i2.6719) | Chatbot universitario + RAGAS (faithfulness 0.91); trabajo similar de evaluación. |
| `rodriguez2026ayuntamiento` | tfc | 2026 | transversal | [link](https://digibug.ugr.es/handle/10481/112845) | El caso de uso más cercano: RAG municipal/trámites; no compara compresores S5. |
| `torres2025contratacion` | tesis_maestria | 2025 | transversal | [link](https://hdl.handle.net/10609/153401) | Compara Fine-tune vs FAISS vs RAG híbrido en contratación pública; no tokens S5. |
| `collado2024entidades` | tesis_maestria | 2024 | transversal | [link](https://uvadoc.uva.es/handle/10324/71509) | Chatbot RAG de entidad pública; compara LLM locales, no recorte de contexto. |
| `garcia2025normativa` | tesis_grado | 2025 | transversal | [link](https://uvadoc.uva.es/handle/10324/79363) | Asistente RAG legal sin reentrenar el LLM; producto, no métricas tokens. |
| `rodriguez2025procurement` | tesis_maestria | 2025 | transversal | [link](https://addi.ehu.eus/handle/10810/75410) | Fine-tune vs RAG sobre Ley 9/2017; elige RAG. No LLMLingua. |
| `miralles2026upm` | tesis_maestria | 2026 | transversal | [link](https://oa.upm.es/94615/) | RAG institucional híbrido léxico+semántico; PDF completo restringido a campus. |
| `anguita2024upm` | tesis_grado | 2024 | transversal | [link](https://oa.upm.es/83380/1/TFG_SERGIO_ANGUITA_BONET.pdf) | Asistente RAG configurable universitario; no compara tokens. |
| `andreetto2025uba` | tesis_maestria | 2025 | transversal | [link](https://bibliotecadigital.fi.uba.ar/items/show/20052) | Tesis argentina RAG organizacional; datos sintéticos, no compresión. |
| `massotto2025uba` | tesis_maestria | 2025 | transversal | [link](https://bibliotecadigital.fi.uba.ar/items/show/20081) | Chatbot multi-agente sobre docs propietarios; no aísla trade-off tokens. |
| `hermosilla2025unca` | tesis_grado | 2025 | transversal | [link](https://riaa-tecno.unca.edu.ar/handle/123456789/1247) | RAG universitario argentino sobre PDFs de cátedra. |
| `tafur2025nachabot` | tesis_maestria | 2025 | transversal | [link](https://repositorio.unal.edu.co/items/cc85293f-8406-4841-9a5c-8791372c1d3e) | Trámites de admisión + groundedness/latencia; compara LLM, no S5. |
| `saavedra2026peticion` | tesis_maestria | 2026 | transversal | [link](https://repository.udistrital.edu.co/items/7b6f0595-2721-4e7f-8a36-29d5b8534f7a) | RAG gubernamental colombiano (oficios); no chatbot de consulta ni tokens. |
| `guerra2025unlu` | paper_aplicado | 2025 | transversal | [link](https://sedici.unlp.edu.ar/handle/10915/191535) | RAG sobre PDFs institucionales argentinos; paper corto, sin compresión. |
| `turrini2025unimore` | tesis_maestria | 2025 | S7 | [link](https://unitesi.unimore.it/handle/20.500.14251/5323) | Compara chunking vs summarization + RAGAS; dominio ingeniería, no AAPP. |
| `bergstrom2025liu` | tesis_maestria | 2025 | S3 | [link](https://www.diva-portal.org/smash/get/diva2:1965487/FULLTEXT01.pdf) | Compara chunking y alinea métricas con juicio humano; no LLMLingua. |
| `kulish2026su` | tesis_maestria | 2026 | S4 | [link](https://su.diva-portal.org/smash/get/diva2:2075387/FULLTEXT01.pdf) | Compara módulos RAG (CRAG, GraphRAG) con LLM-as-judge; no presupuesto de tokens. |
| `teklehaimanot2025kth` | tesis_grado | 2025 | S7 | [link](https://www.diva-portal.org/smash/get/diva2:2039541/FULLTEXT01.pdf) | A/B VectorRAG vs GraphRAG con RAGAS; dominio clínico, no compresión. |
| `nagarajan2025policybot` | paper_aplicado | 2025 | transversal | [link](https://arxiv.org/abs/2511.13489) | QA cívico con rerank y citas; no LLMLingua ni Likert. |
| `xu2024grasp` | paper_aplicado | 2024 | transversal | [link](https://arxiv.org/abs/2503.23299) | Chatbot municipal de presupuesto RAG+ReAct; no compara compresión. |
| `kalra2024hyparag` | paper_aplicado | 2024 | S4 | [link](https://arxiv.org/abs/2409.09046) | RAG legal/policy híbrido; ajusta parámetros para reducir tokens (cercano a C3). |
| `papageorgiou2025egov` | paper_aplicado | 2025 | S3 | [link](https://doi.org/10.3390/app15116315) | Asistente e-government GraphRAG; no mide eficiencia de tokens. |

