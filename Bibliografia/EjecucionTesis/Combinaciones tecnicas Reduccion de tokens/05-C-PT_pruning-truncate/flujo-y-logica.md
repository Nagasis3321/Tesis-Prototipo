# C-PT: Pruning y después truncar

Combinación S5. Cadena: `pruning` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [pruning](../00-shared/tecnica-pruning.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Si todavía no hay cross-encoder, igual se puede podar boilerplate y aplicar el tope de producto. El pruning intenta salvar frases del final; el truncate garantiza el presupuesto de caracteres.

## Lógica de la composición (simple)

Semántica primero, tijera después. Sin rerank el concatenado puede empezar mal. Shared: no hay clase nueva.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Cuál es el horario de atención?*

1. Los 6 chunks (mezclados) se podan al 50 %.
2. Queda texto más denso, todavía de varios organismos.
3. Truncate a 1200 caracteres: tope ElMisio.
4. Si el horario quedó en una oración 'informativa', sobrevive al prune; si además estaba al inicio del concatenado, sobrevive al corte.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  P["pruning 0.5"]
  T["truncate 1200 chars"]
  OUT["tope producto a Groq"]
  IN --> P
  P --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo-medio. No requiere rerank. Pruning + truncate shared. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Pruning ~500 ms + corte ~1 ms. |
| Tiempo de respuesta total | ~0,9 s |
| Calidad esperada (trámites) | Media (3/5): puede podar un PDF ajeno a la mitad y después cortarlo. |
| Veredicto | Candidata — puente sin rerank |
| YAML | `pruning_then_truncate` (a crear) |
| Params | keep_ratio=0.5, luego max_chars=1200 |


**Riesgo principal:** Sin filtro de documentos, el cap puede llenarse de un trámite ajeno ya 'podado'.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/pruning_then_truncate.yaml` con `name: pruning_then_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "pruning_then_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
