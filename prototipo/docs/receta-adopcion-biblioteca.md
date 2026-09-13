# Receta de adopción de una biblioteca de reducción de contexto

Objetivo: enchufar LLMLingua, un Context Compressor de LangChain, un cross-encoder, etc.
**sin editar** tokenización, índice, router, `PromptBuilder` ni `LlmClient`.

Criterio de éxito: un Adapter + `registry.register(...)`. El grafo S1–S6 no cambia de forma.

## Mapa rápido

```
Biblioteca de terceros
    → Adapter (traduce I/O)
    → Puerto del núcleo (Strategy)
    → Registry (nombre estable)
    → YAML method_id
```

El núcleo (`prototipo/core/`) **nunca** importa `llmlingua`, `langchain` ni `ragas`.

## Paso a paso (LLMLingua-2)

1. Instalar la lib en el entorno de experimentos (no en el venv de producto si no hace falta):
   `pip install llmlingua`
2. El Adapter ya existe: [`adapters/llmlingua/reducer.py`](../adapters/llmlingua/reducer.py).
   Implementa `ContextReducer`. Paper-faithful: `PromptCompressor(model_name=..., use_llmlingua2=True)`.
3. Traducción I/O:
   - Entrada nuestra: `CandidateSet` + budget `B` (query opcional; **task-agnostic**)
   - API Microsoft: `PromptCompressor(use_llmlingua2=True).compress_prompt(context, question="", target_token=B, force_context_ids=...)`
   - Salida nuestra: `ReducedContext(kind=TEXT, tokens_in, tokens_out, ratio, T_comp)`
4. Registro: `registry.register("reducer", "llmlingua2", LLMLingua2Reducer)`
   (el Registry por defecto lo intenta solo).
5. Catálogo S5: `backend=auto` (library si hay lib; offline en CI). Forzar paper:
   `params: { backend: library, target_tokens: 400 }`.
6. YAML (ver [`experiments/configs/rerank_then_llmlingua2.example.yaml`](../experiments/configs/rerank_then_llmlingua2.example.yaml)):
   ```yaml
   method_id: rerank_then_llmlingua2
   retriever: elmisio_hybrid
   decorators:
     - rerank: identity
     - reduce: llmlingua2
       params: { target_tokens: 400, backend: auto }
   llm: groq_llama70b
   observers: [metrics, ragas]
   ```
7. Test de contrato: el pipeline Identity + este reducer no modifica `IdentityPromptBuilder` ni `EchoLlmClient`.

## LangChain `BaseDocumentCompressor`

Firma de ellos: `compress_documents(documents, query) → documents`.

Adapter: [`adapters/langchain/compressor.py`](../adapters/langchain/compressor.py).

```python
from langchain.retrievers.document_compressors import LLMChainExtractor
from prototipo.adapters.langchain.compressor import LangChainCompressorReducer

reducer = LangChainCompressorReducer(compressor=LLMChainExtractor.from_llm(llm))
registry.register("reducer", "lc_extractor", lambda: reducer)
```

Eso cubre el patrón `ContextualCompressionRetriever`: retrieve (S4) + compress (S5).
Si se usa `CompressingRetriever` (Decorator), dejar el reducer de S5 en `identity` para no comprimir dos veces.

## Cross-encoder (nodo RR del diagrama)

No es un reducer. Es un **Decorator de Retriever**:

```python
retriever = RerankingRetriever(elmisio_hybrid, CrossEncoderReranker(), top_n=7)
```

El `PromptBuilder` sigue recibiendo `ReducedContext` igual.

## RAGAS / ARES / BERTScore

Son **Observers** (S7), no etapas de chat. Ver [`adapters/ragas/observer.py`](../adapters/ragas/observer.py).

Eventos: `ContextReduced`, `LlmCompleted`, `RunFinished`.

## Si la lib no produce texto (xRAG / ICAE)

El Adapter igual implementa `ContextReducer` con `kind=EMBEDDINGS`.
`LlmClient.accepts_embeddings=False` (Groq/OpenAI) lanza `UnsupportedRepresentationError`.
Eso documenta el descarte de C3 por **incompatibilidad de puerto**, no por un `if` en `process_chain`.

## Checklist de un Adapter nuevo

- [ ] Implementa un Protocol de `prototipo.core.ports` (un solo puerto).
- [ ] Declara `method_id` y `requires_query` si aplica.
- [ ] No importa tipos LangChain/LLMLingua hacia `core/`.
- [ ] Rellena `tokens_in` / `tokens_out` / `latency_ms` (`T_comp`).
- [ ] `registry.register(kind, name, factory)`.
- [ ] YAML de experimento.
- [ ] Test: pipeline S1–S6 no cambia de forma; S3, router y S6 no se editan.
