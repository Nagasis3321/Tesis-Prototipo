# C-RT: Re-rank y después truncar

Combinación S5. Cadena: `rerank` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

ElMisio ya corta el prompt a 1200 caracteres. El corte es ciego: si el buscador dejó primero un PDF de otro organismo, la tijera se queda con ese PDF. El rerank pone adelante el trámite pedido y recién entonces se corta. Es el mínimo cambio respecto del producto.

## Lógica de la composición (simple)

Dos ideas distintas se complementan. El rerank decide *cuál documento*; el truncate decide *cuánto presupuesto*. Ninguno resume. Si el horario está al final de la ficha de DNI, igual se pierde: por eso C-RP y C-RL existen. No reprogramar rerank ni truncate: ver 00-shared.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Cuándo inscribo el DNI?*

1. Llegan 6 fragmentos (DNI, rentas, turno web, otro DNI, municipio, FAQ).
2. El rerank puntúa cada uno contra la pregunta y deja 5. Sale el FAQ irrelevante.
3. Se concatenan esos 5 en el orden nuevo (DNI primero).
4. Se copian solo los primeros 800 caracteres. El anexo del segundo PDF no entra.
5. Ese texto va a Groq.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank top_n=5"]
  T["truncate 800 chars"]
  OUT["texto corto a Groq"]
  IN --> R
  R --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo. YAML ya existe. Falta truncate real y un cross-encoder; el decorator ya encadena. |
| Reducción esperada | ~200 tokens de salida; ratio ~24× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + corte ~1 ms. Sin Groq extra en S5. |
| Tiempo de respuesta total | ~0,5 s (S5 + Groq corto) |
| Calidad esperada (trámites) | Media (3/5): el dato tiene que estar en los primeros 800 caracteres del mejor chunk. |
| Veredicto | Recomendada — mínimo viable |
| YAML | `rerank_then_truncate` (ya existe) |
| Params | top_n=5, luego max_chars=800 |


**Riesgo principal:** Preguntas que necesitan dos PDFs: el segundo puede quedar fuera de los 800 caracteres.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_then_truncate.yaml` con `name: rerank_then_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_then_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
