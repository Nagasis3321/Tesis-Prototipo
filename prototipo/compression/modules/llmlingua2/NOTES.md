# LLMLingua-2 — `pan2024llmlingua2` (memoria TFC)

Técnica del catálogo S5: `llmlingua2`. Motor: `LLMLingua2Engine`.
Fachada: `prototipo.compression.techniques.llmlingua2.LLMLingua2Technique`.
Habla el lenguaje de `contract.py` (`TechniqueInput` → `TechniqueOutput`,
sellos `s5_*`).

Ancla: Pan et al., Findings ACL 2024
([`pan2024llmlingua2.md`](../../../../Bibliografia/Anteproyecto/documentacion/pan2024llmlingua2.md)).
Docs de diseño: [`tecnica-llmlingua2.md`](../../../../Bibliografia/EjecucionTesis/Combinaciones%20tecnicas%20Reduccion%20de%20tokens/00-shared/tecnica-llmlingua2.md),
[`nucleo-reduccion.md`](../../../../Bibliografia/EjecucionTesis/C1-marco/nucleo-reduccion.md) §3.

LongLLMLingua **compone** este motor en el paso fine
(`LLMLingua2Engine.apply` + `drop_tokens_to_budget`). No cambiar esas
firmas.

---

## 1. Qué ES

Clasificador **token-level destilado**, **task-agnostic** y
**extractivo** (Pan et al. 2024). Un encoder chico (BERT / XLM-RoBERTa)
mira cada unidad léxica del prompt y decide *keep / drop*. Lo que
sobrevive se concatena: Groq lee español recortado, a veces telegráfico,
pero **las palabras que quedan salieron del PDF**. No reescribe.

En el paper la señal de keep/drop se destila desde un LLM maestro hacia
ese encoder. El presupuesto se pide en tokens (`target_tokens=400` por
defecto; `250` en C-RL250). Familia de catálogo: `prompt`. Unidad:
`token`. Extractivo: `true`.

**Task-agnostic (tesis):** la poda **no** se condiciona a la pregunta.
En la API Microsoft eso es `PromptCompressor(..., use_llmlingua2=True)`
+ `question=""` / sin `condition_in_question` de LongLLMLingua.
`force_context_ids` fuerza índices de contexto a conservar (lista de
enteros); no es ranking question-aware. No confundir con LongLLMLingua
(`rank_method="longllmlingua"`, coarse-to-fine question-aware).

El puerto `TechniqueModule` declara `requires_query=true` porque el
pipeline RAG siempre trae pregunta; el camino `library` la **ignora**
para la decisión keep/drop.

---

## 2. Qué NO ES

- **No** es LongLLMLingua (`jiang2024longllmlingua`): aquel es
  *coarse-to-fine* (primero documentos, después tokens). Aquí no hay
  selección de chunks; entra el concatenado y sale un texto más corto.
  El coarse de Jiang se aproxima en el TFC con la cadena
  `rerank → llmlingua2` (C-RL) o con el id `longllmlingua`, que
  **importa** este motor. No encadenar `longllmlingua` + `llmlingua2`
  (doble fine).
- **No** es summarization / RECOMP abstractivo: no genera oraciones
  nuevas. No es BART.
- **No** es LLMLingua-1 (`jiang2023llmlingua`): aquel puntúa por
  perplejidad de un LM causal. LLMLingua-2 reformula la poda como
  clasificación token-level destilada, más rápida.
- **No** es pruning / EXIT / CPC: esos cortan **oraciones**. Este corta
  **tokens / palabras**.
- **No** es un sistema RAG ni xRAG (no recupera; no proyecta a
  embeddings).

---

## 3. GAP vs paper

| Camino | Qué hace | ¿Es Pan 2024? |
|--------|----------|---------------|
| `backend=library` | `PromptCompressor(use_llmlingua2=True)` + modelo MeetingBank | **Sí** (paper-faithful) |
| `backend=offline` | Ranking léxico `drop_tokens_to_budget` | **No** — proxy CI |
| `backend=auto` | library si `import llmlingua` ok; si no, offline | Depende del entorno |

**Offline ≈ ranking léxico de tokens, no el encoder destilado.**

`drop_tokens_to_budget` puntúa cada span con una heurística:

| Señal | Score |
|-------|-------|
| Término de la query (fold), solo si `task_agnostic=false` | 1.0 |
| Dígito (plazos, horarios, aranceles) | 0.85 |
| Contenido restante | 0.4 |
| Stopword | 0.05 |

Se eligen los mejores en orden original hasta el presupuesto. Es
extractivo, pero **no** es destilación ni clasificación contextual
bidireccional.

`backend=library` apunta al modelo Microsoft vía
`adapters/llmlingua/reducer.py` con **`use_llmlingua2=True`**. Sin
ese flag el default de la lib es LLMLingua-1 (incorrecto para esta
ficha). La suite **no** descarga pesos: si no hay `llmlingua`,
`backend=library` → `ImportError`; `backend=auto` cae a offline.

Citar el prototipo offline como “LLMLingua-2 de Pan 2024” sería
incorrecto: es un **proxy léxico** del mismo *contrato I/O*.

---

## 4. Por qué ElMisio

Texto institucional repetitivo (“en el marco de…”, “el interesado
deberá…”, encabezados). Un filtro extractivo borra relleno y **no
parafrasea plazos**: “vence el día 10” no se vuelve “hay que pagar a
principios de mes”. En trámites, parafrasear un vencimiento es un
error de faithfulness.

No resuelve retrieval malo: si S4 trajo el PDF equivocado, comprimir
fielmente el ruido no inventa la sede correcta. Por eso C-RL
(rerank antes) es la hipótesis fuerte.

Overhead vs ahorro en Groq: candidato práctico C7. Default 400 tokens
cabe en la ventana y deja margen para instrucción + pregunta.

---

## 5. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto público | `TechniqueModule.compress(chunks, params, query) -> list[Chunk]` |
| Puerto interno | `LLMLingua2Engine.apply(TechniqueInput) -> TechniqueOutput` |
| Función compartida | `drop_tokens_to_budget(text, query, target_tokens) -> str` |
| `requires_query` | `true` (pipeline); library ignora query en keep/drop |
| `default_params` | `{target_tokens: 400, backend: auto, task_agnostic: true}` |
| Familia `s5_family` | `prompt` |
| Unidad `s5_unit` | `token` |
| `s5_extractive` | `true` |
| `s5_backend` | `offline` \| `library` (resuelto; `auto` no queda en el sello) |
| `s5_method` | `llmlingua2` (o el `method_id` del input: LongLLMLingua pasa el suyo) |

**Params.** `target_tokens`, `backend` (`auto`\|`offline`\|`library`),
`task_agnostic`, `force_context_ids` (lista o `"0,2"`),
`use_context_level_filter` (default false = solo token-level),
`model_name`, `force_reserve_digit`, `scorer`/`protect_facts` (solo offline).

**Salida.** Un solo `Chunk(id="compressed")` con `source_ids`. Warning
offline marca el GAP y apunta a `library|auto`.

**Extras:** `tokens_in`, `target_tokens`, `backend`,
`backend_requested`, `task_agnostic` (+ sellos de `stamped`).

Inmutabilidad: no muta `inp.chunks`.

---

## 6. Cómo se cose el adapter sin que `core/` importe `llmlingua`

```
catálogo S5 (techniques/llmlingua2.py)
    → LLMLingua2Engine.apply
         backend=auto     → resolve_backend()
         backend=offline  → drop_tokens_to_budget
         backend=library  → adapters/llmlingua/reducer.py
                              → PromptCompressor(use_llmlingua2=True)
```

1. `core/registry.py` registra `LLMLingua2Reducer` (try/except). Importa
   el **adapter**, no el paquete `llmlingua`.
2. El adapter hace `from llmlingua import PromptCompressor` **dentro**
   de `reduce()`, con `use_llmlingua2=True` y modelo MeetingBank.
3. El motor S5 solo importa el adapter en la rama library.
4. Tests offline no descargan pesos; tests library se skippean sin lib.

---

## 7. Cómo se encadena

**Sola (compare).** Rama C7: `["identity", "truncate_chars", "llmlingua2"]`.

```python
from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.compare import compare_methods  # si existe
# o via decorator / runner:

catalog = MethodCatalog.from_file()
tech = catalog.build("llmlingua2")
# defaults: target_tokens=400, backend=auto, task_agnostic=true
chunks = tech.compress(chunks, {}, query)
# paper-faithful explícito:
chunks = tech.compress(
    chunks,
    {"backend": "library", "target_tokens": 400, "force_context_ids": []},
    query,
)
```

**Cadenas YAML.** C-RL, C-LT, C-RLT, C-PL, C-RL250, C-R3LT.

**LongLLMLingua.** Importa `LLMLingua2Engine` para el fine. No editar
esa composición desde este módulo.

No hay Docker. No hay pesos en el default CI (`auto` → offline).
