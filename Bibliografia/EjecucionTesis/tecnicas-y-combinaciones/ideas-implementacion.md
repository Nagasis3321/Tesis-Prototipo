# Ideas de implementación (orden práctico)

Tres palancas, en este orden. **No hay código acá** ni parches a `prototipo/`:
es la cola de trabajo para que las combinaciones dejen de ser cableado vacío.

Hoy todas las técnicas del catálogo son `StubTechnique`: el compare corre, las
fichas se arman, y el contexto es el mismo en las tres ramas. Medir tokens o
Likert sobre eso no informa el TFC.

---

## 1. Truncate real en el stub `truncate_chars`

**Por qué primero.** Es el baseline de *producto* (1200 caracteres, mezclado
hoy en el prompt de ElMisio). Sin un corte verdadero, `identity` y
`truncate_chars` son la misma rama con distinto `technique_id`. Toda hipótesis
de [combinaciones-candidatas.md](combinaciones-candidatas.md) que dice “menos
tokens que identity” queda en el aire.

**Qué hay.** `TruncateTechnique` declara `max_chars: 1200` y `requires_query:
false`, pero `compress` no corta: hereda el passthrough de `StubTechnique`.

**Qué significa “real”.** En `compress`, concatenar (o recorrer) chunks y
devolver texto/chunks que no superen `params["max_chars"]`. Sigue sin hacer
falta un modelo. El decorator ya escribe `ReducedContext`; no inventar otro
DTO. Avisar con warning si se cortó a mitad de un chunk.

**Criterio de listo.** Un test: mismos candidatos largos →
`identity` conserva el texto; `truncate_chars` con `max_chars=1200` no.
`generate_labeled_contexts(["identity", "truncate_chars", "pruning"])` ya
muestra dos contextos distintos (pruning seguirá igual al identity hasta el
punto 3 o un pruning real).

**No es C6.** Seguirás pasando `candidates` a mano. Da igual: el baseline
tiene que cortar *ese* texto, venga de juguete o de FAISS.

---

## 2. Retrieve ElMisio una vez, después fork S5 (esto es C6)

**Por qué segundo.** El glosario lo dice claro: el compare **no replica
retrieval**. Hoy comparás compresores sobre fragmentos que alguien pegó en el
JSON, no sobre lo que ElMisio recuperaría para “¿cuándo inscribo el DNI?”.

C6 **no** es encadenar tres técnicas en un YAML. C6 es:

```
pregunta  →  S4 elmisio_hybrid (1 vez)  →  CandidateSet
                                            /        |        \
                                         S5 A      S5 B      S5 C
                                      identity  truncate  llmlingua2 / YAML
                                            \        |        /
                                              S6 × 3  →  ficha ciega
```

El adapter ya existe: `ElMisioHybridRetriever` (`adapters/elmisio/retriever.py`)
envuelve BM25+FAISS + merge de historial, `final_k` ~7. **No está enganchado**
al flujo `generate_labeled_contexts` / `POST /experiment/compare`.

**Qué falta (diseño, sin código acá).**

1. Un único `retrieve(query, k)` antes del `ThreadPoolExecutor` de generation.
2. El mismo `CandidateSet` se **copia** por rama (el generador ya copia chunks
   para no compartir estado mutable).
3. No llamar a FAISS adentro de cada técnica. Si cada rama recuperara, C6
   dejaría de ser comparable (índice caliente, empates, costo ×3).
4. `candidates` en el HTTP queda opcional: si viene, es override de laboratorio;
   si no, S4 ElMisio.

Hasta que esto exista, las combinaciones 1–8 se pueden *cablear* y testear con
listas chicas, pero no se pueden vender como “experimento ElMisio”.

**Relación con cadenas.** Una rama puede ser `rerank_then_truncate`: el rerank
reordena el *mismo* set que recibió identity. Eso está bien. Lo que no está
bien es que `rerank` vuelva a buscar en la KB.

**Criterio de listo.** Misma pregunta dos veces, tres ramas, un solo hit de
retrieval por corrida; los tres `LabeledContext` parten de los mismos `chunk.id`.
Documentar hash/fecha de los 8 PDFs (C4) es independiente: versionar la KB no
reemplaza este fork.

---

## 3. LLMLingua-2: el adapter ya está esbozado

**Por qué tercero.** Es la familia C7 del diagrama (nodo CMP), `requires_query:
true`, target 400 tokens. El trabajo sucio de I/O ya está en
`prototipo/adapters/llmlingua/reducer.py`:

- no importa `llmlingua` desde `core/`;
- `PromptCompressor().compress_prompt(context, question, target_token=B)`;
- sale `ReducedContext(kind=TEXT, tokens_in, tokens_out, ratio, latency_ms)`;
- si la lib no está instalada, `ImportError` apuntando a
  `docs/receta-adopcion-biblioteca.md`.

**El hueco.** El compare no usa ese adapter. Usa
`compression/techniques/llmlingua2.py` → `StubTechnique`. Mismo `method_id`,
dos enchufes. Por eso `["identity", "truncate_chars", "llmlingua2"]` no mide
LLMLingua-2.

**Qué falta (diseño).**

1. Entorno de *experimentos* con `pip install llmlingua` (no el venv de
   producto).
2. Que el `compress` del catálogo delegue en `LLMLingua2Reducer.reduce` (o
   que el registry y el catálogo construyan la misma pieza).
3. Traducir `ReducedContext.TEXT` de vuelta a `list[Chunk]` si el decorator
   de secuencias espera chunks (hoy `apply_result` escribe un `CandidateSet`
   de chunks). Decidir un contrato: o el decorator acepta texto, o el adapter
   envuelve el comprimido en un chunk único. Sin esa costura, la cadena
   `rerank_then_llmlingua2` no puede existir de verdad.
4. Recién entonces el YAML de secuencia (combinación 6) y el compare canónico
   (combinación 1) dejan de ser teatro.

**No hace falta** reescribir S6: el `PromptBuilder` ya concatena
`UserMessage` + `ReducedContext`. Tampoco montar esto en `/answer/`.

**Criterio de listo.** Con la lib instalada, `llmlingua2` produce
`tokens_out` ≠ `tokens_in` y un warning vacío de stub. Sin la lib, el error
es explícito (no un passthrough silencioso). Un compare 1 vs 3 muestra tres
textos distintos *después* del punto 1 (truncate real).

---

## Qué no entra en este orden

| Tentación | Por qué más tarde |
|-----------|-------------------|
| Implementar `summarization` / `pruning` / `rerank` de verdad | Sin (1) no hay baseline; sin (2) no hay ElMisio; (3) es la lib ya esbozada |
| xRAG / ICAE | Puerto `EMBEDDINGS`; Groq rechaza. Descarte C3, no sprint |
| LongRAG | Es S3/S4 + rama `identity`, no un compressor. Después de C6 |
| YAML de pipeline `experiments/configs/rerank_then_llmlingua2.example.yaml` | Útil cuando el `Pipeline` use `elmisio_hybrid` + reducer real; no desbloquea el compare |
| Cuatro ramas en paralelo | El tope 3 es a propósito (ficha ciega). Anidar en YAML |
| Tocar `Cambios/`, `seguimiento`, producto | Fuera de alcance de esta carpeta |

## Secuencia de verificación (cuando alguien codee)

1. Truncate real → test local, candidatos de juguete, 2 ramas distintas.
2. S4 una vez → mismos `chunk.id` en las 3 ramas; candidates HTTP opcionales.
3. Stub `llmlingua2` → adapter; compare (1) y cadena (6) con lib instalada.

Hasta (1), las combinaciones solo prueban el Decorator. Hasta (2), no son
experimento ElMisio. Hasta (3), C7 es un id en un YAML.
