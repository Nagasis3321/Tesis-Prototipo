# C-RS: Re-rank y después resumir

Combinación S5. Cadena: `rerank` → `summarization`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [summarization](../00-shared/tecnica-summarization.md)

## Motivo

Un resumen sobre 6 PDFs mezclados funde trámites. Si primero se dejan solo los documentos del DNI, el resumen (mejor extractivo) cuenta un solo procedimiento. Sirve para el capítulo extractivo vs abstractivo, no como primer compare.

## Lógica de la composición (simple)

El rerank reduce el riesgo de fusión cruzada. El resumen reduce tokens de golpe. En trámites, copiar oraciones (RECOMP extractivo) > reescribir (BART). Shared: mismo summarization que C-ST y C-RST.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Cómo es el trámite completo de DNI?*

1. Rerank deja fichas de DNI.
2. El summarizer (query-aware) elige oraciones o genera un párrafo de ≤256 tokens.
3. Groq responde sobre ese condensado, no sobre los PDFs crudos.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  S["resumen max 256 tok"]
  OUT["condensado a Groq"]
  IN --> R
  R --> S
  S --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto. Modelo seq2seq o extractor RECOMP + rerank. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + resumen ~350–800 ms. |
| Tiempo de respuesta total | ~1,3 s |
| Calidad esperada (trámites) | Media (3/5) si extractivo; baja si abstractivo. |
| Veredicto | Candidata — solo con resumen extractivo |
| YAML | `rerank_then_summarization` |
| Params | top_n=5, luego max_tokens=256, backend=library (fallback offline si no hay modelo) |


**Riesgo principal:** Abstractivo: 'turno de 8 a 14 en sede web' mezclado. Medir faithfulness.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_then_summarization.yaml` con `name: rerank_then_summarization` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_then_summarization"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
