# CPC — Context-aware Prompt Compression (memoria TFC)

Técnica del catálogo S5: `cpc`. Motor: `CpcEngine`. Fachada:
`prototipo.compression.techniques.cpc.CpcTechnique`. Habla el
lenguaje de `contract.py` (`TechniqueInput` → `TechniqueOutput`, sellos
`s5_*`).

**Ancla:** `liskavets2024cpc` en `catalogo.yaml` (preprint
[arXiv:2409.01227](https://arxiv.org/abs/2409.01227); venue AAAI 2025).
El anteproyecto cita `liskavets2025cpc` en el `.bib`; esa key **no** está
en el catálogo de ejecución. En el prototipo la cita canónica es
`liskavets2024cpc`. Mismo paper, distinto año de etiqueta (arXiv 2024 vs
actas 2025).

---

## 1. Qué ES

**Sentence ranking para comprimir contexto.** Parte los chunks de S4 en
oraciones, puntúa cada una contra la pregunta y conserva un presupuesto
`keep_ratio` (fracción de tokens). Las oraciones que quedan se pegan **en
el orden original** (no se reordenan por score). Extractivo: el texto
sobreviviente es subcadena del original.

En el paper, el score es un encoder contrastivo *context-aware* (embedding
denso oración–query). En el prototipo el default es **coseno de bolsa de
palabras** (`bow_cosine` en `offline/text.py`): misma forma
(puntuar → recortar → reconstruir), otro scorer.

Familia de catálogo: `prune`. Unidad: `sentence`. Extractivo: `true`.
`requires_query`: `true`. Default `keep_ratio=0.5`.

---

## 2. Qué NO ES

- **No es rerank.** `rerank` (`nogueira2019passage`) opera a **chunk**
  entero: elige `top_n` documentos y no recorta texto interno. CPC recorre
  **oraciones** dentro de cada chunk. Un cross-encoder de pasajes no es
  CPC.
- **No es Selective Context / pruning.** `pruning` (`li2023selective` en
  aproximación query-aware) usa `overlap_score`: cobertura de términos de
  la query (`|Q ∩ T| / |Q|`). CPC usa **coseno BoW** (vectores de
  conteos). Misma familia `prune`, misma unidad `sentence`, **scorer
  distinto**. Eso justifica **dos ids**.
- **No es EXIT.** EXIT (`hwang2025exit`) hace keep/drop con **ventana de
  vecinas**. CPC puntúa la oración sola contra la query.
- **No es RECOMP / summarization.** No resume ni parafrasea.
- **No es LLMLingua.** No poda tokens por PPL.

---

## 3. GAP (paper vs prototipo)

El paper usa **embeddings densos** (encoder contrastivo). El prototipo
**no** acopla MiniLM ni `sentence-transformers` al hot path de S5:
MiniLM ya vive en S4 ElMisio (retrieve). El default offline es BoW para
no duplicar el embedder ni exigir Docker / pesos extra.

Eso es una aproximación léxica del ranking semántico del paper, no una
réplica. El extras siempre declara `scorer=bow_cosine` para no fingir
un encoder.

**Futuro `backend=library`:** podría reusar el embedder de S4 (mismo
MiniLM del retrieve) y puntuar oración–query por coseno denso **sin
copiar** código de retrieval. No está implementado. No hay rama library
en este motor.

---

## 4. Por qué dos ids (CPC ≠ pruning) y ElMisio

El anteproyecto habla de *semantic pruning*: retener unidades con
similitud a la consulta. CPC es la realización más cercana a esa
descripción (ranking por similitud). `pruning` quedó anclado a Selective
Context / overlap de cobertura.

| | `pruning` | `cpc` |
|---|-----------|--------|
| Ancla | `li2023selective` (aprox. query-aware) | `liskavets2024cpc` |
| Scorer | `overlap_lexical` | `bow_cosine` |
| Señal | cobertura de query terms | coseno de conteos |
| Unidad / familia | oración / `prune` | oración / `prune` |
| Orden de salida | original | original |

Si se fusionaran en un solo id, el compare no podría aislar *cobertura
léxica* vs *similitud de bolsa de palabras* (y, más adelante, vs coseno
denso). El valor de tener **dos ids** es experimental, no cosmética.

En ElMisio: los 5–7 chunks de trámites se acortan **antes** de Groq
conservando oraciones cercanas a “¿cuándo inscribo el DNI?”. Riesgo S7:
un score BoW puede preferir repeticiones de “DNI” y tirar el horario si
la query no comparte esos tokens.

---

## 5. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto público | `TechniqueModule.compress(chunks, params, query)` |
| Puerto interno | `CpcEngine.apply(TechniqueInput) → TechniqueOutput` |
| `requires_query` | `true` |
| `default_params` | `{keep_ratio: 0.5}` |
| Familia `s5_family` | `prune` |
| Unidad `s5_unit` | `sentence` |
| `s5_extractive` | `true` |
| `s5_backend` | `offline` |
| `s5_method` | `cpc` |
| Cita | `liskavets2024cpc` (no `liskavets2025cpc`) |

**Entrada.** Chunks del `CandidateSet` (S4) + pregunta. `keep_ratio` en
`[0, 1]` (el motor lo recorta).

**Salida.** Chunks clonados con las oraciones conservadas, en orden
original, unidos por espacio. Chunks que quedan vacíos se omiten.
Metadata `s5_*` sellada. Sin warning de stub.

**Extras** (además de los que pone `stamped`):

- `tokens_in` / `tokens_out` (`count_tokens` ~4 chars);
- `keep_ratio`;
- `sentences_in` / `sentences_out`;
- `scorer` = `bow_cosine`;
- `citation` = `liskavets2024cpc`.

Inmutabilidad: no muta los `Chunk` de entrada (`rebuild_chunks` clona).

Split y presupuesto: `offline/units.py` (`sentences_from_chunks`,
`keep_sentences_by_ratio`, `rebuild_chunks`). No hay MiniLM en este
módulo.

---

## 6. Cómo se encadena

Misma forma que `pruning`: paso extractivo de oraciones. Encaja **después**
de `rerank` (tirar chunks enteros, luego puntuar oraciones) y **antes**
de un presupuesto duro (`truncate_chars`) si hace falta techo de
caracteres.

No encadenar CPC + pruning sobre el mismo texto “porque son familia
prune”: el segundo vuelve a partir y rescorea con **otra** métrica; el
compare pierde la lectura de cada id.

CPC no depende de un sello `s5_*` previo. El último paso de la cadena
pisa familia/método.

---

## Diseño del motor

1. `sentences_from_chunks(..., bow_cosine)` — una `SentenceUnit` por
   oración, `order` estable.
2. `keep_sentences_by_ratio(items, keep_ratio)` — ranking por score
   (desempate: orden original); presupuesto en tokens.
3. `rebuild_chunks` — reconstruye por `chunk_index` y `order` (no por
   ranking).
4. `stamped(...)` con familia `prune`, unidad `sentence`, extractivo,
   backend offline.

No hay `backend=library` hoy. No hay pesos, Docker ni Groq.
