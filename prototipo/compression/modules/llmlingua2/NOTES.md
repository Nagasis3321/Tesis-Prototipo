# LLMLingua-2 — `pan2024llmlingua2` (memoria TFC)

Técnica del catálogo S5: `llmlingua2`. Motor: `LLMLingua2Engine` +
`drop_tokens_to_budget`. Fachada:
`prototipo.compression.techniques.llmlingua2.LLMLingua2Technique`.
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
`token`. Extractivo: `true`. Query-aware en ElMisio (`requires_query`).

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

**Offline ≈ ranking léxico de tokens, no el encoder destilado de Pan
2024.**

`backend=offline` (default) no carga XLM-R ni `PromptCompressor`.
`drop_tokens_to_budget` puntúa cada span con una heurística:

| Señal | Score |
|-------|-------|
| Término de la query (fold) | 1.0 |
| Dígito (plazos, horarios, aranceles) | 0.85 |
| Contenido restante | 0.4 |
| Stopword | 0.05 |

Se eligen los mejores en orden original hasta el presupuesto. Es
extractivo y query-aware, pero **no** es destilación de datos ni
clasificación contextual bidireccional. El paper mira vecinos y
sintaxis; offline no.

`backend=library` sí apunta al modelo Microsoft vía el adapter. La
suite **no** lo descarga. Sin `llmlingua` instalado, `ImportError` es
el comportamiento correcto.

Citar el prototipo offline como “LLMLingua-2 de Pan 2024” sería
incorrecto: es un **proxy léxico** del mismo *contrato I/O* (extractivo
token-level, `target_tokens`).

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
| `requires_query` | `true` |
| `default_params` | `{target_tokens: 400, backend: offline}` |
| Familia `s5_family` | `prompt` |
| Unidad `s5_unit` | `token` |
| `s5_extractive` | `true` |
| `s5_backend` | `offline` \| `library` |
| `s5_method` | `llmlingua2` (o el `method_id` del input: LongLLMLingua pasa el suyo) |

**Entrada.** Chunks de S4 (o de un paso previo) + pregunta. Params:
`target_tokens`, `backend`.

**Salida.** Un solo `Chunk(id="compressed")` con `source_ids` de los
chunks de origen. El decorator espera `list[Chunk]`; un elemento es
válido. Warning offline: menciona `backend=offline` (sin
PromptCompressor).

**Extras:** `tokens_in`, `target_tokens`, `backend` (más los sellos de
`stamped`).

Inmutabilidad: no muta `inp.chunks`.

---

## 6. Cómo se cose el adapter sin que `core/` importe `llmlingua`

Tres capas; el import de la lib es **perezoso** y nunca entra a
`prototipo/core/`:

```
catálogo S5 (techniques/llmlingua2.py)
    → LLMLingua2Engine.apply
         backend=offline  → drop_tokens_to_budget
         backend=library  → adapters/llmlingua/reducer.py
                              → PromptCompressor  (import dentro de reduce())
```

1. `core/registry.py` registra `LLMLingua2Reducer` en
   `_register_optional_adapters` (try/except). Importa el **adapter**,
   no el paquete `llmlingua`. Si el módulo no está, el núcleo sigue.
2. El adapter (`adapters/llmlingua/reducer.py`) implementa
   `ContextReducer`. El `from llmlingua import PromptCompressor` vive
   **dentro** de `reduce()`, no a nivel de módulo. Sin lib: `ImportError`
   con puntero a `receta-adopcion-biblioteca.md`.
3. El motor S5 solo importa el adapter cuando `backend=library`. El
   default offline no toca esa ruta. Tests no descargan pesos.

Así el compare y las cadenas YAML (`rerank_then_llmlingua2`, etc.)
miden `llmlingua2` sin que el grafo S1–S7 dependa de Microsoft. El
puerto `ContextReducer` y el puerto `TechniqueModule` son dos enchufes
del mismo `method_id`; no hay un tercer id `llmlingua`.

---

## 7. Cómo se encadena

**Sola (compare).** Rama C7: `["identity", "truncate_chars", "llmlingua2"]`.

**Cadenas YAML.** C-RL, C-LT, C-RLT, C-PL, C-RL250, C-R3LT. El
concatenado de chunks (o el top-N del rerank) entra al motor; sale un
chunk `compressed`. Encadenar `llmlingua2 → rerank` no tiene sentido:
ya no hay chunks ranqueables.

**LongLLMLingua.** Importa `LLMLingua2Engine` para el fine. No editar
esa composición desde este módulo.

No hay Docker. No hay pesos en el default.
