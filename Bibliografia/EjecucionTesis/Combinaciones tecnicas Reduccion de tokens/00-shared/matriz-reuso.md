# Matriz de reuso (qué no repetir)

Las 16 combinaciones se arman con **5 técnicas** + el pipeline. Contar “16 implementaciones” es el error caro. Contar “5 técnicas + 15 YAML” es el trabajo real (1 YAML ya existe).

## Qué técnica entra en qué combinación

| Técnica | C-RT | C-RL | C-RP | C-RS | C-PT | C-LT | C-ST | C-R3T | C-RPT | C-RLT | C-RST | C-PL | C-RPm | C-RL250 | C-PS | C-R3LT | N |
|---------|:----:|:----:|:----:|:----:|:----:|:----:|:----:|:-----:|:-----:|:-----:|:-----:|:----:|:-----:|:-------:|:----:|:------:|---|
| rerank | x | x | x | x | | | | x | x | x | x | | x | x | | x | 11 |
| truncate | x | | | | x | x | x | x | x | x | x | | | | | x | 9 |
| pruning | | | x | | x | | | | x | | | x | x | | x | | 6 |
| llmlingua2 | | x | | | | x | | | | x | | x | | x | | x | 6 |
| summarization | | | | x | | | x | | | | x | | | | x | | 4 |

`rerank` y `truncate` cubren casi todo el set recomendado. Programarlos bien desbloquea C-RT, C-R3T y el compare mínimo viable.

## Orden de implementación (shared primero)

| Orden | Qué | Desbloquea |
|-------|-----|------------|
| 1 | `truncate_chars` real | Baseline vs identity; C-RT cuando el rerank aún es stub (corta igual) |
| 2 | C6: S4 ElMisio una vez | Todas las hipótesis pasan a ser experimento de trámites |
| 3 | Adapter `llmlingua2` cosido al catálogo | C-RL, C-LT, C-RLT, C-RL250 |
| 4 | `rerank` real | C-RT deja de ser “truncate más corto”; C-RL se vuelve la hipótesis fuerte |
| 5 | `pruning` real | C-RP, C-PT, C-RPT, C-RPm |
| 6 | `summarization` extractivo | C-RS, C-RST; C-ST/C-PS solo si hace falta el capítulo abstractivo |

No empezar por C-PS ni C-R3LT. Evitar cargar un segundo `PromptCompressor` por combinación.

## Lo que ya está programado (no rehacer)

| Artefacto | Sirve para |
|-----------|------------|
| `TechniqueDecorator` + `CompressionState` | Todas |
| `run_compression_sequence` | Todas las cadenas |
| `generate_labeled_contexts` / `POST /experiment/compare` | Campañas ≤3 |
| `methods.yaml` ids | Las 5 técnicas (stubs) |
| `sequences/rerank_then_truncate.yaml` | C-RT |
| `adapters/llmlingua/reducer.py` | C-RL y primas (falta coser al stub) |
| `ElMisioHybridRetriever` | C6 (falta enganchar al compare) |
| Tope `MAX_PARALLEL_TECHNIQUES = 3` | No abrir 16 ramas: usar campañas |

## Params que se comparten (no clases nuevas)

| Param | Valores en este set | Dónde se setea |
|-------|---------------------|----------------|
| `top_n` | 7, 5, 3 | YAML, no otra clase rerank |
| `max_chars` | 1200, 800 | YAML |
| `keep_ratio` | 0.5, 0.7 | YAML |
| `target_tokens` | 400, 250 | YAML |
| `max_tokens` (resumen) | 256 | YAML |

C-RL y C-RL250 son **el mismo código** con distinto `target_tokens`. C-RP y C-RPm, distinto `keep_ratio`. C-RT y C-R3T, distinto `top_n`.

## Singleton de modelos (obligatorio)

```
proceso experimental
  ├─ CrossEncoderReranker      # 11 combinaciones
  ├─ PromptCompressor LLMLingua-2
  ├─ Sentence scorer / Selective Context
  └─ Extractor RECOMP o BART
```

Cuatro objetos, no dieciséis. El YAML solo elige cuáles se llaman y con qué número.

## Campañas (shared experimental, no shared de código)

El compare no puede disparar 16 combinaciones a la vez. Shared de *metodología*:

1. `identity` \| `truncate_chars` \| `rerank_then_llmlingua2` (o `rerank_then_truncate`)
2. `identity` \| `pruning` \| `summarization`

Mismo `CandidateSet`. No mezclar Likert entre campañas.
