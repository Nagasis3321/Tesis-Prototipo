# Combinaciones de técnicas de reducción de tokens

Índice de las **16 cadenas S5** del TFC ElMisio. Hipótesis, no resultados de laboratorio.

Escenario: 6 fragmentos recuperados × ~800 tokens ≈ **4.800 tokens** de entrada. La KB (~45.000 tokens) no entra al prompt. Producto actual: corte a 1.200 caracteres.

## Cómo leer esta carpeta

| Qué | Dónde |
|-----|-------|
| Este índice (título, motivo, flujo, tabla por combinación) | este archivo |
| Explicación extensa y flujo de pasos | una carpeta por combinación |
| Lo que se programa una sola vez | [`00-shared/`](00-shared/README.md) |

Una combinación = un YAML = **una** rama del compare (máximo 3 en paralelo).

```mermaid
flowchart LR
  S4["S4 CandidateSet"] --> YAML["combinacion YAML"]
  YAML --> S6["S6 Groq"]
  S4 --> ID["identity control"]
  ID --> S6
```

## Listado

| # | Id | Carpeta | Cadena | Veredicto |
|---|-----|---------|--------|-----------|
| 1 | `C-RT` | [01-C-RT_rerank-truncate/](01-C-RT_rerank-truncate/flujo-y-logica.md) | `rerank → truncate_chars` | Recomendada — mínimo viable |
| 2 | `C-RL` | [02-C-RL_rerank-llmlingua2/](02-C-RL_rerank-llmlingua2/flujo-y-logica.md) | `rerank → llmlingua2` | Recomendada — hipótesis fuerte del TFC |
| 3 | `C-RP` | [03-C-RP_rerank-pruning/](03-C-RP_rerank-pruning/flujo-y-logica.md) | `rerank → pruning` | Candidata — calidad sí, ahorro limitado |
| 4 | `C-RS` | [04-C-RS_rerank-summarization/](04-C-RS_rerank-summarization/flujo-y-logica.md) | `rerank → summarization` | Candidata — solo con resumen extractivo |
| 5 | `C-PT` | [05-C-PT_pruning-truncate/](05-C-PT_pruning-truncate/flujo-y-logica.md) | `pruning → truncate_chars` | Candidata — puente sin rerank |
| 6 | `C-LT` | [06-C-LT_llmlingua2-truncate/](06-C-LT_llmlingua2-truncate/flujo-y-logica.md) | `llmlingua2 → truncate_chars` | Candidata — seguro de presupuesto |
| 7 | `C-ST` | [07-C-ST_summarization-truncate/](07-C-ST_summarization-truncate/flujo-y-logica.md) | `summarization → truncate_chars` | Redundante |
| 8 | `C-R3T` | [08-C-R3T_rerank3-truncate/](08-C-R3T_rerank3-truncate/flujo-y-logica.md) | `rerank → truncate_chars` | Candidata — ablación de top_n |
| 9 | `C-RPT` | [09-C-RPT_rerank-pruning-truncate/](09-C-RPT_rerank-pruning-truncate/flujo-y-logica.md) | `rerank → pruning → truncate_chars` | Recomendada — calidad en el tope de producto |
| 10 | `C-RLT` | [10-C-RLT_rerank-llmlingua2-truncate/](10-C-RLT_rerank-llmlingua2-truncate/flujo-y-logica.md) | `rerank → llmlingua2 → truncate_chars` | Recomendada — C-RL compatible con el cap |
| 11 | `C-RST` | [11-C-RST_rerank-summarization-truncate/](11-C-RST_rerank-summarization-truncate/flujo-y-logica.md) | `rerank → summarization → truncate_chars` | Candidata — cap redundante |
| 12 | `C-PL` | [12-C-PL_pruning-llmlingua2/](12-C-PL_pruning-llmlingua2/flujo-y-logica.md) | `pruning → llmlingua2` | Evitar |
| 13 | `C-RPm` | [13-C-RPm_rerank-pruning-suave/](13-C-RPm_rerank-pruning-suave/flujo-y-logica.md) | `rerank → pruning` | Candidata — ablación de keep_ratio |
| 14 | `C-RL250` | [14-C-RL250_rerank-llmlingua2-apretado/](14-C-RL250_rerank-llmlingua2-apretado/flujo-y-logica.md) | `rerank → llmlingua2` | Candidata — ablación de presupuesto |
| 15 | `C-PS` | [15-C-PS_pruning-summarization/](15-C-PS_pruning-summarization/flujo-y-logica.md) | `pruning → summarization` | Evitar |
| 16 | `C-R3LT` | [16-C-R3LT_rerank3-llmlingua2-truncate/](16-C-R3LT_rerank3-llmlingua2-truncate/flujo-y-logica.md) | `rerank → llmlingua2 → truncate_chars` | Evitar como política general |

---

## 1. C-RT — Re-rank y después truncar

**Carpeta:** [01-C-RT_rerank-truncate/](01-C-RT_rerank-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank y después truncar (`C-RT`). Cadena `rerank` → `truncate_chars`.

### 1.2 Motivo de combinación

ElMisio ya corta el prompt a 1200 caracteres. El corte es ciego: si el buscador dejó primero un PDF de otro organismo, la tijera se queda con ese PDF. El rerank pone adelante el trámite pedido y recién entonces se corta. Es el mínimo cambio respecto del producto.

### 1.3 Flujo del proceso

Pregunta guía: *¿Cuándo inscribo el DNI?*

1. Llegan 6 fragmentos (DNI, rentas, turno web, otro DNI, municipio, FAQ).
2. El rerank puntúa cada uno contra la pregunta y deja 5. Sale el FAQ irrelevante.
3. Se concatenan esos 5 en el orden nuevo (DNI primero).
4. Se copian solo los primeros 800 caracteres. El anexo del segundo PDF no entra.
5. Ese texto va a Groq.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank top_n=5"]
  T["truncate 800 chars"]
  OUT["texto corto a Groq"]
  IN --> R
  R --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo. YAML ya existe. Falta truncate real y un cross-encoder; el decorator ya encadena. |
| Reducción esperada | ~200 tokens de salida; ratio ~24× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + corte ~1 ms. Sin Groq extra en S5. |
| Tiempo de respuesta total | ~0,5 s (S5 + Groq corto) |
| Calidad esperada (trámites) | Media (3/5): el dato tiene que estar en los primeros 800 caracteres del mejor chunk. |
| Veredicto | Recomendada — mínimo viable |
| YAML | `rerank_then_truncate` (ya existe) |
| Params | top_n=5, luego max_chars=800 |


---

## 2. C-RL — Re-rank y después LLMLingua-2

**Carpeta:** [02-C-RL_rerank-llmlingua2/](02-C-RL_rerank-llmlingua2/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank y después LLMLingua-2 (`C-RL`). Cadena `rerank` → `llmlingua2`.

### 1.2 Motivo de combinación

LLMLingua-2 tiene un presupuesto fijo de tokens. Si le das 6 PDFs mezclados, gasta parte de esos 400 tokens en el organismo equivocado. Filtrar antes es el truco de LongLLMLingua (coarse then fine) sin entrenar otro modelo. Es la mejor hipótesis calidad/tokens del set.

### 1.3 Flujo del proceso

Pregunta guía: *¿Dónde saco turno para el DNI?*

1. Mismos 6 chunks.
2. Rerank deja los 7 (o menos) más cercanos a 'turno' + 'DNI'.
3. Se concatenan y LLMLingua-2 clasifica token a token: deja ~400.
4. Frases de relleno legal caen; 'sede X de 8 a 14' debería quedar.
5. Groq lee ese telegrama fiel al PDF.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  L["llmlingua2 a 400 tok"]
  OUT["texto a Groq"]
  IN --> R
  R --> L
  L --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio. YAML nuevo + coser el adapter llmlingua al catálogo + rerank real. |
| Reducción esperada | ~400 tokens de salida; ratio ~12× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + LLMLingua-2 ~150 ms. Un PromptCompressor shared. |
| Tiempo de respuesta total | ~0,7 s |
| Calidad esperada (trámites) | Alta (4/5): extractivo, query-aware, no parafrasea plazos. |
| Veredicto | Recomendada — hipótesis fuerte del TFC |
| YAML | `rerank_then_llmlingua2` (a crear) |
| Params | top_n=7, luego target_tokens=400 |


---

## 3. C-RP — Re-rank y después pruning

**Carpeta:** [03-C-RP_rerank-pruning/](03-C-RP_rerank-pruning/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank y después pruning (`C-RP`). Cadena `rerank` → `pruning`.

### 1.2 Motivo de combinación

El truncate tira el *final* del texto. En un PDF de trámite el horario suele estar abajo. El pruning tacha relleno en cualquier parte y deja frases distribuidas. Primero se eligen los PDFs correctos para no podar la mitad de un documento inútil.

### 1.3 Flujo del proceso

Pregunta guía: *¿Qué requisitos tiene la inscripción?*

1. Rerank deja 5 chunks del trámite correcto.
2. Cada chunk se parte en oraciones.
3. Se tiran las de boilerplate hasta dejar ~50 % de tokens.
4. Las oraciones sobrevivientes siguen en orden original.
5. Groq recibe ~2000 tokens: más que Lingua, menos ciego que truncate.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank top_n=5"]
  P["pruning keep 0.5"]
  OUT["spans a Groq"]
  IN --> R
  R --> P
  P --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio. YAML + scorer de oraciones. Reusa rerank de C-RT. |
| Reducción esperada | ~2.000 tokens de salida; ratio ~2,4× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + pruning ~500 ms. Groq todavía ve un prompt largo. |
| Tiempo de respuesta total | ~1,5 s |
| Calidad esperada (trámites) | Alta (4/5) extractiva; comprime poco. |
| Veredicto | Candidata — calidad sí, ahorro limitado |
| YAML | `rerank_then_pruning` (a crear) |
| Params | top_n=5, luego keep_ratio=0.5 |


---

## 4. C-RS — Re-rank y después resumir

**Carpeta:** [04-C-RS_rerank-summarization/](04-C-RS_rerank-summarization/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank y después resumir (`C-RS`). Cadena `rerank` → `summarization`.

### 1.2 Motivo de combinación

Un resumen sobre 6 PDFs mezclados funde trámites. Si primero se dejan solo los documentos del DNI, el resumen (mejor extractivo) cuenta un solo procedimiento. Sirve para el capítulo extractivo vs abstractivo, no como primer compare.

### 1.3 Flujo del proceso

Pregunta guía: *¿Cómo es el trámite completo de DNI?*

1. Rerank deja fichas de DNI.
2. El summarizer (query-aware) elige oraciones o genera un párrafo de ≤256 tokens.
3. Groq responde sobre ese condensado, no sobre los PDFs crudos.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  S["resumen max 256 tok"]
  OUT["condensado a Groq"]
  IN --> R
  R --> S
  S --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto. Modelo seq2seq o extractor RECOMP + rerank. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank ~120 ms + resumen ~350–800 ms. |
| Tiempo de respuesta total | ~1,3 s |
| Calidad esperada (trámites) | Media (3/5) si extractivo; baja si abstractivo. |
| Veredicto | Candidata — solo con resumen extractivo |
| YAML | `rerank_then_summarization` (a crear) |
| Params | top_n=5, luego max_tokens=256 |


---

## 5. C-PT — Pruning y después truncar

**Carpeta:** [05-C-PT_pruning-truncate/](05-C-PT_pruning-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Pruning y después truncar (`C-PT`). Cadena `pruning` → `truncate_chars`.

### 1.2 Motivo de combinación

Si todavía no hay cross-encoder, igual se puede podar boilerplate y aplicar el tope de producto. El pruning intenta salvar frases del final; el truncate garantiza el presupuesto de caracteres.

### 1.3 Flujo del proceso

Pregunta guía: *¿Cuál es el horario de atención?*

1. Los 6 chunks (mezclados) se podan al 50 %.
2. Queda texto más denso, todavía de varios organismos.
3. Truncate a 1200 caracteres: tope ElMisio.
4. Si el horario quedó en una oración 'informativa', sobrevive al prune; si además estaba al inicio del concatenado, sobrevive al corte.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  P["pruning 0.5"]
  T["truncate 1200 chars"]
  OUT["tope producto a Groq"]
  IN --> P
  P --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo-medio. No requiere rerank. Pruning + truncate shared. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Pruning ~500 ms + corte ~1 ms. |
| Tiempo de respuesta total | ~0,9 s |
| Calidad esperada (trámites) | Media (3/5): puede podar un PDF ajeno a la mitad y después cortarlo. |
| Veredicto | Candidata — puente sin rerank |
| YAML | `pruning_then_truncate` (a crear) |
| Params | keep_ratio=0.5, luego max_chars=1200 |


---

## 6. C-LT — LLMLingua-2 y después truncar

**Carpeta:** [06-C-LT_llmlingua2-truncate/](06-C-LT_llmlingua2-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

LLMLingua-2 y después truncar (`C-LT`). Cadena `llmlingua2` → `truncate_chars`.

### 1.2 Motivo de combinación

LLMLingua-2 apunta a 400 tokens (~1600 caracteres). El producto exige 1200 caracteres. El truncate es un seguro por si el compressor se pasa o cuenta tokens distinto que Groq. Barato de sumar: un paso YAML.

### 1.3 Flujo del proceso

Pregunta guía: *¿Necesito turno previo?*

1. Los 6 chunks van a LLMLingua-2 → ~400 tokens query-aware.
2. Si eso supera 1200 caracteres, se corta el resto.
3. Groq recibe el mínimo entre los dos topes.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  L["llmlingua2 400 tok"]
  T["truncate si pasa 1200 c"]
  OUT["a Groq"]
  IN --> L
  L --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio. Adapter lingua + truncate real. Sin rerank. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Lingua ~150 ms + corte. El cap a veces no dispara. |
| Tiempo de respuesta total | ~0,6 s |
| Calidad esperada (trámites) | Media (3/5): Lingua gasta presupuesto en PDFs ajenos si S4 trajo ruido. |
| Veredicto | Candidata — seguro de presupuesto |
| YAML | `llmlingua2_then_truncate` (a crear) |
| Params | target_tokens=400, luego max_chars=1200 |


---

## 7. C-ST — Resumir y después truncar

**Carpeta:** [07-C-ST_summarization-truncate/](07-C-ST_summarization-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Resumir y después truncar (`C-ST`). Cadena `summarization` → `truncate_chars`.

### 1.2 Motivo de combinación

Simetría con C-LT: cap de producto sobre un condensado. En la práctica 256 tokens ya entran en 1200 caracteres. El segundo paso casi no hace nada. Se documenta para no implementarla pensando que 'suma reducción'.

### 1.3 Flujo del proceso

Pregunta guía: *¿Qué es el trámite de DNI?*

1. Resumen a 256 tokens (con o sin rerank: acá sin).
2. Truncate comprueba 1200 caracteres: no corta.
3. Groq ve el resumen crudo, posiblemente mezclando PDFs.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  S["resumen 256 tok"]
  T["truncate casi no corta"]
  OUT["a Groq"]
  IN --> S
  S --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio (el costo es el summarizer). El truncate es gratis. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Resumen ~800 ms. Truncate inútil la mayoría de las veces. |
| Tiempo de respuesta total | ~1,2 s |
| Calidad esperada (trámites) | Baja (2/5) por el resumen, no por el cap. |
| Veredicto | Redundante |
| YAML | `summarization_then_truncate` (a crear) |
| Params | max_tokens=256, luego max_chars=1200 |


---

## 8. C-R3T — Re-rank agresivo (n=3) y truncar

**Carpeta:** [08-C-R3T_rerank3-truncate/](08-C-R3T_rerank3-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank agresivo (n=3) y truncar (`C-R3T`). Cadena `rerank` → `truncate_chars`.

### 1.2 Motivo de combinación

Misma receta que C-RT con menos documentos. Preguntas de un solo organismo ('horario DNI') ganan. Preguntas que cruzan dos PDFs pierden. No es una técnica nueva: es un parámetro.

### 1.3 Flujo del proceso

Pregunta guía: *¿Horario de RENAPER?*

1. Rerank deja solo 3 chunks.
2. Concatenar y truncar a 1200 caracteres.
3. Con tres fichas del mismo organismo, el cap suele alcanzar.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank top_n=3"]
  T["truncate 1200 chars"]
  OUT["a Groq"]
  IN --> R
  R --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo. Copiar YAML de C-RT y cambiar top_n. Cero clases nuevas. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Igual que C-RT (~120 ms + corte). |
| Tiempo de respuesta total | ~0,5 s |
| Calidad esperada (trámites) | Media (3/5); peor en multi-PDF. |
| Veredicto | Candidata — ablación de top_n |
| YAML | `rerank3_then_truncate` (a crear) |
| Params | top_n=3, luego max_chars=1200 |


---

## 9. C-RPT — Re-rank, pruning y tope de caracteres

**Carpeta:** [09-C-RPT_rerank-pruning-truncate/](09-C-RPT_rerank-pruning-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank, pruning y tope de caracteres (`C-RPT`). Cadena `rerank` → `pruning` → `truncate_chars`.

### 1.2 Motivo de combinación

Tres oficios en el orden correcto: elegir PDFs, tachar relleno, respetar el presupuesto del producto. Es C-RP hecha compatible con ElMisio (1200 chars) sin pasar por un compressor de tokens.

### 1.3 Flujo del proceso

Pregunta guía: *¿Qué llevo y a qué hora?*

1. Rerank: 5 chunks del trámite.
2. Pruning: mitad de oraciones, incluyendo las del final (horario).
3. Truncate: si aún pasa de 1200 caracteres, tijera final.
4. Groq ve un texto denso y acotado.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  P["pruning"]
  T["truncate"]
  OUT["a Groq"]
  IN --> R
  R --> P
  P --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto. Tres pasos, dos modelos (rerank + prune). Truncate ya shared. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~120 + ~500 + 1 ms. Groq corto. |
| Tiempo de respuesta total | ~1,0 s |
| Calidad esperada (trámites) | Alta (4/5) dentro del cap: el prune intenta salvar el final del PDF. |
| Veredicto | Recomendada — calidad en el tope de producto |
| YAML | `rerank_pruning_truncate` (a crear) |
| Params | top_n=5, keep_ratio=0.5, max_chars=1200 |


---

## 10. C-RLT — Re-rank, LLMLingua-2 y tope de caracteres

**Carpeta:** [10-C-RLT_rerank-llmlingua2-truncate/](10-C-RLT_rerank-llmlingua2-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank, LLMLingua-2 y tope de caracteres (`C-RLT`). Cadena `rerank` → `llmlingua2` → `truncate_chars`.

### 1.2 Motivo de combinación

Es C-RL con el seguro de producto. Si Lingua entrega 400 tokens que Groq cuenta distinto, el cap de 1200 caracteres igual cubre a ElMisio. Un YAML de 3 pasos; no una cascada de recetas.

### 1.3 Flujo del proceso

Pregunta guía: *¿Cuándo inscribo el DNI y dónde?*

1. Rerank elige fichas DNI.
2. LLMLingua-2 deja ~400 tokens query-aware.
3. Truncate recorta solo si se pasó de 1200 caracteres.
4. Groq.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  L["llmlingua2"]
  T["truncate cap"]
  OUT["a Groq"]
  IN --> R
  R --> L
  L --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto. Reusa C-RL + truncate. No hay cuarta lib. |
| Reducción esperada | ~300 tokens de salida; ratio ~16× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~120 + ~150 + 1 ms. |
| Tiempo de respuesta total | ~0,7 s |
| Calidad esperada (trámites) | Alta (4/5). |
| Veredicto | Recomendada — C-RL compatible con el cap |
| YAML | `rerank_llmlingua2_truncate` (a crear) |
| Params | top_n=5, target_tokens=400, max_chars=1200 |


---

## 11. C-RST — Re-rank, resumir y tope de caracteres

**Carpeta:** [11-C-RST_rerank-summarization-truncate/](11-C-RST_rerank-summarization-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank, resumir y tope de caracteres (`C-RST`). Cadena `rerank` → `summarization` → `truncate_chars`.

### 1.2 Motivo de combinación

Simétrico a C-RLT con resumen en lugar de Lingua. El cap casi no dispara (256 tok < 1200 chars). Queda para comparar familias en una segunda campaña, no para ahorrar un paso extra de verdad.

### 1.3 Flujo del proceso

Pregunta guía: *Explícame el trámite de DNI*

1. Rerank.
2. Resumen ≤256 tokens.
3. Truncate no corta.
4. Groq.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  S["resumen 256"]
  T["truncate no corta"]
  OUT["a Groq"]
  IN --> R
  R --> S
  S --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Alto si el resumen es un modelo nuevo. Truncate shared. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Rerank + resumen largo. Truncate ~0. |
| Tiempo de respuesta total | ~1,3 s |
| Calidad esperada (trámites) | Media (3/5) extractivo. |
| Veredicto | Candidata — cap redundante |
| YAML | `rerank_summarization_truncate` (a crear) |
| Params | top_n=5, max_tokens=256, max_chars=1200 |


---

## 12. C-PL — Pruning y después LLMLingua-2 (evitar)

**Carpeta:** [12-C-PL_pruning-llmlingua2/](12-C-PL_pruning-llmlingua2/flujo-y-logica.md)

### 1.1 Título de combinación

Pruning y después LLMLingua-2 (evitar) (`C-PL`). Cadena `pruning` → `llmlingua2`.

### 1.2 Motivo de combinación

Se documenta para no implementarla por error. Dos extractivos seguidos pisan el mismo texto: el pruning ya agujereó oraciones; Lingua vuelve a borrar tokens. Jha 2024: apilar poda suele perder calidad. El ratio final (~400 tok) se obtiene más limpio con C-RL.

### 1.3 Flujo del proceso

Pregunta guía: *¿Requisitos del DNI?*

1. Pruning deja 50 % de oraciones (a veces ajenas, no hubo rerank).
2. Lingua comprime eso a 400 tokens, borrando más.
3. Un requisito que sobrevivió al prune puede caer en Lingua.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  P["pruning"]
  L["llmlingua2"]
  OUT["sobrecomprimido"]
  IN --> P
  P --> L
  L --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio, pero no vale la pena. Reusa pruning + lingua. |
| Reducción esperada | ~400 tokens de salida; ratio ~12× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~500 + ~150 ms, sin ganancia clara vs C-RL. |
| Tiempo de respuesta total | ~1,1 s |
| Calidad esperada (trámites) | Baja (2/5): sobrecompresión. |
| Veredicto | Evitar |
| YAML | `pruning_then_llmlingua2` (a crear) |
| Params | keep_ratio=0.5, luego target_tokens=400 |


---

## 13. C-RPm — Re-rank y pruning suave (keep 0,7)

**Carpeta:** [13-C-RPm_rerank-pruning-suave/](13-C-RPm_rerank-pruning-suave/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank y pruning suave (keep 0,7) (`C-RPm`). Cadena `rerank` → `pruning`.

### 1.2 Motivo de combinación

Ablación de C-RP: menos agresivo para no borrar 'excepto…'. Comprime poco (~1,7×). Sirve como control de que el pruning 0.5 no era el que rompía Likert.

### 1.3 Flujo del proceso

Pregunta guía: *¿Hay excepciones para menores?*

1. Rerank a 5 chunks.
2. Pruning deja 70 % de tokens (más cláusulas legales).
3. Groq recibe casi todo el trámite útil, poco ahorro.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  P["pruning keep 0.7"]
  OUT["prompt largo a Groq"]
  IN --> R
  R --> P
  P --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo sobre C-RP: un número en el YAML. |
| Reducción esperada | ~2.800 tokens de salida; ratio ~1,7× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Igual que C-RP; Groq más lento porque el prompt es más largo. |
| Tiempo de respuesta total | ~1,9 s |
| Calidad esperada (trámites) | Alta (4/5), conservadora. |
| Veredicto | Candidata — ablación de keep_ratio |
| YAML | `rerank_then_pruning_mild` (a crear) |
| Params | top_n=5, keep_ratio=0.7 |


---

## 14. C-RL250 — Re-rank y LLMLingua-2 a 250 tokens

**Carpeta:** [14-C-RL250_rerank-llmlingua2-apretado/](14-C-RL250_rerank-llmlingua2-apretado/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank y LLMLingua-2 a 250 tokens (`C-RL250`). Cadena `rerank` → `llmlingua2`.

### 1.2 Motivo de combinación

Ablación de C-RL hacia ratios de paper (10–20×). Mide cuánto faithfulness se pierde al apretar el presupuesto. Mismo código que C-RL.

### 1.3 Flujo del proceso

Pregunta guía: *¿Qué documentos llevo?*

1. Rerank.
2. Lingua a 250 tokens (más tijera).
3. Lista de documentos puede quedar incompleta.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank"]
  L["llmlingua2 250 tok"]
  OUT["a Groq"]
  IN --> R
  R --> L
  L --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Bajo sobre C-RL: target_tokens=250 en YAML. |
| Reducción esperada | ~250 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Igual S5 que C-RL; Groq un poco más corto. |
| Tiempo de respuesta total | ~0,6 s |
| Calidad esperada (trámites) | Media (3/5): más chance de perder un requisito. |
| Veredicto | Candidata — ablación de presupuesto |
| YAML | `rerank_then_llmlingua2_tight` (a crear) |
| Params | top_n=5, target_tokens=250 |


---

## 15. C-PS — Pruning y después resumir (evitar)

**Carpeta:** [15-C-PS_pruning-summarization/](15-C-PS_pruning-summarization/flujo-y-logica.md)

### 1.1 Título de combinación

Pruning y después resumir (evitar) (`C-PS`). Cadena `pruning` → `summarization`.

### 1.2 Motivo de combinación

Peor que C-PL: primero se agujerea el texto y después un modelo reescribe los agujeros. Lento y de calidad ~1/5. Se escribe para cerrar la puerta en C3, no para cablearla.

### 1.3 Flujo del proceso

Pregunta guía: *¿Cómo hago el trámite?*

1. Pruning borra oraciones (sin rerank: mezcla organismos).
2. El summarizer genera un párrafo sobre un texto ya roto.
3. Groq alucina con más ganas.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  P["pruning"]
  S["resumen"]
  OUT["texto poco fiel"]
  IN --> P
  P --> S
  S --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Alto (dos modelos) y no se debe gastar. |
| Reducción esperada | ~256 tokens de salida; ratio ~19× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | ~500 + ~800 ms. |
| Tiempo de respuesta total | ~1,7 s |
| Calidad esperada (trámites) | Muy baja (1/5). |
| Veredicto | Evitar |
| YAML | `pruning_then_summarization` (a crear) |
| Params | keep_ratio=0.5, luego max_tokens=256 |


---

## 16. C-R3LT — Re-rank n=3, LLMLingua-2 y cap corto (evitar en multi-PDF)

**Carpeta:** [16-C-R3LT_rerank3-llmlingua2-truncate/](16-C-R3LT_rerank3-llmlingua2-truncate/flujo-y-logica.md)

### 1.1 Título de combinación

Re-rank n=3, LLMLingua-2 y cap corto (evitar en multi-PDF) (`C-R3LT`). Cadena `rerank` → `llmlingua2` → `truncate_chars`.

### 1.2 Motivo de combinación

Máximo ahorro del set (~200 tok). En trámites que cruzan dos organismos tira evidencia en el primer paso. Se documenta como límite agresivo, no como política a publicar.

### 1.3 Flujo del proceso

Pregunta guía: *¿DNI y pago de tasa municipal?*

1. Rerank n=3: puede quedar solo DNI.
2. Lingua 400 tok sobre esos 3.
3. Cap 800 caracteres: aún más corto.
4. La tasa municipal no está.

```mermaid
flowchart TD
  IN["6 chunks S4"]
  R["rerank n=3"]
  L["llmlingua2"]
  T["truncate 800"]
  OUT["muy corto"]
  IN --> R
  R --> L
  L --> T
  T --> OUT
```

### 1.4 Tabla general de datos

| Dimensión | Valor (hipótesis) |
|-----------|-------------------|
| Costo de implementación | Medio-alto (igual que C-RLT, otros params). No merece sprint propio. |
| Reducción esperada | ~200 tokens de salida; ratio ~24× sobre ~4.800 de entrada |
| Costo de procesamiento (S5) | Como C-RLT. |
| Tiempo de respuesta total | ~0,6 s |
| Calidad esperada (trámites) | Baja (2/5) en multi-PDF. |
| Veredicto | Evitar como política general |
| YAML | `rerank3_llmlingua2_truncate` (a crear) |
| Params | top_n=3, target_tokens=400, max_chars=800 |


---

## Qué no va como combinación

| Orden / idea | Por qué no |
|--------------|------------|
| truncate → rerank | El rerank no ve las oraciones cortadas |
| summarization → pruning | Ya no hay spans originales |
| llmlingua2 → rerank | Texto token-mezclado, no hay chunks |
| xRAG / ICAE | Groq no acepta embeddings |
| 16 ramas en un compare | Tope 3; usar campañas en shared |

Números: papers LLMLingua-2 (~150 ms), RECOMP (~80–350 ms), Jha 2024, Wang EMNLP 2024. No cierra C3.
