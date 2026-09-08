# Visualización (qué haría falta; no implementar UI)

Inventario de figuras para el capítulo de resultados. No es mockup ni
código. Cada figura se alimenta del JSONL de
[`datos-por-corrida.md`](datos-por-corrida.md) y respeta los flags de
[`alertas-fuera-de-rango.md`](alertas-fuera-de-rango.md).

La UI ciega del prototipo (`to_display_dict`) **no** es esta
visualización: aquella oculta `technique_id` para votar. Esto es el
tablero *después* del experimento, con técnicas reveladas.

---

## 1. Tabla maestra — técnica × métrica

La figura central de la tesis. Una fila por técnica (máx. 3 del
compare + C0). Columnas en % o en media ± DE, con N.

Incluir siempre:

- % compresión medio
- Faithfulness, Answer Relevancy, Context Precision (cuando dejen de
  ser `pending`)
- Likert medio y N votados / N mostrados
- % de veces rank 1 (si hay selección forzada)
- \(T_{comp}\), \(T_{inf}\), \(\Delta C\)
- columna **N flags**

No rellenar ARES/BERTScore/RAGChecker si no corrieron. Celda vacía >
cero inventado.

---

## 2. Barras: % compresión vs Faithfulness

Eje X = técnica. Dos barras agrupadas (o eje dual):

- % compresión \((1-\bar{r})\times 100\)
- Faithfulness medio (0–1, o reescalado ×100 para leer “puntos”)

Lectura esperada: si la barra de ahorro crece y la de fidelidad cae,
S5 no es aceptable para ElMisio. Marcar con un punto/asterisco las
corridas con `FAITHFULNESS_COLLAPSE`.

Variante útil: **scatter** query a query (% compresión en X,
Faithfulness en Y, color = técnica). El promedio de barras esconde
el trámite que se rompió.

---

## 3. Likert medio por técnica

Barras 1–5 con error (IC o DE) y N. Debajo, % de votos “ganó el
compare” si hubo ranking forzado.

Reglas:

- Excluir `user_rating: null` (ficha aún no votada).
- Reportar N faltante (`LIKERT_MISSING_AFTER_SESSION`).
- No poner el nombre de la técnica en la captura de la UI ciega; sí
  en esta figura de resultados.

---

## 4. Outliers marcados

Un panel (o la misma scatter) donde cada punto flaggeado se dibuja
distinto (cruz, color, label `query_id` corto).

Mínimo a marcar:

- `RATIO_GT_1`
- `FAITHFULNESS_COLLAPSE`
- `LATENCY_10X`
- `TOKENS_OUT_ZERO`

El caption debe decir: *los puntos marcados no se ocultan; entran al
anexo de casos*. Eso operacionaliza “si está fuera de lo esperado, se
nota”.

---

## 5. Overhead temporal y de tokens

- Barras apiladas \(T_{comp}+T_{inf}\) por técnica.
- Barras `tokens_pre` → `tokens_post` → `tokens_in` (el prompt S6 no
  es igual al contexto reducido: hay plantilla + historial).
- Línea o tabla \(\Delta C\) (puede ser negativa: `DELTA_C_NEGATIVE`).

Sin `t_comp_ms` persistido, este gráfico **no se puede hacer** con la
ficha actual (`latency_ms` = solo API).

---

## 6. Diagnóstico S4 vs S5 (si hay `chunk_ids`)

- Heatmap o barras: fracción de `chunk_ids` que sobreviven en
  `chunk_ids_post` por técnica.
- Útil para explicar un Context Precision bajo: ¿el retriever trajo
  basura o el compresor tiró el chunk bueno?

Si `retrieval_route=none` o `chunk_ids=[]`, no dibujar este panel
como si midiera S5.

---

## 7. Calibración humano ↔ automático (si hay gold o Likert)

- Scatter Likert vs Faithfulness (o vs BERTScore F1).
- Si no correlacionan en español administrativo, C5 debe decirlo:
  el juez LM no reemplaza al tester misionero.

No es UI del prototipo; es figura de validez de las métricas.

---

## 8. Lo que *no* hay que visualizar todavía

- Curvas ARES con intervalos PPI — no hay motor.
- “Leaderboard” tipo AutoRAG — el TFC compara ≤3 técnicas en ElMisio,
  no un ranking de libs.
- Tokens del juez mezclados con tokens de S6 en la misma barra sin
  leyenda: ensucia \(\Delta C\).

---

## Orden sugerido en el escrito

1. Tabla maestra (números).
2. Scatter/barras ahorro vs Faithfulness con outliers.
3. Likert + ranking.
4. Overhead / \(\Delta C\).
5. Casos flaggeados (cualitativo, 3–5 queries).
