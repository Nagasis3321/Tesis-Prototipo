# Fuentes — docs oficiales usadas en C2

Autor conceptual: Isaac. 2026-08-15.  
Solo URLs consultadas para armar la tabla. **Preprint** = arXiv u otra versión no-venue; si existe versión publicada, se cita las dos.

## Internas (criterio, no son “libs”)

- `Bibliografia/EjecucionTesis/00-glosario-pipeline.md`
- `shared/anteproyecto/stack-y-tecnologias.md`
- `shared/anteproyecto/objetivos.md`
- `prototipo/docs/receta-adopcion-biblioteca.md`
- `prototipo/compression/catalog/methods.yaml`
- `prototipo/pyproject.toml`
- `prototipo/core/ports/__init__.py`
- `prototipo/docs/familias-s5-a-puertos.md`

## LangChain

- Repo: <https://github.com/langchain-ai/langchain> (MIT)
- `BaseDocumentCompressor`: <https://reference.langchain.com/python/langchain-core/documents/compressor/BaseDocumentCompressor>
- Cross-encoder + `ContextualCompressionRetriever`: <https://docs.langchain.com/oss/python/integrations/document_transformers/cross_encoder_reranker>
- Blog histórico (concepto compressor): <https://www.langchain.com/blog/improving-document-retrieval-with-contextual-compression>

## LlamaIndex (relevado, no implementado)

- Docs: <https://developers.llamaindex.ai/python/framework/>
- Repo: <https://github.com/run-llama/llama_index>
- Node postprocessors: <https://developers.llamaindex.ai/python/framework/module_guides/querying/node_postprocessors/node_postprocessors/>

## DSPy (relevado, no implementado)

- Docs: <https://dspy.ai/>
- Repo: <https://github.com/stanfordnlp/dspy>

## AutoRAG (relevado, no implementado)

- Docs Python: <https://marker-inc-korea.github.io/AutoRAG/>
- Install: <https://marker-inc-korea.github.io/AutoRAG/install.html>
- Repo: <https://github.com/Marker-Inc-Korea/AutoRAG>
- PyPI (legacy AutoML): <https://pypi.org/project/AutoRAG/>

## LLMLingua / LLMLingua-2

- Repo: <https://github.com/microsoft/LLMLingua> (MIT)
- Sitio: <https://llmlingua.com/>
- LLMLingua-2: <https://llmlingua.com/llmlingua2.html>
- Paper LLMLingua-2 (publicado, ACL Findings 2024): <https://aclanthology.org/2024.findings-acl.57/>
- Nota MSR: <https://www.microsoft.com/en-us/research/publication/llmlingua-2-data-distillation-for-efficient-and-faithful-task-agnostic-prompt-compression/>

## sentence-transformers / cross-encoder

- Docs quickstart (bi-encoder + CrossEncoder): <https://www.sbert.net/docs/quickstart.html>
- Repo: <https://github.com/huggingface/sentence-transformers> (Apache-2.0)

## FAISS

- Docs: <https://faiss.ai/>
- Repo: <https://github.com/facebookresearch/faiss> (MIT)

## RAGAS

- Docs: <https://docs.ragas.io/en/stable/>
- Métricas: <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/>
- Repo: <https://github.com/vibrantlabsai/ragas> (Apache-2.0)
- Sitio: <https://www.ragas.io/>

## ARES

- Repo (código público): <https://github.com/stanford-futuredata/ARES> (Apache-2.0)
- Docs: <https://ares-ai.vercel.app/>
- Install: <https://ares-ai.vercel.app/installation.html>
- PyPI: <https://pypi.org/project/ares-ai/>
- Paper publicado (NAACL 2024): <https://doi.org/10.18653/v1/2024.naacl-long.20>
- **Preprint** (arXiv 2311.09476): <https://arxiv.org/abs/2311.09476>

## BART / Transformers

- Tarea summarization: <https://huggingface.co/docs/transformers/tasks/summarization>
- Repo: <https://github.com/huggingface/transformers> (Apache-2.0)
- Checkpoint: <https://huggingface.co/facebook/bart-large-cnn> (card: MIT)
- Paper BART (ACL 2020). **Preprint** arXiv 1910.13461: <https://arxiv.org/abs/1910.13461>

## ColBERT

- Repo: <https://github.com/stanford-futuredata/ColBERT> (MIT)
- RAGatouille: <https://github.com/AnswerDotAI/RAGatouille> (Apache-2.0)
- Checkpoint: <https://huggingface.co/colbert-ir/colbertv2.0>
