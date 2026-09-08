# C-RPm: Re-rank y pruning suave (keep 0,7)

Combinación S5. Cadena: `rerank` → `pruning`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [pruning](../00-shared/tecnica-pruning.md)

## Motivo

Ablación de C-RP: menos agresivo para no borrar 'excepto…'. Comprime poco (~1,7×). Sirve como control de que el pruning 0.5 no era el que rompía Likert.

## Lógica de la composición (simple)

Misma clase pruning. El TFC puede correr C-RP y C-RPm en campañas distintas (tope 3 ramas) para ver el codo calidad/ratio.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Hay excepciones para menores?*

1. Rerank a 5 chunks.
2. Pruning deja 70 % de tokens (más cláusulas legales).
3. Groq recibe casi todo el trámite útil, poco ahorro.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  P["pruning keep 0.7"]
  OUT["prompt largo a Groq"]
  IN --> R
  R --> P
  P --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo sobre C-RP: un número en el YAML. |
| Reducción esperada | ~2.800 tokens de salida; ratio ~1,7× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Igual que C-RP; Groq más lento porque el prompt es más largo. |
| Tiempo de respuesta total | ~1,9 s |
| Calidad esperada (trámites) | Alta (4/5), conservadora. |
| Veredicto | Candidata — ablación de keep_ratio |
| YAML | `rerank_then_pruning_mild` (a crear) |
| Params | top_n=5, keep_ratio=0.7 |


**Riesgo principal:** Casi no justifica S5 frente a identity en costo Groq.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_then_pruning_mild.yaml` con `name: rerank_then_pruning_mild` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_then_pruning_mild"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
