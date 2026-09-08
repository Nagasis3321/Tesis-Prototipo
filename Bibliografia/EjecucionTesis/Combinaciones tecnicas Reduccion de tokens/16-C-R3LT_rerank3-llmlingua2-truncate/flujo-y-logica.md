# C-R3LT: Re-rank n=3, LLMLingua-2 y cap corto (evitar en multi-PDF)

Combinación S5. Cadena: `rerank` → `llmlingua2` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [LLMLingua-2](../00-shared/tecnica-llmlingua2.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Máximo ahorro del set (~200 tok). En trámites que cruzan dos organismos tira evidencia en el primer paso. Se documenta como límite agresivo, no como política a publicar.

## Lógica de la composición (simple)

C-RLT con n=3 y cap 800. Ablación extrema. Si se prueba, misma clase, otro YAML, campaña aparte, dominio de preguntas de un solo organismo.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿DNI y pago de tasa municipal?*

1. Rerank n=3: puede quedar solo DNI.
2. Lingua 400 tok sobre esos 3.
3. Cap 800 caracteres: aún más corto.
4. La tasa municipal no está.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank n=3"]
  L["llmlingua2"]
  T["truncate 800"]
  OUT["muy corto"]
  IN --> R
  R --> L
  L --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto (igual que C-RLT, otros params). No merece sprint propio. |
| Reducción esperada | ~200 tokens de salida; ratio ~24× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Como C-RLT. |
| Tiempo de respuesta total | ~0,6 s |
| Calidad esperada (trámites) | Baja (2/5) en multi-PDF. |
| Veredicto | Evitar como política general |
| YAML | `rerank3_llmlingua2_truncate` (a crear) |
| Params | top_n=3, target_tokens=400, max_chars=800 |


**Riesgo principal:** Overfitting al ratio. El TFC privilegia calidad en trámites.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank3_llmlingua2_truncate.yaml` con `name: rerank3_llmlingua2_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank3_llmlingua2_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
