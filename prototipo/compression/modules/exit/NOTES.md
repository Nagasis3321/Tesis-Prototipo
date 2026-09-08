# EXIT — keep/drop con ventana de vecinas (memoria TFC)

Técnica del catálogo S5: `exit`. Motor: `ExitEngine`. Fachada:
`prototipo.compression.techniques.exit.ExitTechnique`. Ancla:
[`hwang2025exit`](https://aclanthology.org/2025.findings-acl.253/)
(Findings ACL 2025). Habla el lenguaje de `contract.py`
(`TechniqueInput` → `TechniqueOutput`, sellos `s5_*`).

Salida: oraciones originales concatenadas (texto plano). Compatible con
Groq: no pide atención white-box ni logits del LLM de generación.

---

## 1. Qué ES (vs pruning genérico)

Compresión **extractiva de oraciones**, query-aware, plug-and-play sobre
el contexto RAG. La decisión keep/drop **no mira la oración aislada**:
mira una **ventana de vecinas** (contexto local) y puntúa el overlap de
esa ventana con la consulta.

Eso es lo que la distingue de `pruning` (Selective Context / overlap
sobre *una* oración) y de `cpc` (coseno BoW oración–query, también
aislada). Mismo presupuesto `keep_ratio`, misma unidad `sentence`, misma
familia `prune`. Cambia **qué se puntúa**.

En el paper, un clasificador keep/drop lee la oración *con* sus
vecinas. Aquí el default offline replica esa idea: `score =
overlap_score(query, ventana)`. Sin Docker, sin pesos HF, sin atención.

Familia: `prune`. Unidad: `sentence`. Extractivo: `true`.
`keep_ratio` default `0.5`. `window` default `1` (una vecina a cada
lado). `window=0` colapsa al scoring aislado (no es el default).

---

## 2. Qué NO ES

- **No** es AttnComp (`luo2025attncomp`, Findings EMNLP 2025). AttnComp
  es white-box: usa mapas de atención del LLM. Este TFC no toca
  atención; Groq solo ve texto. EXIT no lee hidden states.
- **No** es LLMLingua / LLMLingua-2 (`jiang2023llmlingua`,
  `pan2024llmlingua2`): aquellos podan o clasifican a **nivel token**.
  EXIT opera a **nivel oración** y no reescribe.
- **No** es CompAct (`yoon2024compact`): no itera un LM local ni
  sintetiza. Solo keep/drop extractivo.
- **No** es RECOMP abstractivo: no parafrasea. El texto que sobrevive es
  substring de las oraciones de entrada.

---

## 3. GAP respecto del paper

El paper entrena un clasificador keep/drop context-aware. **Este
prototipo no carga ese clasificador.** El score offline es overlap
léxico de la **ventana** con la query (`offline.text.overlap_score`).
Es una aproximación defendible para trámites (léxico estable: DNI,
RENAPER, horario) y honestamente documentada: no es el modelo de Hwang
et al., es la *política* keep/drop + vecinas.

`backend=library` no está implementado en este motor. No hay rama
transformers.

---

## 4. Por qué la ventana importa en ElMisio

En PDFs de trámites abundan **cláusulas legales cortas** que no
nombran el trámite:

> El horario de atención de RENAPER es de 8 a 14. **Salvo que** el
> feriado lo suspenda.

“Salvo que el feriado lo suspenda.” aislada no solapa con “¿horario de
RENAPER?”. Un pruner de oración suelta la tira. Con `window=1` la
vecina izquierda *sí* nombra horario/RENAPER: la cláusula se queda.

Esa dependencia anafórica es el **argumento de tesis** de EXIT frente a
pruning/CPC: en normativa municipal/provincial la excepción vive en la
oración de al lado. Tirarla cambia el acto administrativo (el horario
deja de tener salvedad). La ventana no es un hiperparámetro cosmético;
es la hipótesis de que el contexto local preserva fe legal.

---

## 5. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto público | `TechniqueModule.compress(chunks, params, query) -> list[Chunk]` |
| Puerto interno | `ExitEngine.apply(TechniqueInput) -> TechniqueOutput` |
| `requires_query` | `true` |
| `default_params` | `{keep_ratio: 0.5, window: 1}` |
| Familia `s5_family` | `prune` |
| Unidad `s5_unit` | `sentence` |
| `s5_extractive` | `true` |
| `s5_backend` | `offline` |
| `s5_method` | `exit` |

**Entrada.** Chunks de S4 + query. Split de oraciones:
`offline.units.sentences_from_chunks` (no reinventar el corte).

**Salida.** Subconjunto extractivo de esas oraciones, orden original
dentro de cada chunk. Texto plano listo para el prompt (Groq). Una sola
oración de entrada no crashea: `min_keep=1`. Lista vacía → lista vacía.

**Params**

- `keep_ratio` (float, default 0.5): fracción de tokens de oración a
  conservar (`keep_sentences_by_ratio`).
- `window` (int, default 1): vecinas a cada lado al puntuar. `0` =
  oración sola (útil para contrastar vs pruning; no es el default del TFC).

**Extras** (más los sellos de `stamped`): `tokens_in`, `keep_ratio`,
`window`, `sentences_in`, `sentences_out`, `scorer=overlap_window`.

Inmutabilidad: no muta los `Chunk` de entrada; `rebuild_chunks` clona.

---

## 6. Vs pruning y vs CPC

| | EXIT | pruning | CPC |
|--|------|---------|-----|
| Ancla | `hwang2025exit` | Selective Context / overlap | `liskavets2024cpc` |
| Qué se puntúa | ventana (oración + vecinas) | la oración sola | la oración sola |
| Scorer offline | `overlap_score` | `overlap_score` | `bow_cosine` |
| Unidad / familia | sentence / prune | sentence / prune | sentence / prune |
| Extractivo | sí | sí | sí |

Misma tijera (`keep_ratio` + `SentenceUnit`). Distinta evidencia para
decidir. Por eso un compare `pruning` vs `exit` vs `identity` mide si
las cláusulas cortas sobreviven, no solo el ratio.

---

## 7. Cómo se encadena

EXIT no deja estado que otra técnica deba leer. Puede ir sola o después
de `rerank` (menos chunks, misma ventana intra-chunk). Encadenar con
`llmlingua2` después es coarse (oraciones) → fine (tokens); no es el
paper. No mezclar con AttnComp: no hay atención en este pipeline.

No hay YAML propio obligatorio. Si se suma una secuencia, es un
archivo nuevo en `compression/sequences/`, no una clase nueva.
