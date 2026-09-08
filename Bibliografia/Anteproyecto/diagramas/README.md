# Diagrama: pipeline frase → tokens → RAG

Archivos:
- `pipeline-rag-tokens.mmd` — fuente Mermaid (marco teórico)
- `pipeline-rag-tokens.png` — export PNG
- `pipeline-rag-tokens.svg` — export SVG
- `pipeline-puertos-software.mmd` — mapeo de esas etapas a puertos del prototipo
- `pipeline-puertos-software.png` / `.svg` — export

Implementación: [`prototipo/`](../../../prototipo/README.md) (`core/ports`, adapters, receta de bibliotecas).

## Etapas (con citas del anteproyecto)

1. **Entrada** — consulta + PDFs ElMisio  
2. **Tokenización** — BPE / SentencePiece  
3. **Indexación offline** — chunking, Late Chunking, RAPTOR, E5, FAISS+HNSW  
4. **Recuperación semántica** — RAG/REALM, Adaptive-RAG, Self-RAG  
5. **Reducción de tokens** — estrategias a comparar (paralelas)  
6. **Generación** — prompt in-context / REPLUG + LLM API  
7. **Evaluación** — RAGAS, ARES, BERTScore, RAGChecker  

Para reeditar: abrí el `.mmd` en [mermaid.live](https://mermaid.live).
