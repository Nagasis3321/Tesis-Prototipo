# Genera catalogo.yaml desde filas TSV embebidas. Ejecutar: py -3 _gen_catalogo.py
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).with_name("catalogo.yaml")

# Keys ya presentes en los .bib del Anteproyecto (45).
ANTEPROYECTO_KEYS = {
    "asai2024selfrag", "brown2020language", "chase2022langchain", "cheng2024xrag",
    "chowdhery2022palm", "es2024ragas", "gao2023ragsurvey", "ge2024icae",
    "gunther2024late", "guu2020realm", "humeau2020poly", "izacard2021fid",
    "jeong2024adaptive", "jiang2023llmlingua", "jiang2024longllmlingua",
    "jiang2024longrag", "johnson2019billion", "karpukhin2020dpr",
    "khattab2020colbert", "kudo2018sentencepiece", "lewis2020bart",
    "lewis2020retrieval", "li2023selective", "likert1932technique",
    "liu2024lost", "malkov2018efficient", "nogueira2019passage",
    "pan2024llmlingua2", "press2022alibi", "ram2023incontext",
    "reimers2019sentence", "ru2024ragchecker", "saadfalcon2024ares",
    "sarthi2024raptor", "sennrich2016neural", "shi2024replug",
    "su2021roformer", "touvron2023llama", "vaswani2017attention",
    "wang2022e5", "xiao2023efficient", "xu2024recomp",
    "xu2024retrievalmeets", "yan2024crag", "zhang2020bertscore",
}

# Campos: id, tipo, titulo, autores, anio, venue, url, etapa, familia, ya, pr, relevancia
# Separador TAB. No usar TAB dentro de campos.
ROWS = r"""
vaswani2017attention	paper	Attention Is All You Need	Vaswani et al.	2017	NeurIPS 2017	https://papers.nips.cc/paper/7181-attention-is-all-you-need	transversal	fundamentos	true	alto	Arquitectura Transformer del LLM de Groq; base de S6.
chowdhery2022palm	paper	PaLM: Scaling Language Modeling with Pathways	Chowdhery et al.	2022	JMLR / preprint	https://arxiv.org/abs/2204.02311	S6	fundamentos	true	medio	Escala y costo de atención; motiva comprimir antes de la API.
sennrich2016neural	paper	Neural Machine Translation of Rare Words with Subword Units	Sennrich, Haddow, Birch	2016	ACL 2016	https://aclanthology.org/P16-1162/	S2	tokenizacion	true	alto	BPE: unidad con la que se miden los ~45k tokens de la KB ElMisio.
liu2024lost	paper	Lost in the Middle: How Language Models Use Long Contexts	Liu et al.	2024	TACL 2024	https://aclanthology.org/2024.tacl-1.9/	S5	long_context	true	alto	Sesgo U-shape: por qué LongLLMLingua reordena documentos.
lewis2020retrieval	paper	Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks	Lewis et al.	2020	NeurIPS 2020	https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html	S4	rag	true	alto	Definición canónica RAG; ElMisio es RAG in-context sobre API.
gao2023ragsurvey	survey	Retrieval-Augmented Generation for Large Language Models: A Survey	Gao et al.	2024	preprint (arXiv:2312.10997)	https://arxiv.org/abs/2312.10997	transversal	survey	true	medio	Panorama RAG (chunking, retrieve, generate); ancla de C1.
xu2024recomp	paper	RECOMP: Improving Retrieval-Augmented LMs with Compression and Selective Augmentation	Xu, Shi, Choi	2024	ICLR 2024	https://openreview.net/forum?id=mlJLVigNHp	S5	compresion_hard	true	alto	Summarization extractiva/abstractiva de docs recuperados; ancla S5 ElMisio.
jiang2023llmlingua	paper	LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models	Jiang et al.	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.825/	S5	compresion_hard	true	alto	Compresión coarse-to-fine por PPL; compatible con LLM caja negra.
cheng2024xrag	paper	xRAG: Extreme Context Compression for Retrieval-augmented Generation with One Token	Cheng et al.	2024	NeurIPS 2024	https://openreview.net/forum?id=6pTlXqrO0p	S5	compresion_soft	true	alto	Compresión a 1 token vía embeddings; NO es re-ranking; Groq no lo admite.
humeau2020poly	paper	Poly-encoders: Architectures and Pre-training Strategies for Fast and Accurate Multi-sentence Scoring	Humeau et al.	2020	ICLR 2020	https://openreview.net/forum?id=HkfPSh05K7	S4	rerank	true	alto	Arquitectura de scoring; el PDF original la mezcló con xRAG.
jiang2024longrag	preprint	LongRAG: Enhancing Retrieval-Augmented Generation with Long-context LLMs	Jiang et al.	2024	preprint arXiv:2406.15319	https://arxiv.org/abs/2406.15319	S4	rag	true	medio	RAG con unidades largas; no confundir con LongLLMLingua.
es2024ragas	paper	RAGAS: Automated Evaluation of Retrieval Augmented Generation	Es et al.	2024	EACL 2024 Demo	https://aclanthology.org/2024.eacl-demo.16/	S7	evaluacion	true	alto	Faithfulness / relevancias; gancho Observer del prototipo.
johnson2019billion	paper	Billion-scale similarity search with GPUs	Johnson, Douze, Jégou	2019	IEEE TBD	https://doi.org/10.1109/TBDATA.2019.2921572	S3	retrieval	true	alto	Paper de FAISS; ElMisio ya indexa con FAISS.
chase2022langchain	software	LangChain	Chase / LangChain Inc.	2022	software	https://github.com/langchain-ai/langchain	S5	software	true	na	Orquestador citado en el PDF; C2: solo Context Compressors.
likert1932technique	paper	A Technique for the Measurement of Attitudes	Likert, Rensis	1932	Archives of Psychology	https://psycnet.apa.org/record/1933-01885-001	S7	evaluacion	true	alto	Escala 1-5 de testers ciegos del TFC.
asai2024selfrag	paper	Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection	Asai et al.	2024	ICLR 2024	https://openreview.net/forum?id=hSyW5go0v8	S4	rag	true	alto	Retrieve-when-needed; exige fine-tune, matiz con Groq congelado.
wang2022e5	preprint	Text Embeddings by Weakly-Supervised Contrastive Pre-training	Wang et al.	2022	preprint arXiv:2212.03533	https://arxiv.org/abs/2212.03533	S3	retrieval	true	medio	Familia E5 de embeddings de retrieval.
saadfalcon2024ares	paper	ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems	Saad-Falcon et al.	2024	NAACL 2024	https://aclanthology.org/2024.naacl-long.20/	S7	evaluacion	true	alto	Jueces LM + PPI; no plug-and-play en el prototipo.
zhang2020bertscore	paper	BERTScore: Evaluating Text Generation with BERT	Zhang et al.	2020	ICLR 2020	https://openreview.net/forum?id=SkeHuCVFDr	S7	evaluacion	true	alto	Métrica semántica; pide gold_answer.
li2023selective	paper	Compressing Context to Enhance Inference Efficiency of Large Language Models	Li, Dong, Guerin, Lin	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.391/	S5	compresion_hard	true	alto	Selective Context: poda por autoinformación.
jiang2024longllmlingua	paper	LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression	Jiang et al.	2024	ACL 2024	https://aclanthology.org/2024.acl-long.91/	S5	compresion_hard	true	alto	Question-aware + reordenamiento; prioridad alta ElMisio.
ram2023incontext	paper	In-Context Retrieval-Augmented Language Models	Ram et al.	2023	TACL 2023	https://aclanthology.org/2023.tacl-1.75/	S6	rag	true	alto	RALM por prepend; exactamente el patrón Groq.
lewis2020bart	paper	BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension	Lewis et al.	2020	ACL 2020	https://aclanthology.org/2020.acl-main.703/	S5	compresion_hard	true	alto	Ancla de summarization abstractiva (stub summarization).
xu2024retrievalmeets	paper	Retrieval Meets Long Context Large Language Models	Xu et al.	2024	ICLR 2024	https://arxiv.org/abs/2310.03025	S4	rag	true	alto	Retrieval vs extender ventana; contraste con comprimir.
kudo2018sentencepiece	paper	SentencePiece: A simple and language independent subword tokenizer and detokenizer for Neural Text Processing	Kudo, Richardson	2018	EMNLP 2018	https://aclanthology.org/D18-2012/	S2	tokenizacion	true	alto	Tokenizer operativo (BPE/unigram) junto a tiktoken.
jeong2024adaptive	paper	Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity	Jeong et al.	2024	NAACL 2024	https://aclanthology.org/2024.naacl-long.389/	S4	rag	true	alto	Routing por complejidad; ahorra tokens no recuperando.
sarthi2024raptor	paper	RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval	Sarthi et al.	2024	ICLR 2024	https://openreview.net/forum?id=4wRj9kQjai	S3	rag	true	alto	Índice jerárquico de resúmenes; es S3, no S5.
guu2020realm	paper	Retrieval Augmented Language Model Pre-Training	Guu et al.	2020	ICML 2020	https://proceedings.mlr.press/v119/guu20a.html	S4	rag	true	alto	Precursor histórico de RAG (REALM).
pan2024llmlingua2	paper	LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression	Pan et al.	2024	Findings ACL 2024	https://aclanthology.org/2024.findings-acl.57/	S5	compresion_hard	true	alto	Extractivo task-agnostic; candidato práctico C7.
nogueira2019passage	preprint	Passage Re-ranking with BERT	Nogueira, Cho	2019	preprint arXiv:1901.04085	https://arxiv.org/abs/1901.04085	S4	rerank	true	medio	Cross-encoder canónico; lo que el PDF llamó XRAG por error.
gunther2024late	preprint	Late Chunking: Contextual Chunk Embeddings Using Long-Context Embedding Models	Günther et al.	2024	preprint arXiv:2409.04701	https://arxiv.org/abs/2409.04701	S3	retrieval	true	medio	Chunking tardío; no reescribe FAISS de ElMisio en C7.
ge2024icae	paper	In-context Autoencoder for Context Compression in a Large Language Model	Ge et al.	2024	ICLR 2024	https://openreview.net/forum?id=uREj4ZuGJE	S5	compresion_soft	true	alto	Slots de memoria; similar a xRAG, no plug-and-play Groq.
ru2024ragchecker	paper	RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation	Ru et al.	2024	NeurIPS 2024 D&B	https://arxiv.org/abs/2408.08067	S7	evaluacion	true	alto	Diagnóstico claim-level; pide referencia.
malkov2018efficient	paper	Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs	Malkov, Yashunin	2018	IEEE TPAMI	https://doi.org/10.1109/TPAMI.2018.2889473	S3	retrieval	true	alto	HNSW (también en FAISS); similar a johnson2019billion.
shi2024replug	paper	REPLUG: Retrieval-Augmented Black-Box Language Models	Shi et al.	2024	NAACL 2024	https://aclanthology.org/2024.naacl-long.463/	S6	rag	true	alto	RAG sobre LLM black-box: mismo patrón que Groq.
brown2020language	paper	Language Models are Few-Shot Learners	Brown et al.	2020	NeurIPS 2020	https://arxiv.org/abs/2005.14165	S6	fundamentos	true	alto	GPT-3 / in-context learning; similar a Vaswani.
touvron2023llama	paper	LLaMA: Open and Efficient Foundation Language Models	Touvron et al.	2023	preprint arXiv:2302.13971	https://arxiv.org/abs/2302.13971	S6	fundamentos	true	medio	Foundation abierto; familia del stack Groq/Llama.
su2021roformer	preprint	RoFormer: Enhanced Transformer with Rotary Position Embedding	Su et al.	2024	Neurocomputing / arXiv:2104.09864	https://arxiv.org/abs/2104.09864	S2	long_context	true	alto	RoPE; contraste con ALiBi.
xiao2023efficient	paper	Efficient Streaming Language Models with Attention Sinks	Xiao et al.	2024	ICLR 2024	https://arxiv.org/abs/2309.17453	S6	long_context	true	alto	StreamingLLM / attention sinks; eficiencia de inferencia, no S5 textual.
karpukhin2020dpr	paper	Dense Passage Retrieval for Open-Domain Question Answering	Karpukhin et al.	2020	EMNLP 2020	https://aclanthology.org/2020.emnlp-main.550/	S4	retrieval	true	alto	Dual-encoder denso detrás de índices tipo FAISS.
reimers2019sentence	paper	Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks	Reimers, Gurevych	2019	EMNLP 2019	https://aclanthology.org/D19-1410/	S3	retrieval	true	alto	SBERT: embeddings oracionales para poda y retrieval.
khattab2020colbert	paper	ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT	Khattab, Zaharia	2020	SIGIR 2020	https://dl.acm.org/doi/10.1145/3397271.3401075	S4	rerank	true	alto	Late interaction MaxSim; alternativa al cross-encoder.
izacard2021fid	paper	Leveraging Passage Retrieval with Generative Models for Open Domain Question Answering	Izacard, Grave	2021	EACL 2021	https://aclanthology.org/2021.eacl-main.74/	S6	rag	true	alto	Fusion-in-Decoder; no es reducción de tokens.
yan2024crag	preprint	Corrective Retrieval Augmented Generation	Yan et al.	2024	preprint arXiv:2401.15884	https://arxiv.org/abs/2401.15884	S4	rag	true	medio	CRAG: corrige retrieval de baja calidad.
press2022alibi	paper	Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation	Press, Smith, Lewis	2022	ICLR 2022	https://openreview.net/forum?id=R8sQPpGCv0	S2	long_context	true	alto	ALiBi; extrapolación de longitud.
chevalier2023autocompressor	paper	Adapting Language Models to Compress Contexts	Chevalier, Wettig, Ajith, Chen	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.232/	S5	compresion_soft	true	alto	AutoCompressor: vectores resumen; exige adaptar el LM (no Groq).
mu2024gist	paper	Learning to Compress Prompts with Gist Tokens	Mu, Li, Goodman	2024	ICLR 2024	https://openreview.net/forum?id=2DtxPCL3T5	S5	compresion_soft	true	alto	Gist tokens; fine-tune del LLM, incompatible con API caja negra.
wingate2022promptcc	paper	Prompt Compression and Contrastive Conditioning for Controllability and Toxicity Reduction in Language Models	Wingate, Shoeybi, Ren	2022	Findings EMNLP 2022	https://aclanthology.org/2022.findings-emnlp.412/	S5	compresion_soft	true	alto	Soft prompt por KL; no generaliza sin reentrenar.
yoon2024compact	paper	CompAct: Compressing Retrieved Documents Actively for Question Answering	Yoon et al.	2024	EMNLP 2024	https://aclanthology.org/2024.emnlp-main.1194/	S5	compresion_hard	true	alto	Compresión activa query-aware de docs RAG; familia RECOMP.
chuang2024nanocapsulator	paper	Learning to Compress Prompt in Natural Language Formats	Chuang et al.	2024	NAACL 2024	https://aclanthology.org/2024.naacl-long.429/	S5	compresion_hard	true	alto	Nano-Capsulator: parafraseo a NL; salida textual usable por Groq.
li2024promptsurvey	survey	Prompt Compression for Large Language Models: A Survey	Li, Liu, Su, Collier	2025	NAACL 2025	https://aclanthology.org/2025.naacl-long.368/	S5	survey	true	alto	Taxonomía hard vs soft; mapa para no mezclar familias.
li2024500xcompressor	paper	500xCompressor: Generalized Prompt Compression for Large Language Models	Li, Su, Collier	2025	ACL 2025	https://aclanthology.org/2025.acl-long.1219/	S5	compresion_soft	true	alto	KV de tokens comprimidos; no inyectable en Groq.
rau2024cocom	preprint	Context Embeddings for Efficient Answer Generation in RAG	Rau et al.	2024	preprint arXiv:2407.09252	https://arxiv.org/abs/2407.09252	S5	compresion_soft	true	medio	COCOM: embeddings de contexto para RAG; matiz API.
gao2022hyde	paper	Precise Zero-Shot Dense Retrieval without Relevance Labels	Gao, Ma, Lin, Callan	2023	ACL 2023	https://aclanthology.org/2023.acl-long.99/	S4	retrieval	true	alto	HyDE: documento hipotético para retrieval; costo extra de tokens.
izacard2021contriever	paper	Unsupervised Dense Information Retrieval with Contrastive Learning	Izacard et al.	2022	TACL 2022	https://aclanthology.org/2022.tacl-1.9/	S4	retrieval	true	alto	Contriever: denso no supervisado; baseline de HyDE.
santhanam2022colbertv2	paper	ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction	Santhanam et al.	2022	NAACL 2022	https://aclanthology.org/2022.naacl-main.272/	S4	rerank	true	alto	ColBERTv2+PLAID; evolución del ColBERT de 2020.
formal2021splade	paper	SPLADE: Sparse Lexical and Expansion Model for First Stage Ranking	Formal, Piwowarski, Clinchant	2021	SIGIR 2021	https://arxiv.org/abs/2107.05720	S4	retrieval	true	alto	Sparse learned; complemento a BM25 de ElMisio, no lo sustituye en C7.
khattab2023dspy	preprint	DSPy: Compiling Declarative Language Model Calls into Self-Improving Pipelines	Khattab et al.	2023	preprint arXiv:2310.03714	https://arxiv.org/abs/2310.03714	S6	software	true	medio	Paper de DSPy; C2: relevar, no implementar (toca S6).
edge2024graphrag	preprint	From Local to Global: A Graph RAG Approach to Query-Focused Summarization	Edge et al.	2024	preprint arXiv:2404.16130	https://arxiv.org/abs/2404.16130	S3	rag	true	medio	GraphRAG Microsoft: preguntas globales sobre corpus; costo de índice.
guo2024lightrag	preprint	LightRAG: Simple and Fast Retrieval-Augmented Generation	Guo et al.	2024	preprint arXiv:2410.05779	https://arxiv.org/abs/2410.05779	S3	rag	true	medio	Grafo dual-level más barato que GraphRAG; no es S5.
gutierrez2024hipporag	paper	HippoRAG: Neurobiologically Inspired Long-Term Memory for Large Language Models	Gutiérrez et al.	2024	NeurIPS 2024	https://arxiv.org/abs/2405.14831	S4	rag	true	alto	Multi-hop con grafo + PageRank; distinto de comprimir top-k.
zhang2023h2o	paper	H2O: Heavy-Hitter Oracle for Efficient Generative Inference of Large Language Models	Zhang et al.	2023	NeurIPS 2023	https://openreview.net/forum?id=RkRrPp7GKO	S6	long_context	true	alto	Evicción de KV-cache; NO es compresión textual S5.
li2024snapkv	preprint	SnapKV: LLM Knows What You are Looking for Before Generation	Li et al.	2024	preprint arXiv:2404.14469	https://arxiv.org/abs/2404.14469	S6	long_context	true	medio	Compresión de KV sin fine-tune; exige control del runtime (no Groq).
kwon2023vllm	paper	Efficient Memory Management for Large Language Model Serving with PagedAttention	Kwon et al.	2023	SOSP 2023	https://arxiv.org/abs/2309.06180	S6	software	true	alto	vLLM: serving local; contraste con Groq API.
zheng2023judging	paper	Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena	Zheng et al.	2023	NeurIPS 2023	https://arxiv.org/abs/2306.05685	S7	evaluacion	true	alto	LLM-as-judge; fundamento de RAGAS/ARES.
liu2023geval	paper	G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment	Liu et al.	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.153/	S7	evaluacion	true	alto	Protocolo de juez GPT-4 con cadena de cotas.
min2023factscore	paper	FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation	Min et al.	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.741/	S7	evaluacion	true	alto	Atomicidad factual; útil si hay gold de trámites.
thakur2021beir	paper	BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models	Thakur et al.	2021	NeurIPS 2021 Datasets	https://openreview.net/forum?id=wCu6T5xFjeJ	S7	benchmark	true	alto	Benchmark de retrieval; no sustituye queries ElMisio.
muennighoff2023mteb	paper	MTEB: Massive Text Embedding Benchmark	Muennighoff et al.	2023	EACL 2023	https://aclanthology.org/2023.eacl-main.148/	S3	benchmark	true	alto	Comparar embedders; ElMisio no reentrena S3 en C7.
yang2018hotpotqa	paper	HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering	Yang et al.	2018	EMNLP 2018	https://aclanthology.org/D18-1259/	S7	benchmark	true	alto	QA multi-hop; usado por CompAct/Adaptive-RAG.
kwiatkowski2019nq	paper	Natural Questions: a Benchmark for Question Answering Research	Kwiatkowski et al.	2019	TACL 2019	https://aclanthology.org/Q19-1026/	S7	benchmark	true	alto	NQ: evidencia de retrieval+QA.
lin2004rouge	paper	ROUGE: A Package for Automatic Evaluation of Summaries	Lin, Chin-Yew	2004	ACL WAS 2004	https://aclanthology.org/W04-1013/	S7	evaluacion	true	alto	ROUGE para resúmenes; baseline si se usa BART/RECOMP.
papineni2002bleu	paper	BLEU: a Method for Automatic Evaluation of Machine Translation	Papineni et al.	2002	ACL 2002	https://aclanthology.org/P02-1040/	S7	evaluacion	true	alto	BLEU; limitado para trámites (n-gramas).
fan2024ragsurvey	paper	A Survey on RAG Meeting LLMs: Towards Retrieval-Augmented Large Language Models	Fan et al.	2024	KDD 2024	https://doi.org/10.1145/3637528.3671470	transversal	survey	true	alto	Survey KDD 2024; complementa gao2023ragsurvey.
zhao2024ragsurvey	survey	Retrieval-Augmented Generation for AI-Generated Content: A Survey	Zhao et al.	2024	preprint arXiv:2402.19473	https://arxiv.org/abs/2402.19473	transversal	survey	true	medio	Segundo survey RAG 2024; duplica panorama.
chen2024rgb	paper	Benchmarking Large Language Models in Retrieval-Augmented Generation	Chen et al.	2024	AAAI 2024	https://arxiv.org/abs/2309.01450	S7	benchmark	true	alto	RGB: ruido, rechazo, robustez de RAG.
wei2022cot	paper	Chain-of-Thought Prompting Elicits Reasoning in Large Language Models	Wei et al.	2022	NeurIPS 2022	https://arxiv.org/abs/2201.11903	S6	fundamentos	true	alto	CoT alarga prompts; otra razón para comprimir.
devlin2019bert	paper	BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding	Devlin et al.	2019	NAACL 2019	https://aclanthology.org/N19-1423/	S4	fundamentos	true	alto	BERT: base de cross-encoders y SBERT.
radford2019language	preprint	Language Models are Unsupervised Multitask Learners	Radford et al.	2019	OpenAI technical report	https://cdn.openai.com/better-language-models/language_models_are_unsupervised_multitask_learners.pdf	S5	fundamentos	true	medio	GPT-2: LM pequeño típico de LLMLingua/Selective Context.
dubey2024llama3	preprint	The Llama 3 Herd of Models	Dubey et al. / Grattafiori et al.	2024	preprint arXiv:2407.21783	https://arxiv.org/abs/2407.21783	S6	fundamentos	true	medio	Llama 3: familia servida por Groq.
chen2024bgem3	preprint	BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings	Chen et al.	2024	preprint arXiv:2402.03216	https://arxiv.org/abs/2402.03216	S3	retrieval	true	medio	BGE-M3: embedder moderno; no reindexar ElMisio salvo C3.
jiang2023flare	paper	Active Retrieval Augmented Generation	Jiang et al.	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.495/	S4	rag	true	alto	FLARE: retrieval activo durante generación; rompe CandidateSet único (C6).
wang2023query2doc	paper	Query2doc: Query Expansion with Large Language Models	Wang, Yang, Wei	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.585/	S4	retrieval	true	alto	Expande la query; costo de tokens en S4, no comprime S5.
xiong2021ance	paper	Approximate Nearest Neighbor Negative Contrastive Learning for Dense Text Retrieval	Xiong et al.	2021	ICLR 2021	https://arxiv.org/abs/2007.00808	S4	retrieval	true	alto	ANCE: denso con negativos; línea DPR.
robertson2009bm25	libro	The Probabilistic Relevance Framework: BM25 and Beyond	Robertson, Zaragoza	2009	Foundations and Trends in IR	https://doi.org/10.1561/1500000019	S4	retrieval	true	alto	BM25: pata léxica del híbrido ElMisio.
peng2023yarn	preprint	YaRN: Efficient Context Window Extension of Large Language Models	Peng et al.	2023	preprint arXiv:2309.00071	https://arxiv.org/abs/2309.00071	S2	long_context	true	medio	Extiende ventana; alternativa a comprimir (C3: no aplica a Groq fijo).
chen2023longlora	paper	LongLoRA: Efficient Fine-tuning of Long-Context Large Language Models	Chen et al.	2024	ICLR 2024	https://arxiv.org/abs/2309.12307	S6	long_context	true	alto	Fine-tune de contexto largo; fuera de Groq caja negra.
chen2023posinterp	preprint	Extending Context Window of Large Language Models via Positional Interpolation	Chen et al.	2023	preprint arXiv:2306.15595	https://arxiv.org/abs/2306.15595	S2	long_context	true	medio	Position Interpolation; mismo matiz que YaRN.
li2025empiricalpc	preprint	An Empirical Study on Prompt Compression for Large Language Models	Zhang, Li, Lan, Wang, Wang	2025	preprint arXiv:2505.00019	https://arxiv.org/abs/2505.00019	S5	survey	false	medio	Compara 6 métodos en 13 datasets (LongBench, QA, news); alerta de más alucinaciones. Mismo grupo que PCToolkit.
tan2024lloco	paper	LLoCO: Learning Long Contexts Offline	Tan et al.	2024	EMNLP 2024	https://aclanthology.org/2024.emnlp-main.975/	S5	compresion_soft	true	alto	Compresión offline a embeddings; no es el compare API.
cao2024qgc	paper	Retaining Key Information under High Compression Ratios: Query-Guided Compressor for LLMs	Cao et al.	2024	ACL 2024	https://aclanthology.org/2024.acl-long.685/	S5	compresion_hard	true	alto	QGC: compresor guiado por query; familia LongLLMLingua.
jung2024favicomp	preprint	FAVICOMP: Familiarity-Aware Evidence Compression for Retrieval-Augmented Generation	Jung et al.	2024	preprint arXiv:2409.12468	https://arxiv.org/abs/2409.12468	S5	compresion_hard	true	medio	Comprime evidencia RAG según familiaridad del LLM.
lyu2024crudrag	preprint	CRUD-RAG: A Comprehensive Chinese Benchmark for Retrieval-Augmented Generation of Large Language Models	Lyu et al.	2024	preprint arXiv:2401.17043	https://arxiv.org/abs/2401.17043	S7	benchmark	true	medio	CRUD sobre docs; idea de escenarios (crear/leer/actualizar) para C5.
niu2024ragtruth	paper	RAGTruth: A Hallucination Corpus for Developing Trustworthy Retrieval-Augmented Language Models	Niu et al.	2024	ACL 2024	https://arxiv.org/abs/2401.00396	S7	evaluacion	true	alto	Corpus de alucinación RAG; útil para auditar compresión legal.
openai2023gpt4	preprint	GPT-4 Technical Report	OpenAI	2023	preprint arXiv:2303.08774	https://arxiv.org/abs/2303.08774	S6	fundamentos	true	medio	Juez/API de referencia; Groq es el generador del TFC.
raffel2020t5	paper	Exploring the Limits of Transfer Learning with a Unified Text-to-Text Transformer	Raffel et al.	2020	JMLR 2020	https://jmlr.org/papers/v21/20-074.html	S5	fundamentos	true	alto	T5: seq2seq; familia de compresores abstractivos.
bajaj2016msmarco	preprint	MS MARCO: A Human Generated MAchine Reading COmprehension Dataset	Bajaj et al.	2016	preprint arXiv:1611.09268	https://arxiv.org/abs/1611.09268	S7	benchmark	true	medio	Pasajes + ranking; preentrenamiento de MiniLM/cross-encoders.
trivedi2023ircot	paper	Interleaving Retrieval with Chain-of-Thought Reasoning for Knowledge-Intensive Multi-Step Questions	Trivedi et al.	2023	ACL 2023	https://aclanthology.org/2023.acl-long.557/	S4	rag	true	alto	IRCoT: retrieval intercalado; rompe igualdad de candidatos C6.
shao2023iterretgen	paper	Enhancing Retrieval-Augmented Large Language Models with Iterative Retrieval-Generation Synergy	Shao et al.	2023	Findings EMNLP 2023	https://aclanthology.org/2023.findings-emnlp.620/	S4	rag	true	alto	ITER-RETGEN; mismo matiz C6 que FLARE.
liskavets2024cpc	preprint	Prompt Compression with Context-Aware Sentence Encoding for Fast and Improved LLM Inference	Liskavets et al.	2025	AAAI 2025 / arXiv:2409.01227	https://arxiv.org/abs/2409.01227	S5	compresion_hard	true	medio	CPC: ranking de oraciones por embeddings; cerca del pruning semántico del anteproyecto.
repo_llmlingua	repo	microsoft/LLMLingua	Microsoft	2024	GitHub MIT	https://github.com/microsoft/LLMLingua	S5	software	false	na	Implementación oficial LLMLingua/2; extra pip del prototipo.
repo_faiss	repo	facebookresearch/faiss	Meta FAIR	2017	GitHub MIT	https://github.com/facebookresearch/faiss	S3	software	false	na	Biblioteca del índice ElMisio; no se reemplaza en C7.
repo_ragas	repo	explodinggradients/ragas	Exploding Gradients	2024	GitHub Apache-2.0	https://github.com/explodinggradients/ragas	S7	software	false	na	Lib del paper RAGAS; Observer pendiente de llenar.
repo_sentence_transformers	biblioteca	UKPLab/sentence-transformers	Reimers / UKP	2019	GitHub Apache-2.0	https://github.com/UKPLab/sentence-transformers	S4	software	false	na	Cross-encoder y embeddings; lista corta C7.
repo_transformers	biblioteca	huggingface/transformers	Hugging Face	2020	GitHub Apache-2.0	https://github.com/huggingface/transformers	S5	software	false	na	BART/summarization y tokenizers.
repo_llamaindex	framework	run-llama/llama_index	LlamaIndex	2023	GitHub MIT	https://github.com/run-llama/llama_index	transversal	software	false	na	Orquestador; C2: relevar no implementar.
repo_dspy	framework	stanfordnlp/dspy	Stanford NLP	2023	GitHub MIT	https://github.com/stanfordnlp/dspy	S6	software	false	na	Compila pipelines LM; C2: no instalar (toca S6).
repo_haystack	framework	deepset-ai/haystack	deepset	2023	GitHub Apache-2.0	https://github.com/deepset-ai/haystack	transversal	software	false	na	Pipeline RAG industrial; contraste de arquitectura, no se monta sobre ElMisio.
repo_autorag	framework	Marker-Inc-Korea/AutoRAG	Marker Inc.	2024	GitHub Apache-2.0	https://github.com/Marker-Inc-Korea/AutoRAG	transversal	software	false	na	AutoML de RAG; C2: relevar no implementar.
repo_graphrag	repo	microsoft/graphrag	Microsoft Research	2024	GitHub MIT	https://github.com/microsoft/graphrag	S3	software	false	na	Artefacto de Edge et al.; índice grafo, no S5.
repo_tiktoken	biblioteca	openai/tiktoken	OpenAI	2023	GitHub MIT	https://github.com/openai/tiktoken	S2	software	false	na	Conteo BPE de modelos OpenAI/compatibles; TokenCounter real.
repo_vllm	repo	vllm-project/vllm	vLLM	2023	GitHub Apache-2.0	https://github.com/vllm-project/vllm	S6	software	false	na	Serving local PagedAttention; alternativa a Groq en lab, no en ElMisio prod.
repo_llamacpp	repo	ggml-org/llama.cpp	ggerganov	2023	GitHub MIT	https://github.com/ggerganov/llama.cpp	S6	software	false	na	Inferencia local GGUF; contraste de costo vs API.
repo_ollama	software	ollama/ollama	Ollama	2023	GitHub MIT	https://github.com/ollama/ollama	S6	software	false	na	UX local de LLMs; no es el generador del experimento.
sdk_groq	sdk	groq/groq-python	Groq	2024	GitHub Apache-2.0	https://github.com/groq/groq-python	S6	software	false	na	Cliente oficial de la API caja negra del TFC.
repo_litellm	biblioteca	BerriAI/litellm	BerriAI	2023	GitHub MIT	https://github.com/BerriAI/litellm	S6	software	false	na	Proxy multi-proveedor; útil si se compara Groq vs otro juez.
repo_trulens	framework	truera/trulens	TruEra	2023	GitHub MIT	https://github.com/truera/trulens	S7	software	false	na	Eval RAG con feedback functions; alternativa a RAGAS.
repo_deepeval	biblioteca	confident-ai/deepeval	Confident AI	2024	GitHub Apache-2.0	https://github.com/confident-ai/deepeval	S7	software	false	na	Métricas G-Eval-like; candidato C5 si RAGAS no cubre.
repo_phoenix	software	Arize-ai/phoenix	Arize	2024	GitHub Elastic-2.0	https://github.com/Arize-ai/phoenix	S7	software	false	na	Observabilidad de traces RAG; no es métrica de paper.
repo_langfuse	software	langfuse/langfuse	Langfuse	2024	GitHub MIT	https://github.com/langfuse/langfuse	S7	software	false	na	Trazas de prompts/tokens; encaje con JSONL de evaluación.
repo_pymupdf	biblioteca	pymupdf/PyMuPDF	Artifex	2023	GitHub AGPL/comercial	https://github.com/pymupdf/PyMuPDF	S1	software	false	na	Ingesta de los 8 PDFs; usado en tesis similares (Chalmers).
repo_pypdf	biblioteca	py-pdf/pypdf	pypdf	2023	GitHub BSD	https://github.com/py-pdf/pypdf	S1	software	false	na	Extracción PDF liviana; alternativa a PyMuPDF.
repo_unstructured	biblioteca	Unstructured-IO/unstructured	Unstructured	2023	GitHub Apache-2.0	https://github.com/Unstructured-IO/unstructured	S3	software	false	na	Particionado de documentos; C4 versiona PDFs, no el parser.
repo_docling	biblioteca	docling-project/docling	IBM Research	2024	GitHub MIT	https://github.com/docling-project/docling	S3	software	false	na	PDF a estructura; útil si C4 re-parsea trámites.
repo_hnswlib	biblioteca	nmslib/hnswlib	NMSLIB	2018	GitHub Apache-2.0	https://github.com/nmslib/hnswlib	S3	software	false	na	HNSW embebible; paper malkov2018efficient.
repo_flagembedding	biblioteca	FlagOpen/FlagEmbedding	BAAI	2023	GitHub MIT	https://github.com/FlagOpen/FlagEmbedding	S3	software	false	na	BGE / rerankers; apoyo a sentence-transformers.
repo_colbert	repo	stanford-futuredata/ColBERT	Stanford	2020	GitHub MIT	https://github.com/stanford-futuredata/ColBERT	S4	software	false	na	Código ColBERT/v2; C2 matiz: no sustituir FAISS.
repo_pyserini	biblioteca	castorini/pyserini	Castorini	2021	GitHub Apache-2.0	https://github.com/castorini/pyserini	S4	software	false	na	IR reproducible (BM25/dense); referencia de laboratorio.
repo_rankbm25	biblioteca	dorianbrown/rank_bm25	Brown	2020	GitHub Apache-2.0	https://github.com/dorianbrown/rank_bm25	S4	software	false	na	BM25 puro en Python; pata léxica posible del híbrido.
repo_ragatouille	biblioteca	AnswerDotAI/RAGatouille	Answer.AI	2024	GitHub Apache-2.0	https://github.com/AnswerDotAI/RAGatouille	S4	software	false	na	ColBERT fácil para RAG; C2 incluir con matiz.
repo_chroma	software	chroma-core/chroma	Chroma	2023	GitHub Apache-2.0	https://github.com/chroma-core/chroma	S3	software	false	na	Vector DB embebida; ElMisio ya tiene FAISS.
repo_qdrant	software	qdrant/qdrant	Qdrant	2023	GitHub Apache-2.0	https://github.com/qdrant/qdrant	S3	software	false	na	Vector DB; no se migra el índice institucional.
repo_pgvector	software	pgvector/pgvector	pgvector	2023	GitHub PostgreSQL	https://github.com/pgvector/pgvector	S3	software	false	na	ANN en Postgres; contraste de infra, no del experimento S5.
repo_langgraph	framework	langchain-ai/langgraph	LangChain	2024	GitHub MIT	https://github.com/langchain-ai/langgraph	transversal	software	false	na	Grafos de agentes; fuera de Adapter S5.
repo_compact	repo	dmis-lab/CompAct	DMIS Lab	2024	GitHub	https://github.com/dmis-lab/compact	S5	software	false	na	Código de Yoon et al. EMNLP 2024.
repo_spacy	biblioteca	explosion/spaCy	Explosion	2015	GitHub MIT	https://github.com/explosion/spaCy	S5	software	false	na	Selective Context usa SpaCy para frases; dependencia del pruning.
repo_survey_pc	repo	ZongqianLi/Prompt-Compression-Survey	Li et al.	2024	GitHub	https://github.com/ZongqianLi/Prompt-Compression-Survey	S5	software	false	na	Índice vivo del survey 2410.12388.
luna2024usfq	tesis_grado	Implementación y optimización de un chatbot mediante RAG para un asistente administrativo USFQ	Luna Aguirre, Juan Diego	2024	USFQ, Ingeniería en Ciencias de la Computación	http://repositorio.usfq.edu.ec/handle/23000/14572	transversal	tesis	false	na	Chatbot institucional sobre info de universidad; no compara compresores S5.
leon2026udla	tesis_maestria	Implementación de un chatbot con PLN para programas de intercambio en la UDLA	León Morillo, Joaquín Andrés; Larrea Araujo, César Alberto	2026	UDLA, Maestría en IA Aplicada	https://dspace.udla.edu.ec/jspui/bitstream/33000/19601/1/UDLA-EC-TMIAA-2026-147.pdf	transversal	tesis	false	na	RAG sobre normativa de movilidad; prototipo Colab, sin comparación de tokens.
nilsson2025chalmers	tesis_maestria	Design and Evaluation of a RAG Chatbot in an Industrial Setting	Nilsson, Rasmus; Rosman, Oscar	2025	Chalmers University of Technology / Volvo GTT	https://odr.chalmers.se/items/879679b2-6802-4e9e-9190-e9b2ef4ee867	transversal	tesis	false	na	RAG industrial FAISS+PyMuPDF+PDF; eval de usabilidad, no de compresión.
palacios2024urjc	tfc	Aplicación de la inteligencia artificial en la fase de licitación de proyectos TIC	Pila Palacios, Aitor	2024	URJC, TFG	https://burjcdigital.urjc.es/bitstreams/5678bfe0-6747-41bb-9691-21c83e344565/download	transversal	tesis	false	na	RAG para requisitos de licitaciones; dominio admin. pública cercano a ElMisio.
dearriba2024uva	tfc	Creación de una IA optimizada para la asignatura de Fundamentos de Programación	de Arriba Mendizábal, Pablo	2024	Universidad de Valladolid, TFG Ing. Informática	https://uvadoc.uva.es/bitstream/handle/10324/79181/TFG-G7643.pdf?isAllowed=y&sequence=1	transversal	tesis	false	na	Chatbot RAG+Moodle; estudia parámetros RAG, no familias S5.
rodrigues2024ulisboa	tesis_maestria	Retrieval-Augmented Generative AI Chatbot	Rodrigues, Rita	2024	Universidade de Lisboa, MSc Ciência de Dados	https://repositorio.ulisboa.pt/entities/publication/e14e58be-7a48-4886-a442-055615588fab	transversal	tesis	false	na	Evalúa RAG vs alucinación (MS MARCO + guía local); cercano a C5.
marroquin2024indecopi	tesis_maestria	Diseño de un Asistente Inteligente RAG para la CEB de INDECOPI	Marroquin Balarezo, María Pía et al.	2024	UPC Perú, Data Science	https://repositorioacademico.upc.edu.pe/handle/10757/684330	transversal	tesis	false	na	Chatbot gubernamental legal (resoluciones); chunk/summary, no experimento de tokens.
husain2025brilliance	paper_aplicado	Development of an Academic Services Chatbot Based on Retrieval-Augmented Generation (RAG)	Husain, Wibisono, Anisyah	2025	Brilliance: Research of Artificial Intelligence	https://doi.org/10.47709/brilliance.v5i2.6719	S7	tesis	false	na	Chatbot universitario + RAGAS (faithfulness 0.91); trabajo similar de evaluación.
pu2024stylecompress	paper	Style-Compress: An LLM-Based Prompt Compression Framework Considering Task-Specific Styles	Pu, He, Wan	2024	Findings EMNLP 2024	https://aclanthology.org/2024.findings-emnlp.851/	S5	compresion_hard	false	alto	Elige estilo extractivo vs abstractivo; encaje trámites extractivos y Groq.
hwang2025exit	paper	EXIT: Context-Aware Extractive Compression for Enhancing Retrieval-Augmented Generation	Hwang, Cho, Jeong et al.	2025	Findings ACL 2025	https://aclanthology.org/2025.findings-acl.253/	S5	compresion_hard	false	alto	Compresión extractiva de oraciones plug-and-play RAG; compatible con Groq.
xia2025tokenskip	paper	TokenSkip: Controllable Chain-of-Thought Compression in LLMs	Xia, Leong, Wang et al.	2025	EMNLP 2025	https://aclanthology.org/2025.emnlp-main.165/	S5	compresion_hard	false	alto	Comprime tokens de razonamiento (salida), no el contexto RAG; contraste S5 input.
zhang2025pctoolkit	paper	PCToolkit: A Unified Plug-and-Play Prompt Compression Toolkit of Large Language Models	Zhang, Li, Lan et al.	2025	IJCAI 2025 Demo	https://arxiv.org/abs/2403.17411	S7	software	false	medio	Toolkit (Selective Context, LLMLingua-1/2, LongLLMLingua, SCRL, KiS) para comparar ratios.
jha2024characterizing	paper	Characterizing Prompt Compression Methods for Long Context Inference	Jha, Erdogan, Kim, Keutzer, Gholami	2024	ICML 2024 Workshop ES-FoMo II	https://arxiv.org/abs/2407.08892	S5	survey	false	alto	El más cercano a ElMisio: mismo protocolo (extractivo vs abstractivo vs token pruning) sobre LongBench/HotpotQA/MuSiQue.
verma2024contextualsurvey	survey	Contextual Compression in Retrieval-Augmented Generation for Large Language Models: A Survey	Verma, Sourav	2024	preprint arXiv:2409.13385	https://arxiv.org/abs/2409.13385	S5	survey	false	medio	Survey centrado en compresión contextual para RAG (no el survey RAG general de Gao).
wang2024bestrag	paper	Searching for Best Practices in Retrieval-Augmented Generation	Wang et al.	2024	EMNLP 2024	https://aclanthology.org/2024.emnlp-main.981/	S5	survey	false	alto	Compara RECOMP vs LongLLMLingua (y otras piezas RAG) en NQ, TriviaQA y HotpotQA; recomienda RECOMP.
luo2025attncomp	paper	AttnComp: Attention-Guided Adaptive Context Compression for Retrieval-Augmented Generation	Luo, Cao, Luo	2025	Findings EMNLP 2025	https://aclanthology.org/2025.findings-emnlp.449/	S5	compresion_hard	false	alto	Tabla vs RECOMP, CompAct, LongLLMLingua, EXIT, Provence; HotpotQA/2Wiki/MuSiQue. White-box (atención).
yun2026itercomp	paper	IterCOMP: Reasoning-aware Adaptive Prompt Compression for Multi-hop Question Answering	Yun, Kim	2026	ACL 2026	https://aclanthology.org/2026.acl-long.1559/	S5	compresion_hard	false	alto	Compara LLMLingua, LongLLMLingua, LLMLingua-2, RECOMP, Selective Context, R2C en HotpotQA/2Wiki/MuSiQue.
repo_selective_context	repo	liyucheng09/Selective_Context	Li et al.	2023	GitHub	https://github.com/liyucheng09/Selective_Context	S5	software	false	na	Código de Selective Context; baseline de los estudios comparativos.
fei2025ehpc	paper	Efficient Prompt Compression with Evaluator Heads for Long-Context Transformer Inference	Fei, Niu, Xie, Liu, Bai, Han	2025	NeurIPS 2025	https://openreview.net/forum?id=yOs12gdsaL	S5	compresion_hard	false	alto	Tabla head-to-head vs Selective Context, LLMLingua, LongLLMLingua, LLMLingua-2 en LongBench.
bai2023longbench	paper	LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding	Bai et al.	2024	ACL 2024	https://aclanthology.org/2024.acl-long.172/	S7	benchmark	false	alto	Dataset estándar de los estudios comparativos de compresión (multi-doc QA tipo RAG).
yang2023prca	paper	PRCA: Fitting Black-Box Large Language Models for Retrieval Question Answering via Pluggable Reward-Driven Contextual Adapter	Yang et al.	2023	EMNLP 2023	https://aclanthology.org/2023.emnlp-main.36/	S5	compresion_hard	false	alto	Compresor abstractivo para RAG caja negra; se usa como baseline en Jha 2024.
repo_pctoolkit	repo	3DAgentWorld/Toolkit-for-Prompt-Compression	Zhang et al.	2024	GitHub	https://github.com/3DAgentWorld/Toolkit-for-Prompt-Compression	S7	software	false	na	Código de PCToolkit + estudio empírico; 6 compresores enchufables.
jung2024pcrl	paper	Discrete Prompt Compression with Reinforcement Learning	Jung, Kim	2024	IEEE Access	https://arxiv.org/abs/2308.08758	S5	compresion_hard	false	alto	PCRL poda tokens discretos sin gradientes del LLM destino; aplicable a Groq.
liu2023tcrallm	paper	TCRA-LLM: Token Compression Retrieval Augmented Large Language Model for Inference Cost Reduction	Liu, Li, Xiang et al.	2023	Findings EMNLP 2023	https://aclanthology.org/2023.findings-emnlp.655/	S5	compresion_hard	false	alto	Compresión de tokens RAG para bajar costo de API comercial; mismo régimen ElMisio.
nagle2024fundamentallimits	paper	Fundamental Limits of Prompt Compression: A Rate-Distortion Framework for Black-Box Language Models	Nagle, Girish, Bondaschi et al.	2024	NeurIPS 2024	https://openreview.net/forum?id=TeBKVfhP2M	S7	survey	false	alto	Compresión query-aware es crítica en LLMs caja negra; marco teórico del experimento.
louis2025pisco	paper	PISCO: Pretty Simple Compression for Retrieval-Augmented Generation	Louis, Déjean, Clinchant	2025	Findings ACL 2025	https://aclanthology.org/2025.findings-acl.800/	S5	compresion_soft	false	alto	Soft compression RAG por destilación; exige fine-tune, Groq no lo permite.
cai2024pyramidkv	preprint	PyramidKV: Dynamic KV Cache Compression based on Pyramidal Information Funneling	Cai, Zhang, Gao et al.	2025	COLM 2025 / arXiv:2406.02069	https://arxiv.org/abs/2406.02069	S6	long_context	false	medio	Presupuesto KV piramidal; eficiencia de serving, no de factura Groq.
tang2024quest	paper	Quest: Query-Aware Sparsity for Efficient Long-Context LLM Inference	Tang, Zhao, Zhu et al.	2024	ICML 2024	https://proceedings.mlr.press/v235/tang24l.html	S6	long_context	false	alto	Selecciona páginas de KV según la query; no reduce el prompt enviado a la API.
xiao2024duoattention	paper	DuoAttention: Efficient Long-Context LLM Inference with Retrieval and Streaming Heads	Xiao, Tang, Zuo et al.	2025	ICLR 2025	https://arxiv.org/abs/2410.10819	S6	long_context	false	alto	Full KV solo en retrieval heads; ElMisio no controla heads de Llama en Groq.
mohtashami2023landmark	paper	Landmark Attention: Random-Access Infinite Context Length for Transformers	Mohtashami, Jaggi	2023	NeurIPS 2023	https://arxiv.org/abs/2305.16300	S6	long_context	false	alto	Tokens landmark; arquitectura del Transformer, no un reducer textual hacia Groq.
srinivasan2022quill	paper	QUILL: Query Intent with Large Language Models using Retrieval Augmentation and Multi-stage Distillation	Srinivasan, Raman, Samanta et al.	2022	EMNLP 2022 Industry	https://aclanthology.org/2022.emnlp-industry.50/	S4	rag	false	alto	NO es S5: destila un LLM con retrieval a un student corto.
izacard2023atlas	paper	Atlas: Few-shot Learning with Retrieval Augmented Language Models	Izacard, Lewis, Lomeli et al.	2023	JMLR 2023	https://arxiv.org/abs/2208.03299	S4	rag	false	alto	RAG few-shot con retriever+LM juntos; contraste: ElMisio no fine-tunea Groq.
khattab2022dsp	preprint	Demonstrate-Search-Predict: Composing retrieval and language models for knowledge-intensive NLP	Khattab, Santhanam, Li et al.	2022	preprint arXiv:2212.14024	https://arxiv.org/abs/2212.14024	S4	rag	false	medio	Precursor de DSPy; orquestar retrieve+LM sin un RAG monolítico.
huang2024ragsurvey	survey	A Survey on Retrieval-Augmented Text Generation for Large Language Models	Huang, Huang	2024	preprint arXiv:2404.10981	https://arxiv.org/abs/2404.10981	transversal	survey	false	medio	Pipeline IR: pre/post-retrieval; ubica compress/rerank.
yu2024ragevalsurvey	survey	Evaluation of Retrieval-Augmented Generation: A Survey	Yu, Gan, Zhang et al.	2024	preprint arXiv:2405.07437	https://arxiv.org/abs/2405.07437	S7	survey	false	medio	Marco de métricas retrieval vs generation; complementa RAGAS (C5).
peng2024graphragsurvey	survey	Graph Retrieval-Augmented Generation: A Survey	Peng, Zhu, Liu et al.	2024	preprint arXiv:2408.08921	https://arxiv.org/abs/2408.08921	S3	survey	false	medio	Panorama GraphRAG; contraste con FAISS plano de ElMisio.
wu2024ragnlp	survey	Retrieval-Augmented Generation for Natural Language Processing: A Survey	Wu, Xiong, Cui et al.	2024	preprint arXiv:2407.13193	https://arxiv.org/abs/2407.13193	transversal	survey	false	medio	Retriever, fusiones, evaluación e industria.
swacha2025ragedu	survey	Retrieval-Augmented Generation (RAG) Chatbots for Education: A Survey of Applications	Swacha, Gracel	2025	Applied Sciences	https://doi.org/10.3390/app15084234	transversal	survey	false	alto	47 chatbots RAG educativos, incl. tesis en repositorios.
rodriguez2026ayuntamiento	tfc	Chatbot para ayuntamiento: consultas ciudadanas a documentación municipal basado en LLMs	Rodríguez Godoy, José Alberto	2026	Universidad de Granada	https://digibug.ugr.es/handle/10481/112845	transversal	tesis	false	na	El caso de uso más cercano: RAG municipal/trámites; no compara compresores S5.
torres2025contratacion	tesis_maestria	Diseño y evaluación comparativa de tecnologías avanzadas para sistemas de Pregunta-Respuesta sobre contratación pública	Torres Jiménez, Carlos Miguel	2025	Universitat Oberta de Catalunya	https://hdl.handle.net/10609/153401	transversal	tesis	false	na	Compara Fine-tune vs FAISS vs RAG híbrido en contratación pública; no tokens S5.
collado2024entidades	tesis_maestria	Implementación de técnicas de RAG sobre LLM para extracción y generación de documentos en entidades públicas	Collado Alonso, Miguel Ángel	2024	Universidad de Valladolid	https://uvadoc.uva.es/handle/10324/71509	transversal	tesis	false	na	Chatbot RAG de entidad pública; compara LLM locales, no recorte de contexto.
garcia2025normativa	tesis_grado	Desarrollo de una aplicación basada en técnicas RAG y LLM para asistencia normativa	García Rubio, Rodrigo	2025	Universidad de Valladolid	https://uvadoc.uva.es/handle/10324/79363	transversal	tesis	false	na	Asistente RAG legal sin reentrenar el LLM; producto, no métricas tokens.
rodriguez2025procurement	tesis_maestria	Development of a ChatBot with generative AI for public procurement questions	Rodríguez Bares, Silvia	2025	UPV/EHU	https://addi.ehu.eus/handle/10810/75410	transversal	tesis	false	na	Fine-tune vs RAG sobre Ley 9/2017; elige RAG. No LLMLingua.
miralles2026upm	tesis_maestria	Diseño e implementación de un asistente conversacional RAG sobre la normativa de la UPM	Miralles Martín, Carmen	2026	Universidad Politécnica de Madrid	https://oa.upm.es/94615/	transversal	tesis	false	na	RAG institucional híbrido léxico+semántico; PDF completo restringido a campus.
anguita2024upm	tesis_grado	Diseño de un asistente virtual configurable para distintos ámbitos usando IA generativa y RAG	Anguita Bonet, Sergio	2024	Universidad Politécnica de Madrid	https://oa.upm.es/83380/1/TFG_SERGIO_ANGUITA_BONET.pdf	transversal	tesis	false	na	Asistente RAG configurable universitario; no compara tokens.
andreetto2025uba	tesis_maestria	Prototipo de chatbot RAG para asistir en el acceso al conocimiento interno de organizaciones	Andreetto, Enzo Javier	2025	UBA Facultad de Ingeniería	https://bibliotecadigital.fi.uba.ar/items/show/20052	transversal	tesis	false	na	Tesis argentina RAG organizacional; datos sintéticos, no compresión.
massotto2025uba	tesis_maestria	Desarrollo de un chatbot especializado para optimizar la búsqueda en documentos propietarios	Massotto, Fabián Alejandro	2025	UBA Facultad de Ingeniería	https://bibliotecadigital.fi.uba.ar/items/show/20081	transversal	tesis	false	na	Chatbot multi-agente sobre docs propietarios; no aísla trade-off tokens.
hermosilla2025unca	tesis_grado	Desarrollo e implementación de un asistente chatbot en la cátedra Informática	Hermosilla Pedraza, Jorge	2025	Universidad Nacional de Catamarca	https://riaa-tecno.unca.edu.ar/handle/123456789/1247	transversal	tesis	false	na	RAG universitario argentino sobre PDFs de cátedra.
tafur2025nachabot	tesis_maestria	Nachabot: modelo de IA como asistente al proceso de admisión de la UNAL	Tafur Devia, Cristian David	2025	Universidad Nacional de Colombia	https://repositorio.unal.edu.co/items/cc85293f-8406-4841-9a5c-8791372c1d3e	transversal	tesis	false	na	Trámites de admisión + groundedness/latencia; compara LLM, no S5.
saavedra2026peticion	tesis_maestria	Uso de IA generativa para la creación de borradores de respuestas a derechos de petición	Saavedra Alvarado, Harold Nicolás	2026	Universidad Distrital Francisco José de Caldas	https://repository.udistrital.edu.co/items/7b6f0595-2721-4e7f-8a36-29d5b8534f7a	transversal	tesis	false	na	RAG gubernamental colombiano (oficios); no chatbot de consulta ni tokens.
guerra2025unlu	paper_aplicado	Sistema RAG para el acceso a información académica	Guerra, Monti, Fernández	2025	CACIC 2025 / SEDICI-UNLP	https://sedici.unlp.edu.ar/handle/10915/191535	transversal	tesis	false	na	RAG sobre PDFs institucionales argentinos; paper corto, sin compresión.
turrini2025unimore	tesis_maestria	Turning Civil Engineering Documents into Conversations: Design and Evaluation of a RAG Chatbot	Turrini, Alessio Romano	2025	Università di Modena e Reggio Emilia	https://unitesi.unimore.it/handle/20.500.14251/5323	S7	tesis	false	na	Compara chunking vs summarization + RAGAS; dominio ingeniería, no AAPP.
bergstrom2025liu	tesis_maestria	Optimization of Data Representations for RAG-Based Chatbots	Bergström, Hörnberg	2025	Linköping University / Ericsson	https://www.diva-portal.org/smash/get/diva2:1965487/FULLTEXT01.pdf	S3	tesis	false	na	Compara chunking y alinea métricas con juicio humano; no LLMLingua.
kulish2026su	tesis_maestria	Evaluating Modular Retrieval-Augmented Generation: Språkrådet Language Advice Corpus	Kulish, Vadym	2026	Stockholm University	https://su.diva-portal.org/smash/get/diva2:2075387/FULLTEXT01.pdf	S4	tesis	false	na	Compara módulos RAG (CRAG, GraphRAG) con LLM-as-judge; no presupuesto de tokens.
teklehaimanot2025kth	tesis_grado	Comparison of RAG in Clinical Note Recommendation: RAGAS-Based Evaluation of VectorRAG and GraphRAG	Teklehaimanot, Becker	2025	KTH Royal Institute of Technology	https://www.diva-portal.org/smash/get/diva2:2039541/FULLTEXT01.pdf	S7	tesis	false	na	A/B VectorRAG vs GraphRAG con RAGAS; dominio clínico, no compresión.
nagarajan2025policybot	paper_aplicado	PolicyBot — Reliable Question Answering over Policy Documents	Nagarajan, Kumar, Santhiappan	2025	preprint arXiv:2511.13489	https://arxiv.org/abs/2511.13489	transversal	tesis	false	medio	QA cívico con rerank y citas; no LLMLingua ni Likert.
xu2024grasp	paper_aplicado	GRASP: Municipal Budget AI Chatbots for Enhancing Civic Engagement	Xu, Wang, Leung, Gu	2024	IEEE BigData 2024 / arXiv:2503.23299	https://arxiv.org/abs/2503.23299	transversal	tesis	false	medio	Chatbot municipal de presupuesto RAG+ReAct; no compara compresión.
kalra2024hyparag	paper_aplicado	HyPA-RAG: A Hybrid Parameter Adaptive RAG System for AI Legal and Policy Applications	Kalra, Wu, Gulley et al.	2024	preprint arXiv:2409.09046	https://arxiv.org/abs/2409.09046	S4	tesis	false	medio	RAG legal/policy híbrido; ajusta parámetros para reducir tokens (cercano a C3).
papageorgiou2025egov	paper_aplicado	Hybrid Multi-Agent GraphRAG for E-Government: Towards a Trustworthy AI Assistant	Papageorgiou, Sarlis, Maragoudakis, Tjortjis	2025	Applied Sciences	https://doi.org/10.3390/app15116315	S3	tesis	false	alto	Asistente e-government GraphRAG; no mide eficiencia de tokens.
qu2025semanticchunking	paper	Is Semantic Chunking Worth the Computational Cost?	Qu, Tu, Bao	2025	Findings NAACL 2025	https://aclanthology.org/2025.findings-naacl.114/	S3	benchmark	false	alto	Compara chunking semántico vs fixed-size; no cubre S5.
repo_semantic_kernel	framework	microsoft/semantic-kernel	Microsoft	2023	GitHub MIT	https://github.com/microsoft/semantic-kernel	transversal	software	false	na	Orquestador .NET/Python; C2: relevar no implementar.
repo_txtai	framework	neuml/txtai	NeuML	2022	GitHub Apache-2.0	https://github.com/neuml/txtai	transversal	software	false	na	Embeddings+SQL+RAG embebido; no sustituye ElMisio.
repo_fastrag	framework	IntelLabs/fastRAG	Intel Labs	2024	GitHub Apache-2.0 (archivado)	https://github.com/IntelLabs/fastRAG	transversal	software	false	na	Pipelines RAG Intel; archivado, no se instala.
repo_verba	software	weaviate/Verba	Weaviate	2024	GitHub BSD	https://github.com/weaviate/Verba	transversal	software	false	na	RAG UI sobre Weaviate; no el experimento S5.
repo_scann	biblioteca	google-research/scann	Google Research	2020	GitHub Apache-2.0	https://github.com/google-research/google-research/tree/master/scann	S3	software	false	na	ANN de Google; ElMisio ya usa FAISS.
repo_annoy	biblioteca	spotify/annoy	Spotify	2017	GitHub Apache-2.0	https://github.com/spotify/annoy	S3	software	false	na	ANN de árboles; contraste de índice, no S5.
repo_milvus	software	milvus-io/milvus	Zilliz	2019	GitHub Apache-2.0	https://github.com/milvus-io/milvus	S3	software	false	na	Vector DB; no se migra el índice institucional.
repo_weaviate	software	weaviate/weaviate	Weaviate	2019	GitHub BSD	https://github.com/weaviate/weaviate	S3	software	false	na	Vector DB; mismo matiz que Qdrant/Chroma.
repo_elasticsearch	software	elastic/elasticsearch	Elastic	2010	GitHub Elastic/SSPL	https://github.com/elastic/elasticsearch	S4	software	false	na	BM25 industrial; ElMisio ya tiene BM25 propio.
repo_opensearch	software	opensearch-project/OpenSearch	OpenSearch	2021	GitHub Apache-2.0	https://github.com/opensearch-project/OpenSearch	S4	software	false	na	Fork OSS de ES; no se sustituye el híbrido.
repo_tokenizers	biblioteca	huggingface/tokenizers	Hugging Face	2020	GitHub Apache-2.0	https://github.com/huggingface/tokenizers	S2	software	false	na	Tokenizers rápidos; apoyo a TokenCounter S2.
repo_sentencepiece	biblioteca	google/sentencepiece	Google	2018	GitHub Apache-2.0	https://github.com/google/sentencepiece	S2	software	false	na	Artefacto de kudo2018sentencepiece.
repo_ares	repo	stanford-futuredata/ARES	Stanford	2024	GitHub Apache-2.0	https://github.com/stanford-futuredata/ARES	S7	software	false	na	Código de saadfalcon2024ares; C2: relevar no implementar.
repo_ragchecker	repo	amazon-science/RAGChecker	Amazon Science	2024	GitHub Apache-2.0	https://github.com/amazon-science/RAGChecker	S7	software	false	na	Código de ru2024ragchecker.
repo_geval	repo	nlpyang/geval	Liu et al.	2023	GitHub	https://github.com/nlpyang/geval	S7	software	false	na	Paper G-Eval; en producto se usa deepeval.metrics.GEval.
sdk_openai	sdk	openai/openai-python	OpenAI	2022	GitHub Apache-2.0	https://github.com/openai/openai-python	S6	software	false	na	Cliente API; Groq es el generador del TFC, OpenAI puede ser juez.
repo_llamaparse	biblioteca	run-llama/llama_parse	LlamaIndex	2024	GitHub MIT	https://github.com/run-llama/llama_parse	S1	software	false	na	Parseo PDF cloud; C4 versiona los 8 PDFs, no el parser.
repo_marker	biblioteca	datalab-to/marker	Datalab	2024	GitHub GPL	https://github.com/datalab-to/marker	S1	software	false	na	PDF a markdown; útil si se re-parsea C4.
repo_beir	benchmark	beir-cellar/beir	UKP / BEIR	2021	GitHub Apache-2.0	https://github.com/beir-cellar/beir	S7	software	false	na	Código del benchmark thakur2021beir.
repo_mteb	benchmark	embeddings-benchmark/mteb	MTEB	2023	GitHub Apache-2.0	https://github.com/embeddings-benchmark/mteb	S3	software	false	na	Código de muennighoff2023mteb.
repo_kilt	benchmark	facebookresearch/KILT	Meta FAIR	2021	GitHub MIT	https://github.com/facebookresearch/KILT	S7	software	false	na	Benchmark knowledge-intensive; no sustituye queries ElMisio.
repo_cohere_rerank	sdk	Cohere Rerank API	Cohere	2023	docs	https://docs.cohere.com/docs/rerank-overview	S4	software	false	na	Rerank as-a-service; C7 prefiere cross-encoder local.
repo_jina	biblioteca	jinaai embeddings	Jina AI	2023	Hugging Face	https://huggingface.co/jinaai	S3	software	false	na	Embeddings/rerankers; apoyo, no reindexar FAISS.
repo_nomic	biblioteca	nomic-ai/nomic	Nomic	2024	GitHub Apache-2.0	https://github.com/nomic-ai/nomic	S3	software	false	na	Embeddings locales largos; mismo matiz C3.
"""


def q(s: str) -> str:
    s = s.strip()
    if any(c in s for c in ":#{}[]&*?|>'\"%@`"):
        return '"' + s.replace('"', '\\"') + '"'
    return s


def main() -> None:
    items = []
    seen = set()
    for line in ROWS.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 12:
            raise SystemExit(f"cols={len(parts)}: {line[:80]}")
        (cid, tipo, titulo, autores, anio, venue, url, etapa, familia, ya, pr, rel) = parts
        if cid in seen:
            raise SystemExit(f"duplicado: {cid}")
        seen.add(cid)
        items.append(
            {
                "id": cid,
                "tipo": tipo,
                "titulo": titulo,
                "autores": autores,
                "anio": int(anio),
                "venue": venue,
                "url": url,
                "etapa": etapa,
                "familia": familia,
                "ya_en_anteproyecto": cid in ANTEPROYECTO_KEYS,
                "peer_review": pr,
                "relevancia": rel,
            }
        )

    from collections import Counter

    tipos = Counter(i["tipo"] for i in items)
    fams = Counter(i["familia"] for i in items)
    etapas = Counter(i["etapa"] for i in items)

    lines = [
        "# Catálogo exhaustivo C1 — citas distintas (papers, surveys, repos, libs, tesis)",
        "# Generado por _gen_catalogo.py. No editar a mano salvo corrección puntual.",
        'schema_version: "1.1"',
        'actualizado: "2026-08-15"',
        "criterio: >",
        "  Una cita = un id único. Paper y su repo oficial cuentan aparte",
        "  (evidencia científica vs artefacto de implementación).",
        "  No cierra C1 en seguimiento: es el mapa de relevancia ampliado.",
        "total: %d" % len(items),
        "por_tipo:",
    ]
    for k, v in sorted(tipos.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"  {k}: {v}")
    lines.append("por_familia:")
    for k, v in sorted(fams.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"  {k}: {v}")
    lines.append("por_etapa:")
    for k, v in sorted(etapas.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"  {k}: {v}")
    lines.append("items:")
    for i in items:
        lines.append(f"  - id: {i['id']}")
        lines.append(f"    tipo: {i['tipo']}")
        lines.append(f"    titulo: {q(i['titulo'])}")
        lines.append(f"    autores: {q(i['autores'])}")
        lines.append(f"    anio: {i['anio']}")
        lines.append(f"    venue: {q(i['venue'])}")
        lines.append(f"    url: {i['url']}")
        lines.append(f"    etapa: {i['etapa']}")
        lines.append(f"    familia: {i['familia']}")
        lines.append(f"    ya_en_anteproyecto: {str(i['ya_en_anteproyecto']).lower()}")
        lines.append(f"    peer_review: {i['peer_review']}")
        lines.append(f"    relevancia: {q(i['relevancia'])}")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} n={len(items)}")
    print("tipos", dict(tipos))
    print("familias", dict(fams))


if __name__ == "__main__":
    main()
