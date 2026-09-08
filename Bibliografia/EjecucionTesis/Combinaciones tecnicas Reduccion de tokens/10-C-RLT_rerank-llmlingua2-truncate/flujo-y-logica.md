# C-RLT: Re-rank, LLMLingua-2 y tope de caracteres

Combinación S5. Cadena: `rerank` → `llmlingua2` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [LLMLingua-2](../00-shared/tecnica-llmlingua2.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Es C-RL con el seguro de producto. Si Lingua entrega 400 tokens que Groq cuenta distinto, el cap de 1200 caracteres igual cubre a ElMisio. Un YAML de 3 pasos; no una cascada de recetas.

## Lógica de la composición (simple)

No encadenar C-RT y después Lingua (eso corta ciego *antes*). El compressor tiene que ver oraciones enteras. Shared: no copiar código de C-RL; un YAML con tres steps.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Cuándo inscribo el DNI y dónde?*

1. Rerank elige fichas DNI.
2. LLMLingua-2 deja ~400 tokens query-aware.
3. Truncate recorta solo si se pasó de 1200 caracteres.
4. Groq.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  L["llmlingua2"]
  T["truncate cap"]
  OUT["a Groq"]
  IN --> R
  R --> L
  L --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto. Reusa C-RL + truncate. No hay cuarta lib. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~120 + ~150 + 1 ms. |
| Tiempo de respuesta total | ~0,7 s |
| Calidad esperada (trámites) | Alta (4/5). |
| Veredicto | Recomendada — C-RL compatible con el cap |
| YAML | `rerank_llmlingua2_truncate` (a crear) |
| Params | top_n=5, target_tokens=400, max_chars=1200 |


**Riesgo principal:** El cap ciego al final puede comerse el último requisito si Lingua se fue largo en caracteres.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_llmlingua2_truncate.yaml` con `name: rerank_llmlingua2_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_llmlingua2_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
