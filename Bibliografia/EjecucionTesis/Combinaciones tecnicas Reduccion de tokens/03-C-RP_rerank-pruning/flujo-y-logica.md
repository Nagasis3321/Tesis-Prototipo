# C-RP: Re-rank y después pruning

Combinación S5. Cadena: `rerank` → `pruning`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [pruning](../00-shared/tecnica-pruning.md)

## Motivo

El truncate tira el *final* del texto. En un PDF de trámite el horario suele estar abajo. El pruning tacha relleno en cualquier parte y deja frases distribuidas. Primero se eligen los PDFs correctos para no podar la mitad de un documento inútil.

## Lógica de la composición (simple)

Filtrar documentos + podar frases. No hay tope duro de API: si el producto exige 1200 caracteres, esta combinación sola no lo cumple (usar C-RPT). Shared: pruning keep=0.5 es la misma clase que C-RPm con otro ratio.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Qué requisitos tiene la inscripción?*

1. Rerank deja 5 chunks del trámite correcto.
2. Cada chunk se parte en oraciones.
3. Se tiran las de boilerplate hasta dejar ~50 % de tokens.
4. Las oraciones sobrevivientes siguen en orden original.
5. Groq recibe ~2000 tokens: más que Lingua, menos ciego que truncate.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank top_n=5"]
  P["pruning keep 0.5"]
  OUT["spans a Groq"]
  IN --> R
  R --> P
  P --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio. YAML + scorer de oraciones. Reusa rerank de C-RT. |
| Reducción esperada | ~2.000 tokens de salida; ratio ~2,4× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + pruning ~500 ms. Groq todavía ve un prompt largo. |
| Tiempo de respuesta total | ~1,5 s |
| Calidad esperada (trámites) | Alta (4/5) extractiva; comprime poco. |
| Veredicto | Candidata — calidad sí, ahorro limitado |
| YAML | `rerank_then_pruning` (a crear) |
| Params | top_n=5, luego keep_ratio=0.5 |


**Riesgo principal:** keep=0.5 puede borrar una oración que era el único 'excepto menores'.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_then_pruning.yaml` con `name: rerank_then_pruning` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_then_pruning"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
