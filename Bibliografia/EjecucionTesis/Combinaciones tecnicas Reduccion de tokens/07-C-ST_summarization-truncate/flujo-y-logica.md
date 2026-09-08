# C-ST: Resumir y después truncar

Combinación S5. Cadena: `summarization` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [summarization](../00-shared/tecnica-summarization.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Simetría con C-LT: cap de producto sobre un condensado. En la práctica 256 tokens ya entran en 1200 caracteres. El segundo paso casi no hace nada. Se documenta para no implementarla pensando que 'suma reducción'.

## Lógica de la composición (simple)

No hay filtro de documentos. Peor que C-RS. Shared: no programar lógica especial; si se prueba, un YAML basta para demostrar que el cap no dispara.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Qué es el trámite de DNI?*

1. Resumen a 256 tokens (con o sin rerank: acá sin).
2. Truncate comprueba 1200 caracteres: no corta.
3. Groq ve el resumen crudo, posiblemente mezclando PDFs.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  S["resumen 256 tok"]
  T["truncate casi no corta"]
  OUT["a Groq"]
  IN --> S
  S --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio (el costo es el summarizer). El truncate es gratis. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Resumen ~800 ms. Truncate inútil la mayoría de las veces. |
| Tiempo de respuesta total | ~1,2 s |
| Calidad esperada (trámites) | Baja (2/5) por el resumen, no por el cap. |
| Veredicto | Redundante |
| YAML | `summarization_then_truncate` (a crear) |
| Params | max_tokens=256, luego max_chars=1200 |


**Riesgo principal:** Creer que dos pasos = más calidad. Acá el segundo es teatro.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/summarization_then_truncate.yaml` con `name: summarization_then_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "summarization_then_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
