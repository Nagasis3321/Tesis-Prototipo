# RECOMP / summarization — extractivo query-aware (inferencia sobre top-k)

Motor: `engine.py`. Fachadas: `techniques/recomp.py` (`method_id=recomp`) y
`techniques/summarization.py` (alias, `method_id=summarization`). Ambas
hablan el mismo `RecompEngine`. El catálogo apunta las dos claves a
`RecompTechnique`; `MethodCatalog.build` pisa `method_id` con el id pedido.
Mismos params → **el mismo texto**.

Anclas: `xu2024recomp` (ICLR 2024, OpenReview mlJLVigNHp / arXiv 2310.04408)
y `lewis2020bart` (ACL 2020) como **lo que no se implementa**. Docs:
`tecnica-summarization.md`, `nucleo-reduccion.md` §5–6.

---

## 1. Qué ES

RECOMP extractivo **en inferencia**, sobre los documentos **ya recuperados**
(top-k de S4). No reestructura el índice. No genera tokens nuevos.

1. Parte el top-k en oraciones (`offline.units.SentenceUnit`).
2. Puntúa cada oración contra la pregunta (hoy: `overlap_score` léxico).
3. Elige las útiles hasta `max_tokens` (default **256**).
4. Reconstruye el texto en **orden original** (`rebuild_chunks`).

Es un resumen *para esa pregunta*, no un abstract genérico del PDF.
Familia `summarize`, unidad `sentence`, `extractive=true`, backend
`offline`. Compatible con Groq: la salida sigue siendo texto.

En Xu hay dos compresores. El prototipo implementa **solo el extractivo**.

---

## 2. Qué NO ES

| Cosa | Por qué no es esto |
|------|-------------------|
| **BART abstractivo** (`lewis2020bart`) | Encoder–decoder que *escribe* un párrafo nuevo. Puede fundir “turno web” de un PDF con “turno presencial” de otro e inventar un requisito. **No se carga, no se descarga, no hay rama `backend=library`.** |
| **RAPTOR** (`sarthi2024raptor`) | Árbol de clustering + resúmenes *offline* sobre el índice. Es **S3** (`Chunker` / `IndexWriter`), no un paso S5 sobre el top-k. No implementar acá. |
| **LLMLingua / LongLLMLingua / LLMLingua-2** | Poda de *tokens* del prompt (PPL / encoder de token). RECOMP elige *oraciones enteras* del retrieval. |
| **pruning / EXIT / CPC** | Misma unidad oración, otra familia (`prune`) y otro criterio (ratio / vecinas / coseno BoW). RECOMP presupuesta **tokens**, no `keep_ratio`. |
| **rerank** | Reordena *chunks*. RECOMP no reordena candidatos: resume su texto. |

No confundir `lewis2020bart` con `lewis2020retrieval` (RAG). BART es el
modelo de generación; RECOMP es el método RAG+compresión.

---

## 3. Extractivo vs abstractivo (decisión ElMisio)

| | Extractivo (este motor) | Abstractivo (BART / LLM) |
|--|-------------------------|---------------------------|
| Operación | Copia oraciones literales | Genera texto nuevo |
| Plazos, aranceles, requisitos DNI | Quedan como en el PDF | Pueden suavizarse o cruzarse entre trámites |
| Compresión | Acotada al presupuesto | Más agresiva |
| Faithfulness en cláusulas legales | Alta | Baja |

ElMisio atiende trámites institucionales (RENAPER, rentas, sedes). Un
horario “de 8 a 14” o un arancel mal parafraseado es un error de producto,
no un matiz estilístico. Por eso el default es **extractivo**. Wang EMNLP
2024 recomienda RECOMP en RAG *si se puede*; se puede, sin BART.

El id de catálogo `summarization` **no es ambiguo**: es este extractivo,
alias de `recomp`. No hay segundo motor abstractivo “por si acaso”.

---

## 4. GAP

Xu entrena un **encoder in-domain** que puntúa utilidad de cada oración
para la query. El prototipo **no** tiene ese encoder (ni sentence-transformers
extra, ni pesos HF, ni Docker).

Sustituto: `overlap_score` (cobertura de tokens de la query en la oración,
sin stopwords, con fold unicode). Es léxico. Falla en paráfrasis
(“documento nacional” vs “DNI”) y en preguntas que no comparten palabras
con el PDF.

Eso no autoriza a “activar BART para compensar”. El abstractivo empeora
el riesgo de plazos/aranceles. El GAP se declara; no se tapa con generación.

---

## 5. Selective augmentation

Xu puede devolver **cadena vacía** si el retrieval no aporta (*selective
augmentation*): no prependear ruido al LLM.

**Regla del prototipo:** resumen vacío **solo** si `score=0` en **todas**
las oraciones. No hay umbral `score < ε` con ε>0. Un umbral más estricto
dejaría en blanco el fixture DNI de `test_s5_techniques` (la query
comparte “DNI”, “horario”, “RENAPER” con el chunk útil: overlap > 0).

- Fixture DNI + pregunta de inscripción/horario → **nunca vacío**.
- Query sin ninguna palabra en común con el top-k → vacío + warning
  `selective augmentation` + `extras.selective_augmentation=true`.
- Input sin oraciones (texto vacío) → vacío, pero **no** es selective
  augmentation: no hubo qué puntuar.

Si alguna oración tiene score>0, se empaquetan solo esas (no se rellena
el presupuesto con oraciones ajenas de score 0). La primera útil entra
aunque ella sola exceda `max_tokens`: no devolvemos vacío por un tope
chico cuando hay overlap.

---

## 6. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto interno | `RecompEngine.apply(TechniqueInput) → TechniqueOutput` |
| `requires_query` | `true` |
| `default_params` | `{max_tokens: 256}` |
| `s5_family` | `summarize` |
| `s5_unit` | `sentence` |
| `s5_extractive` | `true` |
| `s5_backend` | `offline` |
| `s5_method` | `recomp` o `summarization` según el id del input |

**Entrada.** Chunks del top-k + pregunta. Params: `max_tokens`.

**Salida.** Chunks clonados con las oraciones elegidas, en orden original
dentro de cada chunk y entre chunks. Metadata `s5_*`. Warnings con tope
o con selective augmentation.

**Extras:** `tokens_in`, `tokens_out` (lo pone `stamped`), `max_tokens`,
`mode=extractive`, `scorer=overlap_lexical`, `sentences_in`,
`sentences_out`, `selective_augmentation`.

No se mutan los `Chunk` de entrada. No hay Docker ni pesos.

---

## 7. Cómo se encadena

RECOMP/summarization es un paso S5 sobre el texto del retrieval. Si
**antes** corre rerank (C-RS, C-RST), el resumen solo ve PDFs ya
filtrados: menos fusión cruzada entre trámites. Si pruning corre antes
(C-PS), trabaja sobre texto agujereado: peor; el diseño lo evita.

Truncate **después** de 256 tok (C-ST, C-RST) casi nunca recorta: el cap
de 1 200 caracteres es más holgado. RAPTOR no se “simula” encadenando
este paso: el árbol es otro estadio.
