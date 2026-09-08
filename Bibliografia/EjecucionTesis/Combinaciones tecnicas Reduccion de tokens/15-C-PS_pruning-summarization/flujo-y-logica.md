# C-PS: Pruning y después resumir (evitar)

Combinación S5. Cadena: `pruning` → `summarization`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [pruning](../00-shared/tecnica-pruning.md)
- [summarization](../00-shared/tecnica-summarization.md)

## Motivo

Peor que C-PL: primero se agujerea el texto y después un modelo reescribe los agujeros. Lento y de calidad ~1/5. Se escribe para cerrar la puerta en C3, no para cablearla.

## Lógica de la composición (simple)

El resumen extractivo necesita oraciones completas. El pruning se las sacó. Abstractivo encima inventa puentes. Shared: aunque las clases existan para otras combos, este YAML no se crea.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Cómo hago el trámite?*

1. Pruning borra oraciones (sin rerank: mezcla organismos).
2. El summarizer genera un párrafo sobre un texto ya roto.
3. Groq alucina con más ganas.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  P["pruning"]
  S["resumen"]
  OUT["texto poco fiel"]
  IN --> P
  P --> S
  S --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Alto (dos modelos) y no se debe gastar. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~500 + ~800 ms. |
| Tiempo de respuesta total | ~1,7 s |
| Calidad esperada (trámites) | Muy baja (1/5). |
| Veredicto | Evitar |
| YAML | `pruning_then_summarization` (a crear) |
| Params | keep_ratio=0.5, luego max_tokens=256 |


**Riesgo principal:** Informe que 'probamos 16 y esta ganó en ratio' sin mirar Likert.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/pruning_then_summarization.yaml` con `name: pruning_then_summarization` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "pruning_then_summarization"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
