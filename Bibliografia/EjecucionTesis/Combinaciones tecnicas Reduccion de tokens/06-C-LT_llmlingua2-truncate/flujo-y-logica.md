# C-LT: LLMLingua-2 y después truncar

Combinación S5. Cadena: `llmlingua2` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [LLMLingua-2](../00-shared/tecnica-llmlingua2.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

LLMLingua-2 apunta a 400 tokens (~1600 caracteres). El producto exige 1200 caracteres. El truncate es un seguro por si el compressor se pasa o cuenta tokens distinto que Groq. Barato de sumar: un paso YAML.

## Lógica de la composición (simple)

Dos topes: uno en tokens del compressor, otro en caracteres del producto. Sin rerank es más débil que C-RLT. Shared: mismas dos clases.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Necesito turno previo?*

1. Los 6 chunks van a LLMLingua-2 → ~400 tokens query-aware.
2. Si eso supera 1200 caracteres, se corta el resto.
3. Groq recibe el mínimo entre los dos topes.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  L["llmlingua2 400 tok"]
  T["truncate si pasa 1200 c"]
  OUT["a Groq"]
  IN --> L
  L --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio. Adapter lingua + truncate real. Sin rerank. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Lingua ~150 ms + corte. El cap a veces no dispara. |
| Tiempo de respuesta total | ~0,6 s |
| Calidad esperada (trámites) | Media (3/5): Lingua gasta presupuesto en PDFs ajenos si S4 trajo ruido. |
| Veredicto | Candidata — seguro de presupuesto |
| YAML | `llmlingua2_then_truncate` (a crear) |
| Params | target_tokens=400, luego max_chars=1200 |


**Riesgo principal:** Truncate ciego *después* de Lingua puede cortar el final ya comprimido (un requisito).

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/llmlingua2_then_truncate.yaml` con `name: llmlingua2_then_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "llmlingua2_then_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
