# Técnicas S5 y cómo combinarlas

Guía operativa para **combinar técnicas de reducción de tokens** en el prototipo
sin tocar ElMisio (`POST /answer/` sigue igual).

Leé primero el [glosario S1–S7](../00-glosario-pipeline.md). S5 es el corazón
del TFC: entran chunks recuperados (+ a veces la pregunta) y sale contexto más
corto hacia S6.

## Qué hay acá

| Archivo | Para qué |
|---------|----------|
| [familias-s5.md](familias-s5.md) | Las 6 familias del diagrama: I/O, `requires_query`, si es stub hoy |
| [analisis-opciones-s5.md](analisis-opciones-s5.md) | Solas + **16 cadenas** + cascadas; tokens / calidad / tiempo (hipótesis) |
| [opciones-s5.yaml](opciones-s5.yaml) | Misma tabla, machine-readable |
| [combinaciones-candidatas.md](combinaciones-candidatas.md) | 8 recetas concretas (paralelo o cadena) con hipótesis ElMisio |
| [receta-nueva-combinacion.md](receta-nueva-combinacion.md) | Cómo agregar un método, un YAML o una rama de compare |
| [ideas-implementacion.md](ideas-implementacion.md) | Orden práctico: truncate real → fork S4/S5 → LLMLingua-2 |

Mapa ampliado (una carpeta por combinación + shared): [`../Combinaciones tecnicas Reduccion de tokens/`](../Combinaciones%20tecnicas%20Reduccion%20de%20tokens/).

## Dos formas de combinar (no las mezcles)

El prototipo ya distingue **cadena** y **paralelo**. No son lo mismo, y **ninguna
de las dos es C6**.

```
                    misma pregunta
                          │
                    S4  (una vez)     ← eso es C6: no repetir retrieval
                          │
                    CandidateSet
                     /    |    \
                   S5    S5    S5     ← PARALELO (máx. 3 ramas)
                  id.  trunc.  YAML   ← cada rama es un technique_id
                           │
                     (si la rama es YAML:
                      rerank → truncate)  ← CADENA (pasos en serie)
```

### 1. Cadena YAML — *una* técnica hecha de pasos

Archivo en `prototipo/compression/sequences/`. El `name` **debe coincidir** con
el nombre del archivo (sin extensión). Cada `step` corre **después** del
anterior, sobre los chunks que dejó el paso previo (`TechniqueDecorator`).

Hoy existe:

- `rerank_then_truncate` → `rerank` (`top_n=5`) y luego `truncate_chars` (`max_chars=800`)

En el compare, **toda la cadena cuenta como 1 de las 3 ramas**. No “gasta” un
slot por paso.

```python
from prototipo.compression import run_compression_sequence

reduced = run_compression_sequence(
    "rerank_then_truncate",
    user_message="¿cuándo son las inscripciones?",
    candidates=[{"id": "1", "text": "chunk..."}],
)
# reduced.method_id == "rerank_then_truncate"
```

### 2. Paralelo compare — hasta 3 ramas independientes

Lista de 1 a 3 ids en `generate_labeled_contexts(...)`. Cada id es un método del
catálogo **o** el nombre de una secuencia YAML. Mismo mensaje, **copia** de los
mismos candidatos, hilos distintos. `order` es de presentación, no de
dependencia. Tope: `MAX_PARALLEL_TECHNIQUES = 3` (`prototipo/core/trials.py`).

```python
from prototipo.generation import generate_labeled_contexts

bundle = generate_labeled_contexts(
    {"question": "¿horario?", "history": []},
    ["identity", "truncate_chars", "llmlingua2"],  # 3 ramas, no una cadena
    candidates=[{"id": "1", "text": "Abre de 8 a 14."}],
)
```

HTTP de tesis: `POST /experiment/compare` con `{question, techniques, candidates?}`.
No se monta en ElMisio.

Si pedís 4 ids → `TooManyTechniquesError`. Si querés “rerank y después truncar
y además comparar contra identity”, la cadena va **adentro de una rama**:

```python
["identity", "truncate_chars", "rerank_then_truncate"]  # 3 ramas; la 3ª es cadena
```

## C6 no es “combinar técnicas”

En el glosario, **C6** = el compare **aún no replica el retrieval de ElMisio**.

Hoy `compare` / `generate_labeled_contexts`:

- sí aplica hasta 3 técnicas S5 y llama al LLM;
- **no** busca en BM25+FAISS a partir de la pregunta;
- los `candidates` se pasan a mano (o quedan vacíos).

Estás comparando compresores sobre el texto que vos le diste, no sobre lo que
ElMisio recuperaría para esa consulta.

**Qué falta para C6:** una sola pasada S4 (`elmisio_hybrid`) → el mismo
`CandidateSet` a las 3 ramas S5 → S6. Sin eso, C6 no “replica ElMisio”; replica
solo el tramo comprimir+generar.

| Concepto | Dónde | Qué hace | Límite |
|----------|--------|----------|--------|
| **Cadena YAML** | `compression/sequences/` | Pasos S5 en serie (rerank *luego* truncate) | Sin tope de 3 pasos; es *una* técnica |
| **Paralelo compare** | `generation/` + `POST /experiment/compare` | Hasta 3 `technique_id` sobre los *mismos* candidatos | Máx. 3 ramas |
| **C6** | Todavía no enganchado | Recuperar ElMisio **una vez** y *después* forkar S5 | Problema de S4, no de cómo se combinan S5 |

Si alguien dice “hagamos C6 con tres técnicas encadenadas”, está mezclando
tres cosas. Primero decidí: ¿cadena (un YAML)? ¿tres ramas (lista)? ¿y el
retrieval es el de ElMisio (C6) o candidatos de juguete?

## Catálogo hoy (`compression/catalog/methods.yaml`)

| `technique_id` | Familia (diagrama) | Stub hoy |
|----------------|--------------------|----------|
| `identity` | control \(C_0\) (sin reducir) | sí (no altera) |
| `truncate_chars` | baseline ElMisio (1200 chars) | **sí** — no trunca de verdad |
| `rerank` | Re-ranking | sí |
| `summarization` | Summarization (RECOMP / BART) | sí |
| `pruning` | Semantic pruning | sí |
| `llmlingua2` | Compresión de prompts | sí en `techniques/`; adapter real en `adapters/llmlingua/` |
| *(no hay id)* | xRAG / ICAE | no está en el catálogo (puerto `EMBEDDINGS`; Groq no lo acepta) |
| *(no hay id)* | LongRAG | no es un reducer; es S3/S4 + `identity` |

Todas las clases de `techniques/` heredan `StubTechnique`: devuelven los mismos
chunks y un warning `"lógica de compresión no aplicada (stub)"`. Combinar
stubs **no produce un experimento de tokens**; solo prueba el cableado.

## Dónde se expresa cada cosa (no confundir YAML)

Hay **tres** tipos de YAML en el prototipo:

1. **Catálogo** — `compression/catalog/methods.yaml`: ids de métodos sueltos.
2. **Secuencia S5** — `compression/sequences/*.yaml`: cadena de esos ids.
   El runner busca por `name` = stem del archivo.
3. **Config de pipeline** — `experiments/configs/*.yaml`: receta S1–S7
   (`retriever`, `reducer`, `llm`, …). Eso **no** es una secuencia de
   compresión. Ejemplo: `rerank_then_llmlingua2.example.yaml` describe un
   grafo de pipeline, no un archivo de `sequences/`.

Para el compare cotidiano usá (2) + la lista de (1). El (3) es para un
`Pipeline` completo cuando C6/C7 estén enganchados.

## Criterio de éxito (tesis)

Agregar una técnica o una combinación = Adapter + catálogo y/o un YAML de
secuencia +, si hace falta, un id más en la lista de compare. Cero cambios en
tokenización, índice, armado del prompt o evaluación.
