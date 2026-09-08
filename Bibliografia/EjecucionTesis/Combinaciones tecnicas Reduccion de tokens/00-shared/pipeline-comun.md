# Pipeline común (se implementa una vez)

Todas las combinaciones de esta carpeta hablan el mismo idioma. Si este contrato está bien, agregar la combinación 17 es un YAML, no un fork del chatbot.

## Idea en una frase

El ciudadano pregunta. ElMisio **ya** buscó en los 8 PDFs y trajo 5–7 fragmentos (`CandidateSet`). Recién ahí entra S5: acortar ese texto **antes** de mandarlo a Groq. Una combinación es una receta de cómo acortar.

La KB entera (~45 000 tokens) **no** entra al prompt. Entra el top-k. El escenario de las tablas: **6 fragmentos × ~800 tokens ≈ 4 800 tokens** de entrada a S5.

## Piezas que no se tocan al sumar una combinación

| Pieza | Dónde vive | Por qué es shared |
|-------------------|-------------------|
| Pregunta + historial | `UserMessage` (S1) | Todas las técnicas query-aware leen el mismo objeto |
| Fragmentos recuperados | `CandidateSet` / `Chunk` (S4) | Se **copia** por rama; nadie muta el original |
| Enchufe de una técnica | `TechniqueDecorator` | Llama `compress(chunks, params, query)` y guarda el resultado |
| Cadena | `run_compression_sequence` | Lee un YAML y aplica paso 1, luego paso 2, sobre lo que quedó |
| Compare | `generate_labeled_contexts` | Hasta **3** recetas en paralelo, misma pregunta, mismos candidatos |
| Armado del prompt + Groq | S6 | Recibe texto corto; no sabe si vino de truncate o de LLMLingua |
| Producto `/answer/` | ElMisio | **No se modifica**. El experimento vive en `prototipo/` |

```mermaid
flowchart TD
  Q["Pregunta del ciudadano"] --> S4["S4 retrieval ElMisio una vez"]
  S4 --> CS["CandidateSet 5 a 7 chunks"]
  CS --> A["Rama A: identity"]
  CS --> B["Rama B: truncate"]
  CS --> C["Rama C: YAML combinacion"]
  C --> C1["Paso 1 tecnica"]
  C1 --> C2["Paso 2 tecnica"]
  C2 --> C3["Paso 3 opcional"]
  A --> G["S6 Groq x3"]
  B --> G
  C3 --> G
```

Eso es **C6** cuando S4 es de verdad ElMisio. Hoy el compare todavía recibe `candidates` a mano; el cableado de ramas ya existe.

## Cómo se escribe una combinación (sin código nuevo de técnica)

Archivo `prototipo/compression/sequences/<nombre>.yaml`:

- El `name` **debe** ser igual al nombre del archivo.
- Cada `step.method` es un id del catálogo (`rerank`, `truncate_chars`, `pruning`, `llmlingua2`, `summarization`).
- `params` pisa los defaults del catálogo.
- En el compare, **toda la cadena cuenta como 1 de 3 ramas**.

Hoy existe solo `rerank_then_truncate.yaml`. El resto de combinaciones se copian de esa plantilla.

## Orden que el pipeline respeta (y el que no)

Correcto: **filtrar documentos → comprimir texto → tope duro de caracteres**.

Incorrecto (no implementar):

| Orden | Por qué rompe el shared |
|-------|-------------------------|
| truncate → rerank | El rerank ya no ve las oraciones cortadas |
| resumen → pruning | Ya no hay frases originales que podar |
| llmlingua2 → rerank | El texto sale mezclado a nivel token; no hay chunks ranqueables |

## Qué hay que programar de verdad (una vez por *técnica*, no por combinación)

Hoy casi todo es `StubTechnique`: devuelve los mismos chunks. El shared de implementación, en este orden:

1. `truncate_chars` que **corte** (`max_chars`).
2. Enganchar S4 ElMisio una vez al compare (C6).
3. `llmlingua2` del catálogo delegando en `adapters/llmlingua/reducer.py`.
4. `rerank` con un cross-encoder (o ColBERT) sobre los 5–7 chunks.
5. `pruning` (Selective Context / puntuación de oraciones).
6. `summarization` (RECOMP extractivo preferible a BART abstractivo en trámites).

Hasta (1), identity y truncate son la misma rama con distinto nombre. Hasta (3), “LLMLingua-2” en el compare no comprime.

## Costos que se pagan una vez vs por consulta

| Costo | Cuándo | Shared |
|-------|--------|--------|
| Instalar `llmlingua`, un cross-encoder, un BART | Una vez en el venv de *experimentos* | Sí |
| Cargar el modelo a RAM | Una vez al arrancar el proceso | Sí: un singleton, no un load por combinación |
| Inferencia rerank / prune / lingua | **Cada pregunta** | El mismo objeto modelo; cambia el YAML |
| Tokens Groq | Cada pregunta × cada rama | S6 shared; el ahorro depende de cuánto dejó S5 |

No cargar tres veces LLMLingua-2 porque hay tres combinaciones que lo usan. Un `PromptCompressor()` global.
