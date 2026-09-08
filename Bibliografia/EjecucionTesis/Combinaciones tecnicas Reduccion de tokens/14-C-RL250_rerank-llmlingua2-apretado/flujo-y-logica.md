# C-RL250: Re-rank y LLMLingua-2 a 250 tokens

Combinación S5. Cadena: `rerank` → `llmlingua2`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [LLMLingua-2](../00-shared/tecnica-llmlingua2.md)

## Motivo

Ablación de C-RL hacia ratios de paper (10–20×). Mide cuánto faithfulness se pierde al apretar el presupuesto. Mismo código que C-RL.

## Lógica de la composición (simple)

No entrenar otro modelo. El informe reporta 400 vs 250 como sensibilidad, no como dos 'técnicas'.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Qué documentos llevo?*

1. Rerank.
2. Lingua a 250 tokens (más tijera).
3. Lista de documentos puede quedar incompleta.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  L["llmlingua2 250 tok"]
  OUT["a Groq"]
  IN --> R
  R --> L
  L --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo sobre C-RL: target_tokens=250 en YAML. |
| Reducción esperada | ~250 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Igual S5 que C-RL; Groq un poco más corto. |
| Tiempo de respuesta total | ~0,6 s |
| Calidad esperada (trámites) | Media (3/5): más chance de perder un requisito. |
| Veredicto | Candidata — ablación de presupuesto |
| YAML | `rerank_then_llmlingua2_tight` (a crear) |
| Params | top_n=5, target_tokens=250 |


**Riesgo principal:** Likert cae en preguntas enumerativas (requisitos 1 a 7).

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_then_llmlingua2_tight.yaml` con `name: rerank_then_llmlingua2_tight` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_then_llmlingua2_tight"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
