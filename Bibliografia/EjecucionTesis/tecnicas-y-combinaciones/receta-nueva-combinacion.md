# Receta: nueva técnica o nueva combinación

Pasos para que “combinar” sea mecánico. **No hace falta tocar** S1, S2, S3,
S6, S7 ni `process_chain` de ElMisio. Esta nota describe *qué* archivos
cambiar en `prototipo/`; el código lo escribe otra sesión. Acá no hay parches.

Hay tres palancas, en este orden de invasividad:

1. **Método suelto** en el catálogo → aparece como `technique_id` en el compare.
2. **Secuencia YAML** → cadena de métodos ya catalogados (`name` = filename).
3. **Rama paralela** → sumar ese id (método o secuencia) a una lista de ≤3.

Casi siempre una combinación nueva es solo (2) o (3). (1) solo si la familia
todavía no existe (`xrag` no se agrega “por completar”; ver familias).

---

## A. Agregar un método al catálogo

Archivos:

- `prototipo/compression/catalog/methods.yaml`
- `prototipo/compression/techniques/<nombre>.py` (clase con `compress`)

### 1. Entrada YAML

Copia el bloque de un vecino. Campos que el catálogo lee
(`MethodCatalog.from_file`):

```yaml
  mi_metodo:
    class: prototipo.compression.techniques.mi_metodo.MiMetodoTechnique
    requires_query: true   # false si no usa la pregunta (truncate, identity)
    description: Una línea en castellano.
    params:
      budget:
        type: int
        default: 400
```

- La clave (`mi_metodo`) **es** el `technique_id`.
- `class` se importa con `importlib`; el módulo tiene que existir.
- `params.*.default` pasa a `technique.default_params`. El paso de una
  secuencia puede pisarlos.
- `requires_query: true` + pregunta vacía → `RequiresQueryError` en el
  decorator (no en tu clase).

### 2. Stub en `techniques/`

Mínimo viable (como `summarization.py` hoy):

- `method_id` igual a la clave del YAML.
- `requires_query` y `default_params` alineados (el catálogo los pisa al
  `build`, pero conviene que coincidan).
- Heredar `StubTechnique` mientras no haya lógica: `compress` devuelve los
  mismos chunks y deja warning.

Cuando deje de ser stub: implementar `compress(chunks, params, query) -> list[Chunk]`.
La técnica **no** ve `CompressionState`, ni a otras técnicas, ni arma el
`ReducedContext`. Eso lo hace `TechniqueDecorator`.

Si la lib es de terceros (LLMLingua, cross-encoder, LangChain compressor):

- Adapter en `prototipo/adapters/<lib>/` contra el puerto
  (`ContextReducer` o `Reranker`).
- El núcleo (`core/`) no importa esa lib.
- Receta larga: `prototipo/docs/receta-adopcion-biblioteca.md`.

Dos vías de enchufe (hoy `llmlingua2` está así, a medias):

| Vía | Quién llama | Qué implementar |
|-----|-------------|-----------------|
| Catálogo / compare / secuencias | `catalog.build` → `technique.compress` | clase en `techniques/` |
| Pipeline S1–S7 (`reducer: …`) | `ContextReducer.reduce` | adapter + `registry.register` |

Para que el compare *y* el pipeline usen la misma lógica, el stub de
`techniques/` tiene que delegar en el adapter (o ser el adapter). Si no,
`generate_labeled_contexts(["llmlingua2"])` seguirá siendo identidad con warning.

### 3. Comprobar que el id existe

`MethodCatalog.from_file().known()` debe listar el nuevo id. A partir de ahí
ya entra en paralelo:

```python
generate_labeled_contexts(pregunta, ["identity", "truncate_chars", "mi_metodo"], ...)
```

No hace falta YAML de secuencia si el método se usa solo.

---

## B. Agregar una secuencia (cadena)

Archivo nuevo: `prototipo/compression/sequences/<nombre>.yaml`

Reglas que el runner **exige** (`load_sequence`):

1. `name` **igual** al stem del archivo. Si el archivo es
   `rerank_then_truncate.yaml`, `name: rerank_then_truncate`. Si no →
   `SequenceNameMismatchError`.
2. `steps` no vacío. Cada item: `method` (id del catálogo) + `params` opcional.
3. Cada `method` tiene que existir en `methods.yaml`. La secuencia **no**
   declara clases nuevas.

Plantilla (copiar de `rerank_then_truncate.yaml`):

```yaml
name: rerank_then_llmlingua2   # = nombre del archivo
description: >
  Re-ranking query-aware y después LLMLingua-2.
steps:
  - method: rerank
    params:
      top_n: 7
  - method: llmlingua2
    params:
      target_tokens: 400
```

Ejecutar:

```python
from prototipo.compression import run_compression_sequence

reduced = run_compression_sequence(
    "rerank_then_llmlingua2",  # name / stem
    user_message=pregunta,
    candidates=candidatos,
)
# reduced.method_id == "rerank_then_llmlingua2"
```

El decorator encadena: salida de `rerank` = entrada de `llmlingua2`. No hay
tope de 3 **pasos**. El tope de 3 es de **ramas paralelas**.

No uses `experiments/configs/*.yaml` como secuencia: ese formato es de
pipeline (`retriever`, `reducer`, `llm`, …). Un
`method_id: rerank_then_llmlingua2` ahí no registra el archivo de
`sequences/` por magia; son capas distintas.

---

## C. Rama paralela (compare ≤ 3)

No se crea un archivo nuevo: se pasa una lista.

```python
from prototipo.generation import generate_labeled_contexts
from prototipo.core.trials import TechniqueRequest

# ids sueltos (catálogo)
generate_labeled_contexts(pregunta, ["identity", "truncate_chars", "pruning"], candidatos)

# mezcla método + secuencia (la secuencia es 1 rama)
generate_labeled_contexts(
    pregunta,
    ["identity", "truncate_chars", "rerank_then_truncate"],
    candidatos,
)

# params por rama (sin YAML)
generate_labeled_contexts(
    pregunta,
    [
        "identity",
        {"technique_id": "truncate_chars", "params": {"max_chars": 800}},
        TechniqueRequest(technique_id="llmlingua2", params={"target_tokens": 300}),
    ],
    candidatos,
)
```

Resolución por id (`generation/generator.py`):

1. Si está en `catalog.known()` → un `TechniqueDecorator` con esa clase.
2. Si no → `run_compression_sequence(technique_id)` (busca YAML).
3. Si no es ni método ni secuencia → error.

Límites:

- 0 técnicas → `EmptyTechniquesError`
- más de 3 → `TooManyTechniquesError` (`MAX_PARALLEL_TECHNIQUES = 3`)
- `order` = orden de las tarjetas en la UI, **no** “primero corre A y después B”

HTTP: `POST /experiment/compare` body
`{ "question": "...", "techniques": [ ... ], "candidates": [ ... ] }`.

### Cómo no pasarse de 3

Querés identity + truncate + rerank + llmlingua2 → **no** pongas cuatro ids.
Fundí los dos últimos en un YAML (`rerank_then_llmlingua2`) y dejá tres ramas.

Querés cuatro *políticas* distintas → dos llamados `compare` (o dos
`generate_labeled_contexts`) con el **mismo** `CandidateSet`. Eso es el
espíritu de C6 (un S4, varios S5), aunque hoy el set lo armes a mano.

---

## D. Checklist rápido

Nueva familia (método):

- [ ] Bloque en `methods.yaml` con `class`, `requires_query`, `params.default`
- [ ] Clase en `techniques/` (`method_id` = clave YAML)
- [ ] Si hay lib: adapter en `adapters/` + registry; el stub delega o se
      reemplaza
- [ ] Decidir si entra al compare como rama (lista) o solo dentro de cadenas

Nueva cadena:

- [ ] Todos los `method` ya están en el catálogo
- [ ] `sequences/<name>.yaml` con `name: <name>`
- [ ] Probar `run_compression_sequence("<name>", ...)`
- [ ] Opcional: usarla como tercer id en un compare junto a `identity` y
      `truncate_chars`

Nueva rama de compare:

- [ ] La lista tiene 1..3 ids
- [ ] Cada id es catálogo **o** `name` de secuencia
- [ ] Los `candidates` son conscientes: juguete (hoy) vs ElMisio (C6, todavía no)

No hace falta:

- Editar `PromptBuilder`, tokenizador, FAISS, ni el chat de producto
- Un DTO nuevo por técnica (`Chunk` + `UserMessage` alcanzan)
- Poner xRAG en el catálogo para “cerrar el diagrama”

---

## E. Mini-mapa mental

```
methods.yaml  ──build──►  techniques/*.py  ──compress──►  chunks
       │                        ▲
       │                        │ steps.method
       └────────        sequences/*.yaml  (cadena, 1 technique_id)
                        generation lista ≤3  (paralelo, 1..3 technique_id)
```

Si el usuario pide “combinar A, B y C”:

- **en serie** (la salida de A alimenta B) → YAML, un nombre.
- **al mismo tiempo** (tres respuestas en la ficha ciega) → lista de ids.
- **las dos cosas** → YAML para la serie, y ese `name` como una de las ≤3 ramas.
