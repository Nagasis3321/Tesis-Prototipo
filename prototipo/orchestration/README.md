# Orquestador de llamadas API etiquetadas

Replica la UI de evaluación del anteproyecto: **varias respuestas en paralelo** sobre el mismo `UserMessage`, cada una con un contexto comprimido distinto. No reescribe `process_chain` de ElMisio.

## Firma

```python
from prototipo.orchestration import run_labeled_api_calls

bundle = run_labeled_api_calls(
    inbound,          # IncomingUserPayload | str | dict  (S1)
    techniques,       # list[str|dict|TechniqueRequest], 1..3
    candidates=None,
    *,
    query_source=None,     # default IdentityQuerySource
    prompt_builder=None,   # default IdentityPromptBuilder
    llm=None,              # default EchoLlmClient
    token_counter=None,    # default ApproxTokenCounter
    template=None,         # default prototipo.core.pipeline.DEFAULT_TEMPLATE
    generate_fn=None,      # default prototipo.generation.generate_labeled_contexts
    max_workers=3,
)  # -> LabeledApiBundle
```

Salida: `LabeledApiBundle` (`prototipo.core.trials`) con un `LabeledApiResult` por técnica, ordenado por `order`.

## Flujo

1. `coerce_inbound(inbound)` → `IncomingUserPayload`.
2. `query_source.load(payload)` → `UserMessage` (S1; no usa `PipelineContext`).
3. `generate_fn(user_message, techniques, candidates)` → `LabeledContextBundle` (≤3 técnicas; `normalize_technique_requests` valida el tope).
4. Por cada `LabeledContext`, **en paralelo** (`ThreadPoolExecutor`, ≤3 hilos):
   - S6: `prompt_builder.build(user_message, reduced, template, technique_id, token_counter)`
   - LLM: `llm.complete(prompt)`
   - `LabeledApiResult` etiquetado con `technique_id` / `order`
5. Devuelve `LabeledApiBundle(user_message, results)` ordenado por `order`.
6. Si un hilo falla, **relanza** la excepción (no hay resultados parciales silenciosos).

```mermaid
flowchart TD
  IN[inbound str / dict / IncomingUserPayload] --> S1[S1 IdentityQuerySource.load]
  S1 --> UM[UserMessage]
  UM --> GEN[generate_labeled_contexts]
  TECH[techniques 1..3] --> GEN
  GEN --> B[LabeledContextBundle]
  B --> P1[S6 + LLM técnica A]
  B --> P2[S6 + LLM técnica B]
  B --> P3[S6 + LLM técnica C]
  P1 --> OUT[LabeledApiBundle]
  P2 --> OUT
  P3 --> OUT
```

## Inyección

Los tests no dependen de que `prototipo.generation` esté listo: pasá `generate_fn` que reciba `(user_message, techniques, candidates)` y devuelva un `LabeledContextBundle`. El `ContextGenerator` Protocol documenta esa firma.

## Tests

Desde `d:\Tesis`:

```bash
py -3 -m pytest prototipo/tests/test_api_orchestrator.py -q
```
