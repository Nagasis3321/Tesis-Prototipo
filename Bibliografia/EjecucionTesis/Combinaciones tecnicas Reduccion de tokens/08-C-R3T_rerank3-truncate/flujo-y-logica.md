# C-R3T: Re-rank agresivo (n=3) y truncar

Combinación S5. Cadena: `rerank` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Misma receta que C-RT con menos documentos. Preguntas de un solo organismo ('horario DNI') ganan. Preguntas que cruzan dos PDFs pierden. No es una técnica nueva: es un parámetro.

## Lógica de la composición (simple)

Ablación: C-RT vs C-R3T mide si bajar n ayuda más que alargar el truncate. Shared: idéntico código.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Horario de RENAPER?*

1. Rerank deja solo 3 chunks.
2. Concatenar y truncar a 1200 caracteres.
3. Con tres fichas del mismo organismo, el cap suele alcanzar.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank top_n=3"]
  T["truncate 1200 chars"]
  OUT["a Groq"]
  IN --> R
  R --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo. Copiar YAML de C-RT y cambiar top_n. Cero clases nuevas. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Igual que C-RT (~120 ms + corte). |
| Tiempo de respuesta total | ~0,5 s |
| Calidad esperada (trámites) | Media (3/5); peor en multi-PDF. |
| Veredicto | Candidata — ablación de top_n |
| YAML | `rerank3_then_truncate` (a crear) |
| Params | top_n=3, luego max_chars=1200 |


**Riesgo principal:** Turno DNI + pago municipal: el tercer chunk puede ser el pago y quedar afuera.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank3_then_truncate.yaml` con `name: rerank3_then_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank3_then_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
