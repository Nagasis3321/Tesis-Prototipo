# Alertas fuera de rango (diseño, no código)

Principio para el informe (y para S7): **si el sistema identifica un
dato fuera de lo esperado, debe notarlo**. No promediarlo en silencio.

En ElMisio un promedio de Faithfulness 0.82 puede esconder que en
“plazo de inscripción” una técnica colapsó a 0.1. El trámite mal
informado no se cancela con la media.

Esto es **diseño de flags**. Umbrales de ejemplo para que C5 los
calibre; no son valores de tesis cerrados.

---

## Dónde vive el flag

1. En la línea JSONL: arreglo `flags` (códigos estables).
2. En el informe: una fila “corridas marcadas” + el gráfico de
   outliers ([`visualizacion.md`](visualizacion.md)).
3. Opcional en la ficha de laboratorio (no en la UI ciega del tester):
   el humano no debe ver “esta técnica falló el umbral” antes de votar.

Un flag **no descarta** la corrida del dataset. La marca. C5 decide si
entra al promedio, a un anexo, o a ambos.

---

## Umbrales de ejemplo

Baseline de una query = la rama `identity` (o la de menor compresión)
del mismo `run_id` / `query_id`. Si no hay C0 en ese run, no se emite
`*_VS_BASELINE`; se emite `NO_BASELINE`.

| Código | Condición ejemplo | Qué “no esperado” detecta | Acción en el informe |
|--------|-------------------|---------------------------|----------------------|
| `RATIO_GT_1` | `ratio > 1` (`tokens_post > tokens_pre`) | El “compresor” **alargó** el contexto. | No reportar % de ahorro positivo. Nota al pie. |
| `RATIO_EQ_1_NON_IDENTITY` | `ratio == 1` y `technique_id != identity` | S5 no hizo nada (stub, fallo, o técnica no-op). | Excluir del ranking de ahorro; avisar “sin efecto”. |
| `TOKENS_PRE_ZERO` | `tokens_pre == 0` | No hubo candidatos (S4 vacío o `retrieval_route=none`). | No calcular % compresión (división basura). |
| `TOKENS_OUT_ZERO` | `tokens_out == 0` o `answer` vacío | Groq no generó / gate / timeout. | Faithfulness y Likert de esa ficha no entran al promedio. |
| `FAITHFULNESS_COLLAPSE` | `faithfulness < 0.50` **o** caída `≥ 0.30` vs C0 | Alucinación o contexto destruido por S5. | Destacar en rojo; caso cualitativo obligatorio. |
| `FAITHFULNESS_NAN` | score `null`/`NaN` con `status != pending` | Juez roto, contexto vacío, parseo. | No imputar 0. Contar como fallo de evaluación. |
| `SCORES_STILL_PENDING` | se genera informe y `ragas.status == pending` | S7 no corrió. | El informe **no** puede mostrar una tabla automática como resultado. |
| `LATENCY_10X` | `t_total_ms ≥ 10 × t_total_ms(C0)` (o `t_inf` / `t_comp` por separado) | Overhead inaceptable (compresor auxiliar o API). | Reportar aunque la calidad sea buena: \(\Delta C\) puede ser negativo. |
| `T_COMP_DOMINATES` | `t_comp_ms > 3 × t_inf_ms` | S5 más caro en tiempo que generar. | Discutir si el ahorro de tokens paga. |
| `CTX_PRECISION_COLLAPSE` | `context_precision < 0.40` o Δ vs C0 `≤ -0.30` | S5 reordenó/podó mal; o S4 ya era ruido. | Cruzar con `chunk_ids_post`. |
| `LIKERT_OUT_OF_RANGE` | rating presente y no en [1, 5] | Bug de carga (el prototipo ya rechaza esto). | No promediar; flag de integridad. |
| `LIKERT_MISSING_AFTER_SESSION` | compare cerrado y `user_rating` sigue `null` | Tester no votó. | N efectivo < N mostrado. No imputar. |
| `EMPTY_CHUNKS_WITH_ROUTE` | `retrieval_route != none` y `chunk_ids == []` | Retrieval falló en silencio. | No atribuir el daño a la técnica S5. |
| `GOLD_REQUIRED_MISSING` | se pidió BERTScore/RAGChecker y `gold_answer` es null | Métrica imposible. | Celda vacía + flag; no inventar F1. |
| `DELTA_C_NEGATIVE` | \(C_{comp} + C_{aux} > C_0\) | “Ahorro” que sale más caro (juez/compresor). | Mostrar \(\Delta C\) negativo, no ocultarlo. |

---

## Relación con el principio de “notarlo”

Tres capas, misma idea:

1. **Runtime (prototipo, futuro):** si una corrida dispara
   `TOKENS_OUT_ZERO`, `RATIO_GT_1` o `FAITHFULNESS_COLLAPSE`, el
   laboratorio lo ve. La UI ciega del tester **no** anticipa el
   veredicto (sesgaría el Likert).
2. **Persistencia:** el JSONL guarda el código. Quien promedie después
   no puede “olvidar” el outlier.
3. **Informe de tesis:** cada flag tiene una oración: *qué se esperaba,
   qué salió, a qué técnica/query*. Los gráficos marcan el punto
   (ver [`visualizacion.md`](visualizacion.md)).

Eso es coherente con ElMisio: un dato administrativo fuera de lo
esperado (plazo, organismo, requisito) no se promedia. Se nota.

---

## Qué no es un flag

- `user_rating: null` **durante** la ficha ciega → estado normal.
- `ares.status: pending` **hoy** → estado real del prototipo, no un
  fallo de la técnica. Pasa a `SCORES_STILL_PENDING` solo si el
  *informe* pretende resultados ARES/RAGAS.
- Una técnica más lenta en un 20–50% → dato, no alerta. El 10× es el
  ejemplo de “fuera de lo esperado”.

---

## Calibración (tarea C5, no de este inventario)

Los números de la tabla son **ejemplos**. C5 debe fijar umbrales
mirando la distribución del piloto (p10/p90 de C0), no copiar 0.50
porque “suena razonable”. Documentar: set de calibración ≠ set de
reporte.
