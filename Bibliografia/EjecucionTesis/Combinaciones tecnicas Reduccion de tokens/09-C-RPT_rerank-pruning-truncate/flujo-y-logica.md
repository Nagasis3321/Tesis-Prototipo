# C-RPT: Re-rank, pruning y tope de caracteres

Combinación S5. Cadena: `rerank` → `pruning` → `truncate_chars`.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

- [re-ranking](../00-shared/tecnica-rerank.md)
- [pruning](../00-shared/tecnica-pruning.md)
- [truncado](../00-shared/tecnica-truncate.md)

## Motivo

Tres oficios en el orden correcto: elegir PDFs, tachar relleno, respetar el presupuesto del producto. Es C-RP hecha compatible con ElMisio (1200 chars) sin pasar por un compressor de tokens.

## Lógica de la composición (simple)

Plantilla canónica filtrar → comprimir extractivo → cap. No usa llmlingua: útil si esa lib no instala. Shared: tres técnicas ya listadas, un YAML.

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *¿Qué llevo y a qué hora?*

1. Rerank: 5 chunks del trámite.
2. Pruning: mitad de oraciones, incluyendo las del final (horario).
3. Truncate: si aún pasa de 1200 caracteres, tijera final.
4. Groq ve un texto denso y acotado.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  P["pruning"]
  T["truncate"]
  OUT["a Groq"]
  IN --> R
  R --> P
  P --> T
  T --> OUT
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto. Tres pasos, dos modelos (rerank + prune). Truncate ya shared. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~120 + ~500 + 1 ms. Groq corto. |
| Tiempo de respuesta total | ~1,0 s |
| Calidad esperada (trámites) | Alta (4/5) dentro del cap: el prune intenta salvar el final del PDF. |
| Veredicto | Recomendada — calidad en el tope de producto |
| YAML | `rerank_pruning_truncate` (a crear) |
| Params | top_n=5, keep_ratio=0.5, max_chars=1200 |


**Riesgo principal:** Tres etapas = tres sitios donde se puede borrar el mismo dato. Medir con Likert.

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/rerank_pruning_truncate.yaml` con `name: rerank_pruning_truncate` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "rerank_pruning_truncate"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
