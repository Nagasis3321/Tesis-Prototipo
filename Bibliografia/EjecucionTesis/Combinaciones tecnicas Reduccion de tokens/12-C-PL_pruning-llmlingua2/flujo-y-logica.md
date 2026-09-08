# C-PL: Pruning y después LLMLingua-2 (evitar)

Combinación S5. Cadena: `pruning` → `llmlingua2`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [pruning](../00-shared/tecnica-pruning.md)
- [LLMLingua-2](../00-shared/tecnica-llmlingua2.md)

## Motivo

Se documenta para no implementarla por error. Dos extractivos seguidos pisan el mismo texto: el pruning ya agujereó oraciones; Lingua vuelve a borrar tokens. Jha 2024: apilar poda suele perder calidad. El ratio final (~400 tok) se obtiene más limpio con C-RL.

## Lógica de la composición (simple)

Dos tijeras sobre el mismo paño. No hay filtro de documentos. Si se quisiera 'pruning + lingua', el diseño correcto sería C-RPT o C-RL, no esta suma. Shared: igual no instanciar dos pipelines.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Requisitos del DNI?*

1. Pruning deja 50 % de oraciones (a veces ajenas, no hubo rerank).
2. Lingua comprime eso a 400 tokens, borrando más.
3. Un requisito que sobrevivió al prune puede caer en Lingua.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  P["pruning"]
  L["llmlingua2"]
  OUT["sobrecomprimido"]
  IN --> P
  P --> L
  L --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio, pero no vale la pena. Reusa pruning + lingua. |
| Reducción esperada | ~400 tokens de salida; ratio ~12× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~500 + ~150 ms, sin ganancia clara vs C-RL. |
| Tiempo de respuesta total | ~1,1 s |
| Calidad esperada (trámites) | Baja (2/5): sobrecompresión. |
| Veredicto | Evitar |
| YAML | `pruning_then_llmlingua2` (a crear) |
| Params | keep_ratio=0.5, luego target_tokens=400 |


**Riesgo principal:** Falsos negativos en faithfulness: el dato estaba en S4 y S5 lo mató dos veces.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/pruning_then_llmlingua2.yaml` con `name: pruning_then_llmlingua2` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "pruning_then_llmlingua2"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
