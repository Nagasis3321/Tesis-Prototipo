# CompAct — `yoon2024compact` (memoria TFC)

Técnica del catálogo S5: `compact`. Motor: `CompactEngine`. Fachada:
`prototipo.compression.techniques.compact.CompactTechnique`. Habla el
lenguaje de `contract.py` (`TechniqueInput` → `TechniqueOutput`, sellos
`s5_*`). Anclas: `yoon2024compact` (EMNLP 2024, Yoon et al.) y
`repo_compact` (dmis-lab/CompAct).

---

## 1. Qué ES

Compresión **activa** y **query-aware** de documentos ya recuperados
(RAG): el contexto se va acortando **mientras** el presupuesto de tokens
siga excedido. Contrasta con un *shot* de RECOMP (`xu2024recomp`):
RECOMP rankea oraciones y elige un subconjunto de una pasada; CompAct
**itera** —en el paper, un LM compacta segmentos; aquí, se descarta la
oración más débil y se vuelve a medir.

En el prototipo la unidad es `SentenceUnit` (`offline/units.py`). En cada
vuelta se elimina la de menor overlap léxico con la pregunta
(`overlap_score`). Al rebuild, `rebuild_chunks` reordena por `order`:
el texto que sobrevive conserva el orden original. Sigue siendo **texto**
que Groq puede leer.

Familia de catálogo: `compact`. Unidad: `sentence`. Extractivo: `true`.
`max_tokens` default **400**.

---

## 2. Qué NO ES

No es xRAG (`cheng2024xrag`) ni ICAE (`ge2024icae`): aquellos sustituyen
el contexto por embeddings / memory slots. CompAct **no** cambia la
representación; la salida es string para un LLM caja negra.

No es `truncate_chars`: no corta a ciegas por caracteres ni ignora la
query. No es pruning por `keep_ratio` (Selective Context / EXIT / CPC):
el criterio de parada es un **presupuesto de tokens**, no una fracción
fija de oraciones.

No es RECOMP de un shot ni resumen BART. No es LLMLingua (poda de
tokens por perplejidad).

---

## 3. GAP vs Yoon et al. 2024

El paper (y `repo_compact`) usa un LM que **reescribe / compacta**
segmentos de evidencia de forma iterativa, condicionada a la pregunta y
al presupuesto. El prototipo **no** descarga ese LM ni SmolLM2.

Adaptación honesta: *drop extractivo iterativo* de la `SentenceUnit` más
débil hasta `max_tokens` (o hasta quedar una oración). No hay
parafraseo. El parámetro `local_lm` (default
`HuggingFaceTB/SmolLM2-360M-Instruct`) **solo documenta** un
`backend=library` futuro; el default `backend=offline` no instancia
transformers ni baja pesos. El warning lo dice en cada `apply`.

---

## 4. Por qué esta adaptación en ElMisio

El chatbot de trámites manda **texto** a Groq (caja negra, sin hidden
states). Una representación compacta tipo xRAG no entra por la API.
Reescribir con un LM local (el CompAct del paper) exigiría pesos,
GPU/CPU y una imagen distinta: fuera del default offline y de “NO
Docker / no bajar SmolLM2”.

En PDFs de DNI, sedes y horarios, **borrar oraciones irrelevantes** y
dejar substrings del original es la vía que se puede defender en S7
(faithfulness): no se inventa un requisito. El extractivo iterativo es
la adaptación honesta, no un CompAct “completo”.

---

## 5. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto público | `TechniqueModule.compress(chunks, params, query) -> list[Chunk]` |
| Puerto interno | `CompactEngine.apply(TechniqueInput) -> TechniqueOutput` |
| `requires_query` | `true` |
| `max_tokens` | `400` |
| `local_lm` | documentado; **no se carga** |
| `backend` | `offline` (default). `library` queda reservado |
| Familia `s5_family` | `compact` |
| Unidad `s5_unit` | `sentence` |
| `s5_extractive` | `true` |
| `s5_backend` | siempre `offline` en este motor |
| `s5_method` | `compact` |

**Entrada.** Chunks de S4 + query. Params: `max_tokens`, `local_lm`
(reservado), `backend`.

**Salida.** Clones con las oraciones sobrevivientes, en orden original.
Warning fijo: no se cargó el LM local. Si alguien pide `backend=library`,
un segundo warning aclara que no se bajó ningún peso.

**Extras** (más los de `stamped`): `tokens_in`, `max_tokens`, `local_lm`,
`mode=extractive_iterative`, `scorer=overlap_lexical`,
`paper=yoon2024compact`, `sentences_in`, `sentences_out`, `dropped`.

Inmutabilidad: no se mutan los `Chunk` de entrada.

---

## 6. Cómo se encadena

CompAct es una rama o un paso YAML, no un prerrequisito. Encadenar
`compact` + `truncate_chars` tiene sentido si el presupuesto de tokens
aún deja un texto largo en caracteres. No encadenar dos CompAct: el
segundo no tiene un LM que “siga compactando”; solo volvería a dropear
oraciones.

No confundir con LongLLMLingua (coarse-to-fine de documentos + tokens)
ni con RECOMP en la misma cadena salvo que el YAML lo pida a propósito:
RECOMP elige un shot; CompAct itera por presupuesto.

---

## Diseño del motor (offline)

1. Partir chunks en `SentenceUnit` con `sentences_from_chunks` y
   `overlap_score` (query-aware).
2. Mientras haya más de una oración y la suma de tokens > `max_tokens`,
   dropear `min(score, -order)`.
3. `rebuild_chunks` conserva el orden original.
4. Sellar familia `compact`, unidad `sentence`, extractivo, backend
   offline.
5. Advertir siempre que el LM local no se cargó. Nunca importar
   `transformers`.
