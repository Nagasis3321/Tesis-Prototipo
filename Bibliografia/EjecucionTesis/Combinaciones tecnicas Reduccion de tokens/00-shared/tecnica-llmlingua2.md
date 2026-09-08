# Técnica: LLMLingua-2 (borrar tokens mirando la pregunta)

Se usa en: C-RL, C-LT, C-RLT, C-PL, C-RL250, C-R3LT.

## Al nivel más simple

Es un filtro de palabras, no un resumen. Un modelo chico (tipo BERT/XLM-R) mira cada token del contexto y de la pregunta y decide: **se queda / se va**. Lo que sobrevive se concatena. Groq lee español recortado, a veces un poco telegráfico, pero **las palabras que quedan salieron del PDF**. No reescribe “deberá presentar DNI” como “hay que llevar documento” (eso sería abstractivo).

El presupuesto se pide en tokens: `target_tokens=400` (default del prototipo) o `250` (C-RL250).

## Qué entra y qué sale

- Entra: texto de los chunks + pregunta.
- Sale: un texto más corto (~400 tokens). En el decorator se suele envolver en un chunk único.
- `requires_query`: sí (question-aware). Hay modo task-agnostic en el paper; ElMisio usa la pregunta.

Analogía: un editor que borra adjetivos y cláusulas de relleno hasta entrar en 400 palabras-máquina, sin cambiar los números.

## Cómo lo hace (lógica)

Pan et al., Findings ACL 2024. Destilan la decisión “¿este token importa?” desde un LLM grande hacia un clasificador chico. Por eso es **rápido** (~150 ms en el paper) comparado con LLMLingua-1 (que puntúa con un Llama causal).

LongLLMLingua (Jiang ACL 2024) es el primo *coarse-to-fine*: primero pondera documentos respecto de la pregunta, después recorta tokens. En ElMisio ese “coarse” se aproxima con **rerank → llmlingua2** (C-RL), sin reentrenar LongLLMLingua.

Wang et al. EMNLP 2024: en QA, RECOMP a veces gana a LongLLMLingua; LongLLMLingua generaliza mejor sin train in-domain. El TFC no entrena RECOMP en trámites argentinos, así que LLMLingua-2 + rerank es la vía práctica.

## Resultados que da

| Target | Tokens out vs 4 800 | Calidad esperada |
|--------|---------------------|------------------|
| 400 | ~12× | 4/5 si el rerank ya filtró basura |
| 250 | ~19× | 3/5: más riesgo de perder un requisito |

Sin rerank previo, el presupuesto de 400 tokens se gasta también en el PDF del organismo equivocado.

Incompatible con Groq: xRAG (un embedding). LLMLingua-2 sale **texto**; Groq lo acepta.

## Costo

- Implementación: media. `pip install llmlingua` en venv de experimentos (no en producto). Adapter: `prototipo/adapters/llmlingua/reducer.py`. El catálogo `llmlingua2` default es `backend=offline` (ranking léxico); `backend=library` llama al adapter. `core/` no importa `llmlingua`.
- Procesamiento: ~150 ms CPU/GPU chica por pregunta. Un solo `PromptCompressor` en memoria para C-RL, C-LT, C-RLT, etc.
- Groq: barato porque el prompt ya es corto → tiempo total ~0,6–0,7 s.

## En el prototipo

Id: `llmlingua2`. Default `target_tokens=400`, `backend=offline`. Motor: `modules/llmlingua2/engine.py` (`drop_tokens_to_budget`). `backend=library` → adapter `PromptCompressor` (ImportError si no hay lib). Un chunk `compressed` con `source_ids`. GAP: offline no es el encoder destilado de Pan 2024.
