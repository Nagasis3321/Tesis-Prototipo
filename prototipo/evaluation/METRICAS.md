# Glosario canónico de métricas (TFC ElMisio / prototipo)

**Este archivo es la fuente de significado.** Si un número aparece en `campaign_latest.json`, en el CSV del laboratorio o en `/v1/compare`, el concepto que se escribe en el capítulo de resultados es el de acá. No se reinterpreta el campo por analogía con papers, RAGAS, ARES, el dashboard de Groq ni el `tokens_out` de otra superficie.

- Schema de ficha por técnica: `tesis.technique_eval.v1`
- Código: `prototipo/evaluation/technique_eval.py`, `campaign_s5/metrics.py`, `cost_model.py`
- Tokenizer de volúmenes S5: `approx_tokens` = `max(1, len(texto) // 4)` si el texto no es vacío; **no** es tiktoken, **no** es el contador de Groq/Anthropic.

Prefijo `mean_*` en agregados de campaña: **media aritmética** de esa métrica sobre los ítems pregunta×política. No es mediana, no es suma, no es porcentaje salvo que el campo ya sea una proporción 0–1.

---

## Cómo citar (evitar lecturas cruzadas)

Escribí el **nombre del campo** y la **superficie**:

- «`digit_recall` de la campaña S5 (media por política)» — correcto.
- «recall de dígitos del modelo» — incorrecto: no evalúa la respuesta del LLM.
- «`tokens_out`» sin decir si es campaña o laboratorio — **ambiguo**; ver [Homónimos](#homónimos-el-mismo-nombre-no-es-el-mismo-concepto).

---

## Reloj: qué es t=0

`t=0` es el instante en que el **cliente/participante envió la pregunta** (`time.perf_counter()` al recibir el request).

No es el arranque de la campaña masiva, ni el momento en que el hilo de una técnica empieza a comprimir, ni el timestamp `at` del laboratorio.

```
t=0 ── retrieve_ms (S4, compartido) ── reduce_ms (S5, aislado) ── llm_ms (S6) ── respuesta
       └──────── reduce_done_from_t0_ms ────────┘
       └──────── llm_send_from_t0_ms ────────────┘
       └──────── answer_from_t0_ms ─────────────────────────────────────────────┘
```

S4 es **el mismo** para todas las técnicas de esa pregunta. Lo que cambia por técnica es `reduce_ms` y `llm_ms`. En campaña el timeline se **reconstruye** (`retrieve + reduce + llm`); en `/v1/compare` `answer_from_t0_ms` es tiempo de pared real (`wall_ms`).

---

## 1. Volúmenes de contexto (qué se recibió y qué se recortó)

Estos campos hablan del **texto recuperado y del texto ya comprimido**, no de la respuesta generada por el LLM.

### `tokens_received`

- **Concepto:** tamaño del contexto **antes** de S5 (salida de S4: chunks concatenados).
- **Qué mide:** «cantidad que se recibió» para comprimir.
- **Unidad:** tokens aproximados (`len // 4`).
- **No es:** tokens del prompt empaquetado (plantilla + pregunta + contexto); no es `retrieved` (eso es **cantidad de fragmentos**, no de tokens).

### `tokens_reduced_to`

- **Concepto:** tamaño del contexto **después** de S5.
- **Qué mide:** tokens que quedan para armar el prompt.
- **En campaña** coincide con `tokens_out` (ver homónimos).
- **No es:** tokens de la respuesta del modelo; no es `tokens_completion_est`.

### `tokens_cut`

- **Concepto:** cantidad **reducida** = `max(0, tokens_received − tokens_reduced_to)`.
- **Qué mide:** cuántos tokens se sacaron. Cero si no hubo recorte (p. ej. identity).
- **No es:** `reduction` (eso es una **proporción**); no puede ser negativo aunque el compressor agrande el texto.

### `chars_received` / `chars_reduced_to`

- **Concepto:** los mismos dos estados (antes/después de S5) medidos en **caracteres Unicode**, no en tokens.
- **Para qué:** contrastar con el cap de ElMisio (`truncate_chars` a 1200 **chars**, no tokens).
- **No es:** un recuento de palabras ni de tokens.

### `tokens_in` (campaña)

- **Concepto:** alias operativo del contexto de entrada a S5; en la práctica igual a `tokens_received` cuando el `ReducedContext` no trae otro valor.
- **No es:** el `tokens_in` del laboratorio (prompt enviado al LLM). Ver homónimos.

### `tokens_out` (campaña)

- **Concepto:** tokens del **contexto comprimido** (salida S5).
- **No es:** el `tokens_out` del laboratorio (completion del LLM). **Nunca** uses un CSV de lab como si este campo fuera «tokens del contexto reducido».

### `tokens_prompt`

- **Concepto:** tokens con los que se **estima el costo de entrada** del turno.
- **En campaña:** se toma igual a `tokens_reduced_to` (contexto reducido, **sin** plantilla de sistema).
- **En compare live:** el LLM informa el prompt real empaquetado (puede ser mayor).
- **No es:** tokens de la pregunta sola.

### `tokens_completion_est`

- **Concepto:** tokens de **salida del LLM** usados para el costo.
- **Campaña:** constante `180` (`DEFAULT_COMPLETION_TOKENS`). No se llamó al modelo.
- **Compare live:** `tokens_out` real del proveedor, si lo informa.
- **No es:** `tokens_reduced_to`. Completar «Tokens out» en una tabla de **calidad S5** es `tokens_reduced_to` / `tokens_out` de campaña, no este campo.

### `ratio`

- **Concepto:** `tokens_out / tokens_in` (fracción que **queda**).
- **No es:** `reduction`. Reducción alta ⇒ ratio bajo. No los intercambies en el texto.

### `retrieved`

- **Concepto:** número de **fragmentos/chunks** que devolvió S4.
- **No es:** tokens. Un retrieve de 7 páginas largas puede tener `retrieved=7` y `tokens_received≈2000`.

---

## 2. Calidad extractiva del contexto reducido (no es calidad de la respuesta)

Estas métricas comparan el **texto comprimido** contra la pregunta y contra el original. **No leen la respuesta del LLM.** No sustituyen Likert, ARES ni RAGAS.

Todas (salvo indicación) están en **\[0, 1\]**. 1 = conserva todo lo que la fórmula cuenta; 0 = no conserva nada.

### `query_coverage` (cobertura de la pregunta)

- **Concepto:** fracción de términos de contenido de la **pregunta** que aparecen en el contexto comprimido.
- **Fórmula:** `|Q ∩ T| / |Q|` tras tokenizar y sacar stopwords del castellano (`STOPWORDS` en `offline/text.py`).
- **Qué permite escribir:** «el contexto reducido sigue mencionando las palabras de la consulta».
- **No es:** relevancia semántica; no es *answer relevancy* de RAGAS; no cuenta sinónimos («DNI» vs «documento nacional»).

### `fact_recall` (Hechos)

- **Concepto:** de las keywords `must_keep` de esa pregunta **que sí estaban en el original**, qué fracción **sobrevive** en el comprimido.
- **Fórmula:** hits / |must_keep presentes en original|. Match por texto plegado (minúsculas, sin tildes fuertes) o por todos los tokens del keyword.
- **`None`:** ninguna keyword de `must_keep` estaba en el original. **No se escribe como 0.** En medias, `None` se excluye.
- **Qué permite escribir:** supervivencia de hechos de trámite **anotados** (RENAPER, un horario, un arancel), no «verdad del mundo».
- **No es:** *faithfulness* de RAGAS; no evalúa si el LLM alucina; no cuenta hechos que no estén en `must_keep`.

### `digit_recall` (Dígitos)

- **Concepto:** recall del **conjunto** de tokens que son solo dígitos (`8`, `14`, `3500`, `0800`) del original vs el comprimido.
- **Fórmula:** `|D_orig ∩ D_comp| / |D_orig|`. Si el original no tiene dígitos, el valor es **1.0 por vacuidad**.
- **Qué permite escribir:** si se perdieron horarios, aranceles, teléfonos, años.
- **No es:** `fact_recall`; un texto puede conservar «RENAPER» y tirar el `14`. No distingue `8` de un DNI. **No interpretes 1.0 como “había números y se conservaron”** si el original no tenía dígitos.

### `validity` (Validez)

- **Concepto:** indicador **compuesto** de que el contexto reducido sigue cubriendo la pregunta y los hechos anotados.
- **Fórmula:** `(query_coverage + fact_recall) / 2`. Si `fact_recall` es `None`, **validez = solo `query_coverage`**.
- **Qué permite escribir:** ranking de políticas en la campaña S5 (columna «Validez»).
- **No es:** validez jurídica; no es Likert; no es *accuracy* contra una respuesta gold; no es `reduction`. Una validez alta con reducción 0 (identity) no prueba que «comprimir funcione».

### `reduction` (Reducción)

- **Concepto:** fracción de tokens de contexto **eliminada** por S5.
- **Fórmula:** `1 − tokens_out / tokens_in`. Si `tokens_in = 0`, vale 0. Puede ser **negativa** si el compressor agranda el texto; `tokens_cut` en ese caso sigue en 0.
- **Qué permite escribir:** «esta política recorta el X % del contexto recibido».
- **No es:** `tokens_cut` (eso es un entero); no es ahorro en USD; no es calidad. Truncate puede tener reducción ~0.86 y validez/dígitos bajos: **reducir mucho no implica una buena política ciudadana**.

---

## 3. Velocidad y costo procesacional de S5

### `reduce_ms`

- **Concepto:** duración **aislada** de aplicar **esa** técnica (o cadena YAML) sobre los mismos candidatos.
- **Unidad:** milisegundos enteros.
- **Qué mide:** costo procesacional de comprimir (CPU del motor offline). Es el «precio en tiempo» de S5, no el precio en USD.
- **No es:** `answer_from_t0_ms`; no incluye S4 ni S6. Identity suele ser ~0–2 ms: **no concluyas que “no hizo nada medible” como si no se hubiera corrido**; el timer puede redondear a 0.

### `processing_speed_tok_s`

- **Concepto:** **velocidad de procesamiento de S5** = tokens **recibidos** por segundo de CPU de reducción.
- **Fórmula:** `tokens_received / (reduce_ms / 1000)` si `reduce_ms > 0`; si no, `null` (por debajo de la resolución del reloj).
- **Usa el tamaño de entrada**, no el de salida: dos técnicas que recortan distinto sobre el mismo original son comparables.
- **No es:** tokens de generación del LLM por segundo; no es *throughput* de Groq. Un valor alto = S5 rápido sobre ese input, no «mejor compresión».

---

## 4. Tiempos de espera desde t=0 (aislados por técnica)

Todos en **milisegundos enteros**. «Hasta que…» es inclusivo del tramo nombrado.

| Campo | Concepto (desde t=0) | Tramo aislado | No es |
|-------|----------------------|---------------|-------|
| `retrieve_ms` | espera hasta chunks S4 listos | solo S4 | no es tiempo de FAISS vs léxico por separado; en campaña cacheada puede ser lectura de JSON, no retrieve vivo |
| `reduce_ms` | (duración, no desde t=0) | solo S5 de esa técnica | no se suma dos veces con `reduce_done_from_t0_ms` |
| `reduce_done_from_t0_ms` | espera hasta **contexto reducido** | S4+S5 | en campaña = `retrieve_ms + reduce_ms` (reconstruido), no un reloj de pared de la corrida masiva |
| `llm_send_from_t0_ms` | espera hasta **despachar** el prompt | S4+S5 (el envío es inmediato tras reducir) | no incluye la generación |
| `llm_ms` | duración de S6 | solo el modelo | en campaña es **estimado**; ver `llm_ms_source` |
| `answer_from_t0_ms` | espera hasta **tener la respuesta** de esa técnica | S4+S5+S6 | en campaña = `retrieve_ms + reduce_ms + llm_ms` |
| `latency_ms` (lab/compare) | tiempo de pared del turno de esa técnica | = `wall_ms` ≈ `answer_from_t0_ms` | no existe como campo de campaña; no es solo `llm_ms` |
| `wall_ms` (orquestador) | igual que `answer_from_t0_ms` en compare live | reloj real | no usarlo como sinónimo de `reduce_ms` |

### `llm_timed` / `llm_ms_source` / `llm_called`

- **`llm_called` / `llm_timed`:** `true` solo si hubo llamada real al modelo (compare).
- **`llm_ms_source`:** `estimate` en campaña (`250 + 0.35 × tokens_prompt`); omitido o implícito `measured` en live.
- **Cómo escribir:** «tiempo de respuesta **estimado** (campaña offline)» vs «tiempo de respuesta **medido** (compare)». No mezcles las dos columnas en un mismo cuadro sin etiqueta.

La fórmula del estimado **no es un benchmark de Claude/Groq**. Sirve para comparar políticas: un prompt más corto **debería** bajar `llm_ms` estimado. Si se publica como latencia de producto, es un error de representación.

---

## 5. Costo en USD (precio de tokens, no factura)

Precios de **orden de magnitud 2026** en `cost_model.py`. No son el extracto de la API. Actualizar el archivo si cambia el proveedor del experimento.

| Proveedor clave | Rol | USD / 1M input | USD / 1M output |
|-----------------|-----|----------------|-----------------|
| `claude_sonnet` | compare de tesis | 3.00 | 15.00 |
| `groq_llama70` | producto ElMisio | 0.59 | 0.79 |

Fórmula: `usd = tokens × usd_per_m / 1_000_000`. Total = prompt + completion.

### `cost_claude_usd`

- **Concepto:** costo estimado del **turno** (prompt + completion) si el S6 fuera Claude Sonnet.
- **Campaña:** prompt = contexto reducido; completion = 180.
- **Compare:** prompt y completion que informó el cliente LLM.
- **No es:** costo de correr S5 en CPU; no es ahorro acumulado de la tesis.

### `cost_groq_usd`

- **Concepto:** el **mismo** recuento de tokens, tasado como Groq Llama 70B.
- **Para qué:** contrastar «¿cuánto costaría en el producto?» vs «¿cuánto en el compare de tesis?».
- **No es:** una corrida real en Groq (la campaña no pega a Groq).

### `cost_identity_claude_usd`

- **Concepto:** qué habría costado el turno si el prompt tuviera el tamaño de **identity** (contexto sin comprimir), mismo completion.
- **Ancla:** precio de **no** comprimir, en Claude.

### `cost_saved_vs_identity_usd`

- **Concepto:** `cost_identity_claude_usd − cost_claude_usd`. Positivo = el prompt reducido **ahorra** respecto de identity (mismo completion).
- **Qué permite escribir:** «el precio de reducir» en USD por turno, **solo de tokens de modelo**.
- **No es:** ahorro neto si S5 fuera un modelo pago (Lingua real, etc.): acá S5 es CPU local. No resta `reduce_ms`. Puede ser ~0 o negativo si no hay recorte.

El **costo procesacional** (tiempo de máquina de comprimir) es `reduce_ms`, no un campo `cost_*`. El **precio de tokens** es `cost_*_usd`. Son dos ejes distintos; no los sumes en una sola cifra.

---

## 6. Vale la pena (`worth_it`) — heurística de discusión, no resultado de muestra

No es Likert, no es un test estadístico, no es la conclusión del TFC. Es una **regla de umbral** para no celebrar políticas que recortan tokens y tiran números.

Se marca `worth_compressing` si **las tres** valen:

1. `fact_recall ≥ 0.85` (si `fact_recall` es `None`, se usa `validity` en su lugar)
2. `digit_recall ≥ 0.5`
3. `cost_saved_vs_identity_usd > 0`

Subcampos: `keeps_facts`, `keeps_digits`, `saves_vs_identity`, `notes`, `provider_for_price`.

### `worth_compressing_share`

- **Concepto:** fracción de ítems (preguntas) de esa política donde `worth_compressing` es verdadero. Media de `{0, 1}`.
- **No es:** un porcentaje de testers que prefirieron esa técnica (eso es `win_rate` del laboratorio).

### `conclusions`

- **Concepto:** frases automáticas a partir de **medias** (`conclusions_from_aggregates`). Borrador para el capítulo, no citables como hallazgo humano.
- **No sustituyen** el análisis de `per_item` ni los Likert.

### `score` (ranking interno de `suggest_six`)

- **Concepto:** `0.55 × mean_validity + 0.45 × mean_reduction`, con penalización ×0.7 si `mean_fact_recall < 0.5`.
- **Para qué:** ordenar candidatas al freeze de 6. **No es una métrica de resultados del TFC.** No la tabules como «calidad global».

---

## 7. Laboratorio y Likert (otra familia; no mezclar columnas)

El CSV del lab y `method_stats` miden **testers**, no el texto comprimido.

| Campo lab | Concepto | No es |
|-----------|----------|-------|
| `likert_*` | juicio humano 1–5 sobre la **respuesta** (o la elegida en compare) | no es `validity` |
| `compare_choice` / `compare_winner_id` | brazo A/B/C que eligió el participante | no es la política con más `reduction` |
| `win_rate` | veces elegida / compares del corte | no es `worth_compressing_share` |
| `tokens_in` / `tokens_out` | prompt y completion del **LLM** | no son received/reduced de S5 |
| `latency_ms` | pared t=0→respuesta de ese brazo | usar junto a `reduce_ms` y `llm_ms` si están; no atribuir toda la latencia a S5 |
| `reduce_ms`, `tokens_received`, `tokens_reduced_to`, `tokens_cut`, `cost_*` | los mismos conceptos que la ficha v1 | sí son comparables a la campaña **si** el tokenizer y el packing coinciden; el prompt live suele ser mayor porque incluye plantilla |

`validity`, `fact_recall`, `digit_recall` y `reduction` **no se calculan** en `/v1/compare` (no hay `must_keep` por turno libre). No rellenes esas celdas con Likert ni con `tokens_cut / tokens_received` rebautizado como «validez».

---

## Homónimos: el mismo nombre no es el mismo concepto

| Nombre | Campaña S5 (`per_item`) | Compare / CSV lab |
|--------|-------------------------|-------------------|
| `tokens_out` | contexto **reducido** (S5) | tokens de **completion** (S6) |
| `tokens_in` | contexto **recibido** (pre-S5) | tokens de **prompt** al LLM |
| `latency_ms` | no se emite | `answer_from_t0_ms` medido |
| `tokens_reduced_to` | = `tokens_out` de campaña | contexto comprimido (S5); usar **este** para alinear con campaña |
| `tokens_cut` | received − reduced | igual, sobre extras S5 |
| `preview` | primeros 400 chars del comprimido | no aplica |

**Regla de escritura:** en tablas de técnicas de reducción, las columnas «recibido / reducido / recortado» se llaman `tokens_received`, `tokens_reduced_to`, `tokens_cut`. No uses `tokens_out` en prosa de tesis sin calificar «de contexto» o «de completion».

---

## Agregados `mean_*` (campaña `per_policy`)

Cada `mean_<campo>` es la media del campo en los ítems de esa política. `n_items` es el recuento.

Campos extra de política (no son medias de un ítem):

- `id`, `kind`, `family`, `role` — identidad de la política, no métricas.
- `worth_compressing_share` — ver §6.
- `score` — heurística de freeze, no resultado.

---

## Checklist antes de redactar un resultado

1. ¿El número salió de **campaña**, de **compare live** o de **Likert**? Nombralo.
2. ¿`tokens_out` es contexto o completion? Si hay duda, usá `tokens_reduced_to` / `tokens_completion_est`.
3. ¿`llm_ms` es estimado o medido?
4. ¿`digit_recall = 1.0` porque no había dígitos? Revisá el original.
5. ¿`fact_recall` es `null`? No lo trates como cero.
6. ¿Estás llamando «validez» a Likert o a RAGAS? No. Validez = `validity` de este glosario.
7. ¿Estás llamando «costo» a `reduce_ms`? Decí «costo procesacional (ms)». El USD es `cost_*_usd`.
8. ¿Estás llamando «velocidad» a `answer_from_t0_ms`? Eso es **espera**, no `processing_speed_tok_s`.

---

## 8. Análisis no humano (RAGAS / Fase 3)

Evalúa la **respuesta del LLM** contra la pregunta y el contexto comprimido que sobrevivió a S5. Código en `prototipo/evaluation/non_human/`. **Fuente canónica:** tabla SQL `lab_ragas_scores` (miles de filas: pregunta × técnica). JSONL es export opcional (`PROTOTIPO_NON_HUMAN_JSONL=1`).

**No es** la campaña S5 (`query_coverage` / `fact_recall`). **No es** Likert.

Estados legales de la rama `ragas`: `pending` | `ready` | `skipped` | `error`. Solo `ready` entra a medias.

### `faithfulness`

- **Concepto:** fracción de claims de la respuesta sostenidos por el contexto inyectado (0–1).
- **Qué mide:** alucinación respecto del contexto post-S5.
- **No es:** `fact_recall` de campaña; no usa gold humano.
- **Persistencia canónica:** tabla `lab_ragas_scores` (DB tesis). JSONL solo export opcional.

### `answer_relevancy`

- **Concepto:** alineación respuesta ↔ pregunta (0–1 aprox.; RAGAS usa coseno de preguntas invertidas).
- **Qué mide:** si la respuesta atiende el trámite preguntado.
- **No es:** `query_coverage` (eso mira el texto comprimido, no la respuesta).

### `context_precision`

- **Concepto:** densidad/ranking de evidencia útil en los fragmentos que quedaron tras S5 (0–1).
- **Variante del TFC:** *WithoutReference* cuando no hay `gold_answer`.
- **No es:** precisión del retriever S4 aislado; mide el contexto **ya reducido**.

### Agregados de lab

- `ragas_mean_faithfulness` / `ragas_mean_answer_relevancy` / `ragas_mean_context_precision` — media sobre trazas con `status=ready`.
- `ragas_n_ready` / `ragas_n_pending` / `ragas_n_skipped` — conteos de estado, no scores.

Motor: `PROTOTIPO_RAGAS_ENGINE=auto|llm|content|library` (default `auto`).
`stub` solo para tests unitarios: **no usar en el lab** (notas idénticas).
Consulta: `GET /v1/lab/metrics/non-human`.

---

## 9. Preguntas de investigación P1 / P2 / P3

Código: `prototipo/evaluation/research/`. Persistencia: columnas extra de `lab_ragas_scores`. Consulta Python (sin HTTP): `p1_faithfulness_vs_compression`, `p2_latency_cost_table`, `p3_human_vs_ragas`.

**Homónimo:** `compression_ratio` (y `ratio`) sigue siendo la **fracción que queda** (`Tks_comp / Tks_base`). **No** es el porcentaje de compresión. El %CR es `cr_pct`.

### `cr_pct` (%CR)

- **Concepto:** porcentaje de tokens de contexto **recortados** por S5.
- **Fórmula:** `(1 − Tks_in_comp / Tks_in_base) × 100`. Identity (base = comp) ⇒ `0`. None si `tokens_pre ≤ 0`.
- **No es:** `compression_ratio` (eso es la fracción que **queda**); no es `reduction` de campaña (esa es 0–1, no 0–100).

### `retrieved_context`

- **Concepto:** `C_ret` — lista de textos de chunks S4 **antes** de comprimir.
- **Qué mide:** evidencia recuperada, no el texto ya reducido.
- **No es:** `compressed_context` (`C_comp`, post-S5). Faithfulness RAGAS sigue evaluando la respuesta contra `C_comp`. Context precision puede usar `C_ret` cuando está.

### `gold_answer`

- **Concepto:** respuesta de referencia curada (GT) del banco gold, 2–6 oraciones.
- **Campo canónico** del ítem gold. Si está vacío, `lookup_gold_answer` cae a `expected_hint` **solo** entonces.
- **No es:** `expected_hint` (pista corta de protocolo); no es la respuesta del LLM.

### `t_total_ms`

- **Concepto:** `T_total = T_comp + T_inf` (ms enteros no negativos).
- **No es:** `answer_from_t0_ms` (ese incluye S4 desde t=0). Acá no se suma retrieve.

### `oh_pct` (%OH)

- **Concepto:** fracción del tiempo total gastada en comprimir.
- **Fórmula:** `T_comp / T_total × 100`. None si `T_total ≤ 0`.
- **No es:** ahorro de tiempo; un %OH alto solo dice que S5 pesó en el reloj.

### `irs`

- **Concepto:** índice de retención semántica = `Faithfulness_comp / Faithfulness_identity` (mismo `query_hash` o mismo `run_id`).
- **Qué permite escribir:** si comprimir conserva la fidelidad relativa a no comprimir.
- **No es:** `faithfulness` absoluto; None si identity es 0 o falta.

### `delta_t_neto_ms`

- **Concepto:** `T_total_identity − T_total_pipeline`. Positivo = la tubería comprimida tardó menos.
- **No es:** `reduce_ms` aislado; no resta retrieve.

### `delta_cost_usd`

- **Concepto:** `ΔC = (Tks_base·Pin + Tks_out·Pout) − (Tks_comp·Pin + Tks_out·Pout + C_aux)`.
- **Precios default:** `PROVIDERS` (`claude_sonnet` / `groq_llama70`). Positivo = se ahorra input.
- **No es:** `cost_saved_vs_identity_usd` de campaña (esa no resta `C_aux`).

### `cost_aux_usd`

- **Concepto:** costo auxiliar de la tubería (p. ej. un compressor pago). Default 0.
- **No es:** `reduce_ms`; no es el precio de tokens de S6.

### `weighted_ragas`

- **Concepto:** media ponderada 0–1 de las tres métricas RAGAS.
- **Fórmula:** `0.4·faithfulness + 0.3·answer_relevancy + 0.3·context_precision`. None si falta alguna.
- **No es:** `validity` de campaña; no es Likert.

### `spearman_rho`

- **Concepto:** ρ de Spearman entre dos rankings (P3: RAGAS ponderado vs humano).
- **Fórmula:** `1 − 6Σd² / n(n²−1)`. Empates: ranking promedio. n<2 → None.
- **No es:** Pearson; no usa scipy en el camino de tests.

---

## 10. Telemetría operativa (por traza / brazo, en `metrics_json`)

Campos pensados para ops y validez de la tesis. Se exportan en `trazas.csv` y en el dump de tablas.

### `host_cpu_pct` / `host_ram_pct` / `process_rss_mb`

- **Concepto:** carga del host y RSS del proceso API **en el instante** en que se arman los brazos del compare.
- **Qué mide:** si *esa* pregunta coincidió con contención (no el promedio de una escalera).
- **No es:** el sampler global `host_telemetry.py` de las oleadas de capacidad.

### `ttft_ms` / `llm_tok_s`

- **Concepto:** tiempo hasta respuesta usable del LLM y tasa de tokens de salida.
- **Con el camino actual** (`complete()` + partición SSE): `ttft_ms` ≈ `llm_ms` (respuesta API completa). `llm_tok_s` = `tokens_out / (llm_ms/1000)`.
- **No es:** latencia de red del navegador (`client_rtt_ms`).

### `llm_retry_count` / `llm_retry_backoff_ms`

- **Concepto:** reintentos ante 429/5xx (u overload) del proveedor y ms acumulados de espera/backoff.
- **No es:** el flag binario `llm_fallback` (eso indica que se usó el extractivo).

### `cache_creation_input_tokens` / `cache_read_input_tokens` / `cost_claude_cache_usd`

- **Concepto:** usage real de Anthropic prompt-cache y costo USD que incluye write/read de cache.
- **No es:** el `cost_claude_usd` “plano” que ignora cache (puede mentir el precio por brazo).

### `redis_evicted_keys` / `redis_keyspace_hits` / `redis_keyspace_misses`

- **Concepto:** contadores INFO de Redis al momento del turno (evictions / hits / misses acumulados del servidor).
- **Qué mide:** presión de memoria del cache (si crece `evicted_keys`, el LRU está tirando claves).

### `client_rtt_ms` / `dwell_ms`

- **Concepto:** RTT medido en el navegador (envío→primera señal útil) y tiempo mirando A/B/C antes de confirmar.
- **No es:** `latency_ms` del backend ni `answer_from_t0_ms`.

### `compare_inflight` / `compare_inflight_max`

- **Concepto:** cuántos compares había en vuelo vs el cupo (`TESIS_COMPARE_MAX_INFLIGHT`) al adquirir el slot.
- **Para qué:** explicar colas (`queue_wait_ms`) a lo largo del día.

### `s4_quality` / `s4_score_max` / `s4_score_mean` / `s4_score_gap_12`

- **Concepto:** calidad del retrieve S4 **antes** de S5. `s4_quality` guarda resumen + detalle por chunk (`rrf_score`, `lex_rank`, `vec_rank`, `lex_score`, `vec_score`, categoría).
- **Score principal:** fusión RRF (C=60). Gap 1–2 = diferencia entre el 1.º y el 2.º.
- **No es:** `context_precision` de RAGAS (eso juzga utilidad del contexto ya reducido respecto de la respuesta).

### `human_faithfulness` / `human_answer_relevancy` / `human_context_precision`

- **Concepto:** contrapartes humanas 1:1 de las métricas RAGAS, en Likert 1–5.
- **Mapeo por defecto:** confianza→faithfulness, utilidad→answer_relevancy, completitud→context_precision (salvo que el front mande `human_*` explícitos).
- **Para qué:** Spearman campo a campo humano vs juez automático.

---

## Inventario de claves (registro)

Cada clave de esta lista tiene concepto en las secciones de arriba. Si el código agrega un campo y no está acá, el test `test_metric_glossary` falla.

### Ficha `tesis.technique_eval.v1`

`policy_id` · `tokens_received` · `tokens_reduced_to` · `tokens_cut` · `chars_received` · `chars_reduced_to` · `reduction` · `query_coverage` · `fact_recall` · `digit_recall` · `validity` · `tokens_prompt` · `tokens_completion_est` · `processing_speed_tok_s` · `cost_claude_usd` · `cost_groq_usd` · `cost_identity_claude_usd` · `cost_saved_vs_identity_usd` · `llm_called` · `worth_it`

Tiempos: `retrieve_ms` · `reduce_ms` · `reduce_done_from_t0_ms` · `llm_send_from_t0_ms` · `llm_ms` · `answer_from_t0_ms` · `llm_timed`

### Alias y otras superficies

`tokens_in` · `tokens_out` · `latency_ms` · `wall_ms` · `ratio` · `retrieved` · `llm_ms_source` · `preview` · `conclusions` · `worth_compressing` · `worth_compressing_share` · `score` · `win_rate` · `likert_overall`

### Análisis no humano (RAGAS)

`faithfulness` · `answer_relevancy` · `context_precision` · `ragas_mean_faithfulness` · `ragas_mean_answer_relevancy` · `ragas_mean_context_precision` · `ragas_n_ready` · `ragas_n_pending` · `ragas_n_skipped`

### Investigación P1/P2/P3

`cr_pct` · `oh_pct` · `irs` · `t_total_ms` · `delta_t_neto_ms` · `delta_cost_usd` · `cost_aux_usd` · `spearman_rho` · `retrieved_context` · `gold_answer` · `weighted_ragas`

### Telemetría operativa

`host_cpu_pct` · `host_ram_pct` · `process_rss_mb` · `ttft_ms` · `llm_tok_s` · `llm_retry_count` · `llm_retry_backoff_ms` · `cache_creation_input_tokens` · `cache_read_input_tokens` · `cost_claude_cache_usd` · `redis_evicted_keys` · `redis_keyspace_hits` · `redis_keyspace_misses` · `client_rtt_ms` · `dwell_ms` · `compare_inflight` · `compare_inflight_max` · `s4_quality` · `s4_score_max` · `s4_score_mean` · `s4_score_gap_12` · `human_faithfulness` · `human_answer_relevancy` · `human_context_precision`

### Medias de campaña (`per_policy`)

La media aritmética del campo homónimo sin el prefijo `mean_`:

`mean_validity` · `mean_reduction` · `mean_fact_recall` · `mean_digit_recall` · `mean_query_coverage` · `mean_tokens_out` · `mean_tokens_received` · `mean_tokens_cut` · `mean_reduce_ms` · `mean_retrieve_ms` · `mean_reduce_done_from_t0_ms` · `mean_llm_send_from_t0_ms` · `mean_llm_ms` · `mean_answer_from_t0_ms` · `mean_processing_speed_tok_s` · `mean_cost_claude_usd` · `mean_cost_groq_usd` · `mean_cost_saved_vs_identity_usd`
