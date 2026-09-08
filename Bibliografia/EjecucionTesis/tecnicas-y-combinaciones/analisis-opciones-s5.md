# Análisis de opciones S5 (solas, combinaciones, cascadas)

Hipótesis de diseño, **no resultados**. Los stubs del prototipo todavía no comprimen. No hay medición hasta truncate real + C6 (mismo `CandidateSet` ElMisio) + libs enchufadas.

Escenario de referencia: **6 chunks × ~800 tokens ≈ 4 800 tokens** a la entrada de S5 (top-k típico; la KB entera son ~45 k y **no** entra al prompt). El producto hoy corta a **1 200 caracteres** (~300 tokens). Groq es caja negra: más tokens de entrada ⇒ más latencia y costo de S6.

Cifras de tiempo S5 tomadas de papers (orden de magnitud): LLMLingua-2 ~150 ms; RECOMP extractivo ~80 ms / abstractivo ~350 ms; cross-encoder sobre 5–7 docs ~100 ms; Selective Context (LM chico) cientos de ms.

Cómo se expresa en el prototipo: [README](README.md) (cadena YAML = 1 rama; compare ≤3 ramas). Recetas ya cableadas: [combinaciones-candidatas.md](combinaciones-candidatas.md). Tabla machine-readable: [opciones-s5.yaml](opciones-s5.yaml).

**Regla de orden que sí funciona:** filtrar documentos (rerank / `top_n`) → comprimir el texto que quedó (pruning o LLMLingua-2 o resumen) → tope duro opcional (truncate). Invertir ese orden tira evidencia *antes* de que el paso inteligente la vea.

**Regla de calidad en trámites:** extractivo (borrar / recortar) > abstractivo (reescribir). Un resumen puede fundir “turno web” con “turno presencial” de dos PDFs.

Escalas 1–5: **calidad** 5 = techo de fidelidad (`identity`); **reducción** 5 = queda poco prompt; **velocidad** 5 = S5 barato *y* Groq corto. No se suman en un único ranking: el TFC privilegia calidad, después tokens, después tiempo.

---

## 1. Técnicas solas

| Id | Cómo | Por qué se haría | Tokens out | Calidad | t S5 | t total est. | Veredicto |
|----|------|------------------|------------|---------|------|--------------|-----------|
| `identity` | Passthrough. Rama `C0`. | Techo de cobertura: sin esto no sabés si comprimiste de más. | 4 800 (1×) | 5 — todo el texto, pero ruido y *lost-in-the-middle* | ~0 | ~2,5 s (Groq largo) | **Control obligatorio** |
| `truncate_chars` | Corta a 1 200 caracteres del concatenado (ciego). | Baseline de *producto* ElMisio. Barato, reproducible, sin modelo. | ~300 (~16×) | 2 — si el horario está al final del chunk, se pierde | ~1 ms | ~0,4 s | **Baseline**; no es “técnica de paper” |
| `rerank` `top_n=5` | Cross-encoder; reordena y baja *n*. | S4 híbrido ya trae ~7; el rerank sube el PDF del trámite pedido. | ~4 000 (~1,2×) | 4 — mejor evidencia, **casi no ahorra tokens** | ~120 ms | ~2,3 s | **Incompleta sola**; hay que cortar después |
| `pruning` `keep=0,5` | Selective Context / LLMLingua-1: borra spans poco informativos. | PDFs con boilerplate legal. Extractivo: no inventa plazos. | ~2 400 (2×) | 4 — riesgo de borrar un número de mesa | ~500 ms | ~1,6 s | Candidata; Jha: el pruning a veces pierde vs extractivo de oraciones |
| `llmlingua2` `target=400` | Clasificador de tokens query-aware. | Candidata C7: presupuesto fijo, texto que Groq sí lee. | ~400 (12×) | 4 — no parafrasea | ~150 ms | ~0,6 s | **Candidata fuerte sola** |
| `summarization` `max=256` | RECOMP/BART abstractivo (o extractivo de oraciones). | Máxima compresión con fusión multi-doc. | ~256 (~19×) | 2 — alucinación de requisitos | ~800 ms | ~1,2 s | Riesgo en trámites; Wang 2024 prefiere RECOMP *si* es extractivo |

`rerank` solo **no** es una política de reducción: si `top_n` = k de S4, el prompt es igual de largo. xRAG/ICAE no entran (Groq no acepta embeddings). LongRAG no es S5: es mandar más contexto con `identity`.

---

## 2. Combinaciones (16 cadenas)

Cada fila es **una** política S5 (un YAML). En el compare ocupa **un** slot de los tres.

| # | Id | Cadena | Cómo | Por qué | Out | Calidad | t total | Veredicto |
|---|-----|--------|------|---------|-----|---------|---------|-----------|
| 1 | C-RT | `rerank` → `truncate` | YAML ya existe (`rerank_then_truncate`, top_n=5, 800 chars) | El producto ya trunca; le falta ordenar *antes* de cortar | ~200 | 3 | ~0,5 s | **Recomendada** (mínimo viable) |
| 2 | C-RL | `rerank` → `llmlingua2` | YAML a crear; top_n=7 luego 400 tok | Menos basura para el compressor; LongLLMLingua/Wang | ~400 | 4 | ~0,7 s | **Mejor hipótesis calidad/tokens** |
| 3 | C-RP | `rerank` → `pruning` | YAML a crear | Conserva spans *distribuidos* (horario al final de página) | ~2 000 | 4 | ~1,5 s | Candidata (comprime poco) |
| 4 | C-RS | `rerank` → `summarization` | YAML a crear | Resumen solo de docs ya filtrados (menos fusión cruzada) | ~256 | 3 | ~1,3 s | Candidata si el resumen es extractivo |
| 5 | C-PT | `pruning` → `truncate` | YAML a crear | Semántica primero, tope de producto después | ~300 | 3 | ~0,9 s | Candidata sin cross-encoder |
| 6 | C-LT | `llmlingua2` → `truncate` | YAML a crear | Presupuesto 400 tok + cap 1 200 chars por si el compressor se pasa | ~300 | 3 | ~0,6 s | Candidata; el truncate a veces no dispara |
| 7 | C-ST | `summarization` → `truncate` | YAML a crear | Cap sobre un resumen ya corto | ~256 | 2 | ~1,2 s | Redundante |
| 8 | C-R3T | `rerank n=3` → `truncate` | Como C-RT más agresivo | Preguntas de un solo organismo | ~300 | 3 | ~0,5 s | Candidata; falla si hacen falta 2 PDFs |
| 9 | C-RPT | `rerank` → `pruning` → `truncate` | YAML 3 pasos | Filtrar, podar boilerplate, cap de API | ~300 | 4 | ~1,0 s | **Recomendada** (calidad en el cap) |
| 10 | C-RLT | `rerank` → `llmlingua2` → `truncate` | YAML 3 pasos | Igual que C-RL + seguro de presupuesto | ~300 | 4 | ~0,7 s | **Recomendada** |
| 11 | C-RST | `rerank` → `summ` → `truncate` | YAML 3 pasos | Filtro + abstractivo + cap | ~256 | 3 | ~1,3 s | Candidata; truncate casi inútil |
| 12 | C-PL | `pruning` → `llmlingua2` | YAML a crear | Dos extractivos sobre el mismo texto | ~400 | 2 | ~1,1 s | **Evitar**: sobrecompresión (Jha) |
| 13 | C-RPm | `rerank` → `pruning 0,7` | Como C-RP suave | Menos riesgo de borrar un dato literal | ~2 800 | 4 | ~1,9 s | Candidata conservadora |
| 14 | C-RL250 | `rerank` → `llmlingua2 250` | Como C-RL más apretado | Forzar ratio tipo paper 10–20× | ~250 | 3 | ~0,6 s | Candidata; medir faithfulness |
| 15 | C-PS | `pruning` → `summarization` | YAML a crear | Podar y *después* reescribir | ~256 | 1 | ~1,7 s | **Evitar**: lento y pisa tokens dos veces |
| 16 | C-R3LT | `rerank n=3` → `llmlingua2` → `truncate 800` | YAML 3 pasos agresivo | Máximo ahorro | ~200 | 2 | ~0,6 s | **Evitar** en trámites multi-PDF |

Órdenes que **no** se listan porque rompen el invariante:

| Orden | Por qué no |
|-------|------------|
| `truncate` → `rerank` | El rerank no ve las oraciones cortadas |
| `summarization` → `pruning` | Ya no hay spans originales |
| `llmlingua2` → `rerank` | El texto sale token-mezclado; no hay chunks ranqueables |
| Incluir xRAG | Groq rechaza `EMBEDDINGS` |

---

## 3. Secuencial: combinaciones unas tras otras

Hay **tres** lecturas. Solo la tercera es el método del TFC.

### 3.a Cascada de recetas (salida de A entra a B)

| Id | Qué se encadena | Resultado esperado | Veredicto |
|----|-----------------|--------------------|-----------|
| X-RT-LL | C-RT **luego** `llmlingua2` | Truncate ciego *antes* del compressor: LLMLingua trabaja sobre un muñón. Calidad < C-RLT | Evitar (usar C-RLT de una vez) |
| X-RP-LL | C-RP **luego** `llmlingua2` | Pruning + Lingua = C-PL con rerank. Sobrecompresión | Evitar |
| X-RS-TR | C-RS **luego** `truncate` | Equivale a C-RST; el cap casi no recorta | Redundante |
| X-RPT-LL | C-RPT **luego** `llmlingua2` | Cuatro etapas efectivas. Tokens ~200, calidad ~1, S5 caro | Evitar |

Encadenar recetas **no** suma beneficios: el segundo compressor no recupera lo que el primero tiró. Si hace falta filtro + compress + cap, escribilo en **un** YAML de 3 pasos (C-RLT / C-RPT).

### 3.b Cadena larga de 4 pasos en un YAML

`rerank → pruning → llmlingua2 → truncate`: misma trampa que X-RPT-LL. No aporta un 17.º diseño útil.

### 3.c Campañas de compare (sí: “unas tras otras”)

El prototipo permite **≤3 ramas en paralelo** sobre el mismo `CandidateSet`. Para cubrir solas + combinaciones se corren **campañas sucesivas**, no un compare de 16 brazos.

| Campaña | Ramas | Para qué |
|---------|-------|----------|
| P-canónico | `identity`, `truncate_chars`, `llmlingua2` | Techo vs producto vs C7 |
| P-producto-plus | `identity`, `truncate_chars`, `rerank_then_truncate` | ¿Vale ordenar antes de cortar? |
| P-mejor-hipótesis | `identity`, `truncate_chars`, `rerank_then_llmlingua2` | Compare que el TFC querría publicar si C-RL está enchufada |
| P-familias | `identity`, `pruning`, `summarization` | Extractivo vs abstractivo (Jha / RECOMP) |

Misma pregunta, mismos candidatos (C6). Likert ciego entre campañas **no** se mezcla: cada ficha es de un triple. Se comparan ratios y métricas *entre* campañas a posteriori (C5/C10).

---

## 4. Lectura cruzada (tokens × calidad × tiempo)

Orden aproximado de **tokens que quedan** (menos = más reducción):

C-RT / C-R3LT (~200) < C-RL250 / C-RS / S-SM (~250) < S-TR / C-PT / C-RLT / C-RPT (~300) < S-LL / C-RL (~400) < C-RP (~2 000) < S-PR (~2 400) < S-RR (~4 000) < `identity` (4 800)

Orden aproximado de **calidad esperada** (trámites, fidelidad al PDF):

`identity` ≥ S-RR / C-RP / C-RPm / C-RL / C-RLT / C-RPT > C-RT / C-R3T / C-RS > S-TR / S-SM > C-PL / C-R3LT / cascadas 4 pasos

Orden aproximado de **tiempo total** (S5 + Groq), de más rápido a más lento:

S-TR / C-RT (~0,4–0,5 s) < S-LL / C-LT / C-RLT (~0,6–0,7 s) < C-RL (~0,7 s) < C-PT < S-SM / C-RS < S-PR / C-RP < S-RR / `identity` (~2,3–2,5 s)

El control `identity` es **lento** porque Groq come 4 800 tokens. Truncate es **rápido** porque el prompt es corto, no porque sea inteligente. Un rerank solo es casi tan lento como identity.

### Qué elegir para el TFC (≤3 ramas)

1. **Publicar:** `identity` | `truncate_chars` | `rerank_then_llmlingua2` (o, si C7 no está lista, `rerank_then_truncate`).
2. **Segunda campaña:** `identity` | `pruning` | `summarization` para el capítulo de familias (extractivo vs abstractivo).
3. **No gastar slots** en C-PL, C-PS, C-R3LT ni cascadas de recetas.
4. Implementación (ya escrito): truncate real → C6 → adapter LLMLingua-2 ([ideas-implementacion.md](ideas-implementacion.md)).

Esto no cierra C3 (entra/no entra) ni C5 (protocolo de métricas).
