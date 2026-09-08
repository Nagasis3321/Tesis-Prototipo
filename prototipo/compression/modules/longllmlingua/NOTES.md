# LongLLMLingua — coarse-to-fine *question-aware* (memoria TFC)

Técnica del catálogo S5: `longllmlingua`. Motor:
`LongLLMLinguaEngine`. Fachada:
`prototipo.compression.techniques.longllmlingua.LongLLMLinguaTechnique`.
Habla el lenguaje de `contract.py` (`TechniqueInput` → `TechniqueOutput`,
sellos `s5_*`).

**Ancla.** `jiang2024longllmlingua` (ACL 2024, Anthology `2024.acl-long.91`).
Ficha: `Bibliografia/Anteproyecto/documentacion/jiang2024longllmlingua.md`.
Marco: `nucleo-reduccion.md` §2.

**No es LongRAG** (`jiang2024longrag`). No Docker. No se edita el código
interno de `rerank` ni de `llmlingua2`: este motor **compone**
`RerankEngine` + `LLMLingua2Engine` con `TechniqueInput.from_call`. Eso
ES el lenguaje compartido (una implementación, no 16).

---

## 1. Qué ES

Compresión de **prompt** para contexto largo, *question-aware*, en dos
escalas (coarse-to-fine):

1. **Coarse** — selección y reordenamiento de *documentos* (chunks).
   Presupuesto: `coarse_top_n` (default 5). Motivo del paper: en
   multi-doc QA el ruido de los PDFs irrelevantes ahoga al LLM, y la
   evidencia en el medio se pierde (*lost in the middle*, `liu2024lost`).
   Reordenar y recortar la cola acerca la evidencia a los extremos del
   prompt.
2. **Fine** — poda de *tokens* sobre el texto que quedó. Presupuesto:
   `target_tokens` (default 400). Conserva spans alineados a la pregunta;
   tira relleno institucional.

Familia de catálogo: `prompt`. Unidad: `token`. Extractivo: `true`
(borra; no reescribe trámites). `requires_query`: `true`.

Pipeline del paper (pedagógico):

```
Prompt_out = Compress_Q( Reorder(Docs), q ; B )
```

Pipeline del prototipo (offline, mismos puertos):

```
S4 chunks (tax, dni, faq, …)
        |
        v
  COARSE   RerankEngine.apply(TechniqueInput(top_n = coarse_top_n))
           overlap léxico query ↔ chunk
        |
        v
  top-n documentos reordenados; cola descartada
        |
        v
  FINE     LLMLingua2Engine.apply(TechniqueInput(target_tokens, backend))
           drop léxico question-aware
        |
        v
  un chunk comprimido   s5_family=prompt  s5_unit=token  s5_extractive=true
```

---

## 2. Qué NO ES

- **No es LongRAG** (`jiang2024longrag`). LongRAG agranda ventanas /
  chunks del *retriever*. LongLLMLingua **encoge** el prompt que ya está
  en S5. Prefijo “Long” ≠ mismo paper.
- **No es LLMLingua-2 solo** (`pan2024llmlingua2`, id `llmlingua2`).
  Aquel es *task-agnostic*, un solo presupuesto de tokens, sin etapa de
  documentos. Aquí el fine *reusa* ese motor; el coarse es la diferencia.
- **No es rerank solo** (`nogueira2019passage`, id `rerank`). El rerank
  elige chunks y no recorta texto interno. Aquí el coarse *reusa* ese
  motor; el fine es la diferencia.
- **No es LLMLingua-1** (`jiang2023llmlingua`): aquel es el antecesor
  (PPL + budget controller). Este paper lo especializa a long context.
- **No sustituye a S4.** Comprime lo que FAISS/BM25 ya trajo. No indexa.

---

## 3. Por qué ElMisio

La KB institucional ronda **~45 k tokens**. El prompt efectivo no es la
KB entera: es **historial + top-k** de trámites (DNI, rentas, turnos).
Eso ya es régimen *long context* multi-documento: varios PDFs
concatenados, evidencia en el medio, cláusulas repetidas (“en el marco
de…”).

La pregunta del ciudadano (“¿cuándo inscribo el DNI?”) debe **condicionar**
qué PDF sobrevive (coarse) y qué palabras del PDF quedan (fine). Truncar
a 1200 caracteres a ciegas (`truncate_chars`) no es question-aware.
Mandar el top-k crudo (`identity`) paga Groq y expone *lost in the
middle*.

LongLLMLingua es la cita de **prioridad alta** del listado de inclusiones
para ese régimen: acelerar *y* situar la evidencia.

Precaución de dominio: borrar tokens puede borrar un “salvo que…”. S7
mide faithfulness, no solo ratio.

---

## 4. GAP respecto del paper (offline)

El prototipo **no** carga un LM de perplejidad ni Contriever. El coarse
y el fine son *proxies* extractivos del mismo lenguaje S5:

| Etapa | Paper (ACL 2024) | Prototipo offline |
|-------|------------------|-------------------|
| Coarse | Importancia de documento condicionada a *q* (LM / retrieval) | `RerankEngine`: **overlap** léxico query↔chunk |
| Fine | Poda de tokens por PPL / importancia question-aware | `LLMLingua2Engine`: **drop léxico** a `target_tokens` |
| Reorder | Document reordering anti *lost in the middle* | El rerank ya ordena por score; la cola se corta |
| Backend | PromptCompressor (familia Microsoft) | `backend=offline` en la suite; `library` enchufa el adapter sin tocar este archivo |

El GAP se declara: medimos la *receta* coarse-then-fine, no la
reproducción bit-a-bit del checkpoint. `backend=library` en el fine
acerca el token-drop al `PromptCompressor` real; el coarse sigue siendo
overlap hasta que exista un reranker con pesos.

---

## 5. Cómo se comparte código (una implementación, no 16)

Las 16 cadenas YAML de `compression/sequences/` no reimplementan
selección de documentos ni poda de tokens. Llaman ids del catálogo.
`longllmlingua` tampoco copia algoritmos: instancia los **mismos**
engines.

```
                 TechniqueInput / TechniqueOutput
                              |
          +-------------------+-------------------+
          |                                       |
   RerankEngine                            LLMLingua2Engine
   (id rerank, unidad chunk)               (id llmlingua2, unidad token)
          |                                       |
          +-------------------+-------------------+
                              |
                    LongLLMLinguaEngine
                    (id longllmlingua: los compone)
                              |
          YAML rerank → llmlingua2     (C-RL: misma composición, dos pasos)
          id suelto longllmlingua      (un paso, mismos engines)
```

Por eso **no se encadena en YAML** `longllmlingua` + `llmlingua2`:

```
NO   steps: [longllmlingua, llmlingua2]   # el fine ya fue esa poda
SÍ   un paso `longllmlingua`
SÍ   YAML `rerank` → `llmlingua2`         # equivalente explícito (C-RL)
```

Una cadena `longllmlingua → llmlingua2` comprimiría dos veces el mismo
presupuesto y ensuciaría el compare (ΔC y RAGAS de una política
distinta a la del paper). El catálogo lo advierte:
`methods.yaml` → `longllmlingua.description`.

No hay YAML nuevo en las 16 secuencias: C-RL ya cubre el equivalente
en dos ids. Este método existe para el compare de **una** rama
`jiang2024longllmlingua` frente a identity / truncate / llmlingua2-solo.

---

## 6. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto público | `TechniqueModule.compress(chunks, params, query) -> list[Chunk]` |
| Puerto interno | `LongLLMLinguaEngine.apply(TechniqueInput) -> TechniqueOutput` |
| `requires_query` | `true` |
| `default_params` | `target_tokens=400`, `coarse_top_n=5`, `backend=offline` |
| Familia `s5_family` | `prompt` |
| Unidad `s5_unit` | `token` |
| `s5_extractive` | `true` |
| `s5_backend` | el `backend` pedido (`offline` en la suite) |
| `s5_method` | `longllmlingua` |

**Entrada.** Chunks de S4 + pregunta. `coarse_top_n` → `top_n` del
rerank. `target_tokens` y `backend` → el fine.

**Salida.** Un chunk comprimido (el fine aplana). Metadata `s5_*` del
método compuesto (no se deja el sello de `rerank` como familia final).

**Extras** (además de los de `stamped`):

- `tokens_in`, `target_tokens`, `coarse_top_n`
- `coarse_selected_ids` — ids que sobrevivieron el coarse
- `tokens_after_coarse` — presupuesto *antes* del fine (para auditar
  que hubo dos escalas)
- `citation` = `jiang2024longllmlingua`

**Warnings.** Una línea coarse-to-fine, más las de los engines
compuestos (p. ej. chunks descartados; `backend=offline` sin
`PromptCompressor`). Nunca warning de stub.

Inmutabilidad: no muta `inp.chunks`. El coarse clona; el fine crea un
chunk nuevo.

---

## 7. Cómo se encadena

**Paralelo (compare ≤ 3).** `longllmlingua` es *una* rama. Ejemplo
canónico del TFC long-context:
`["identity", "truncate_chars", "longllmlingua"]` o
`["identity", "llmlingua2", "longllmlingua"]` (este último mide qué
suma el coarse sobre el fine solo).

**Cadena YAML.** No añadir `llmlingua2` después. Si se quiere el
equivalente en dos ids, usar `rerank_then_llmlingua2.yaml` (C-RL), no
este método. Encadenar `longllmlingua → truncate_chars` sí es legal
(tijera dura *después* del presupuesto de tokens), pero no es el
paper.

No Docker. No `POST /answer/`. No tocar `decorator.py` / `runner.py` /
`core/`.
