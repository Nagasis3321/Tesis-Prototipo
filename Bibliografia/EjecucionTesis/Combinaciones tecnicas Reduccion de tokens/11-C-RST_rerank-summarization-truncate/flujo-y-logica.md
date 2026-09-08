# C-RST: Re-rank, resumir y tope de caracteres

Combinación S5. Cadena: `rerank` → `summarization` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [summarization](../00-shared/tecnica-summarization.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Simétrico a C-RLT con resumen en lugar de Lingua. El cap casi no dispara (256 tok < 1200 chars). Queda para comparar familias en una segunda campaña, no para ahorrar un paso extra de verdad.

## Lógica de la composición (simple)

Equivalente práctico a C-RS. Se lista aparte para que nadie 'complete' C-RS con un truncate pensando que cambia el ratio. Shared: tres ids conocidos.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *Explícame el trámite de DNI*

1. Rerank.
2. Resumen ≤256 tokens.
3. Truncate no corta.
4. Groq.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  S["resumen 256"]
  T["truncate no corta"]
  OUT["a Groq"]
  IN --> R
  R --> S
  S --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Alto si el resumen es un modelo nuevo. Truncate shared. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank + resumen largo. Truncate ~0. |
| Tiempo de respuesta total | ~1,3 s |
| Calidad esperada (trámites) | Media (3/5) extractivo. |
| Veredicto | Candidata — cap redundante |
| YAML | `rerank_summarization_truncate` (a crear) |
| Params | top_n=5, max_tokens=256, max_chars=1200 |


**Riesgo principal:** Pagar latencia de tres pasos por el mismo texto que C-RS.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_summarization_truncate.yaml` con `name: rerank_summarization_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_summarization_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
