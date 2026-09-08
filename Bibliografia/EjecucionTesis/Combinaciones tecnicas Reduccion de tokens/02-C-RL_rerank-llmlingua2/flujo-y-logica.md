# C-RL: Re-rank y después LLMLingua-2

Combinación S5. Cadena: `rerank` → `llmlingua2`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [LLMLingua-2](../00-shared/tecnica-llmlingua2.md)

## Motivo

LLMLingua-2 tiene un presupuesto fijo de tokens. Si le das 6 PDFs mezclados, gasta parte de esos 400 tokens en el organismo equivocado. Filtrar antes es el truco de LongLLMLingua (coarse then fine) sin entrenar otro modelo. Es la mejor hipótesis calidad/tokens del set.

## Lógica de la composición (simple)

El rerank achica *documentos*. LLMLingua-2 achica *palabras dentro* de los que quedaron. No es un resumen: no hay oraciones nuevas. Shared: misma clase rerank que C-RT; misma clase llmlingua2 que C-LT.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Dónde saco turno para el DNI?*

1. Mismos 6 chunks.
2. Rerank deja los 7 (o menos) más cercanos a 'turno' + 'DNI'.
3. Se concatenan y LLMLingua-2 clasifica token a token: deja ~400.
4. Frases de relleno legal caen; 'sede X de 8 a 14' debería quedar.
5. Groq lee ese telegrama fiel al PDF.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  L["llmlingua2 a 400 tok"]
  OUT["texto a Groq"]
  IN --> R
  R --> L
  L --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio. YAML nuevo + coser el adapter llmlingua al catálogo + rerank real. |
| Reducción esperada | ~400 tokens de salida; ratio ~12× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + LLMLingua-2 ~150 ms. Un PromptCompressor shared. |
| Tiempo de respuesta total | ~0,7 s |
| Calidad esperada (trámites) | Alta (4/5): extractivo, query-aware, no parafrasea plazos. |
| Veredicto | Recomendada — hipótesis fuerte del TFC |
| YAML | `rerank_then_llmlingua2` (a crear) |
| Params | top_n=7, luego target_tokens=400 |


**Riesgo principal:** Si S4 no trajo la sede, Lingua no la alucina (bien) y Groq tampoco la sabe (mal de retrieval, no de S5).

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_then_llmlingua2.yaml` con `name: rerank_then_llmlingua2` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_then_llmlingua2"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
