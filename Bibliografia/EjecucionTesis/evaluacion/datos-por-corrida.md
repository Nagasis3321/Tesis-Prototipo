# Datos por corrida — esquema persistible

Una línea JSONL = **una técnica × una query × un run**. Un compare de
3 técnicas produce 3 líneas que comparten `run_id` y `query_id`.

El prototipo ya *tiene* la mayoría de estos valores en memoria
(`UserFacingTrial`, `ReducedContext`, `RunMetrics`, `LlmResult`,
`CandidateSet`) y **los pierde** al no persistir. Este esquema es el
contrato para que C5 pueda armar la tabla **técnica × métrica** en
porcentajes.

No es código. No cambia `trials.py`.

---

## Por qué JSONL

- Append-only: una corrida no reescribe las anteriores.
- Diffable y versionable junto al snapshot de C4 (8 PDFs hasheados).
- Una línea = un punto de la tabla comparativa.
- Compatible con el DTO actual: se puede serializar un
  `UserFacingTrial` y **agregar** los campos que hoy no viajan.

Sugerencia de archivo: `runs/<dataset_snapshot>/<run_id>.jsonl`.

---

## Esquema (una línea)

```json
{
  "schema_version": "0.1-inventario",
  "run_id": "2026-08-15T15-02-11Z-a3f1",
  "query_id": "renaper-dni-inscripcion-01",
  "ts_utc": "2026-08-15T15:02:11Z",
  "dataset_snapshot": "elmisio-8pdf-v1",
  "kb_hash": "sha256:…",

  "technique_id": "truncate_chars",
  "order": 1,
  "params": {"max_chars": 1200},
  "model": "llama-3.1-8b-instant",
  "provider": "groq",

  "question": "¿Cuándo inscribo el DNI?",
  "gold_answer": null,
  "history_len": 0,

  "retrieval_route": "once",
  "chunk_ids": ["renaper-p12", "renaper-p14"],
  "chunk_ids_post": ["renaper-p12"],

  "tokens_pre": 1840,
  "tokens_post": 410,
  "ratio": 0.223,
  "tokens_in": 620,
  "tokens_out": 88,
  "t_comp_ms": 12,
  "t_inf_ms": 740,
  "t_total_ms": 752,

  "answer": "…",
  "compressed_context": "…",

  "user_rating": null,
  "forced_choice_rank": null,
  "reveal_technique": false,

  "ragas": {
    "status": "pending",
    "faithfulness": null,
    "answer_relevancy": null,
    "context_precision": null,
    "judge_model": null
  },
  "ares": {
    "status": "pending",
    "context_relevance": null,
    "answer_faithfulness": null,
    "answer_relevance": null
  },
  "bertscore": null,
  "ragchecker": null,

  "delta_c_usd": null,
  "warnings": [],
  "flags": []
}
```

`user_rating: null` es el estado legal de la ficha ciega *hasta votar*.
No es un missing accidental: es el protocolo Likert del prototipo
(`LIKERT_MIN=1`, `LIKERT_MAX=5` cuando deja de ser null).

---

## Alineación con `trials.py` / `user_response.py`

| Campo JSONL | Fuente hoy | ¿Se pierde? |
|-------------|------------|-------------|
| `technique_id`, `order` | `UserFacingTrial` | En UI ciega se oculta; en DTO está. |
| `question` | `user_message` | No |
| `answer`, `compressed_context` | `UserFacingTrial` | No (pero no se persiste a disco). |
| `user_rating` | `UserFacingTrial` | Nace `None`; no hay store del voto. |
| `tokens_in`, `tokens_out` | `LlmResult` → trial | En memoria sí; a disco no. |
| `t_inf_ms` | `latency_ms` del trial (= `llm.latency_ms`) | El nombre en la ficha es `latency_ms`; **no** es \(T_{total}\). |
| `ragas` / `ares` | `AutomatedScores.pending()` | Siempre `pending`. |
| `params` | `TechniqueRequest.params` / `ReducedContext.params` | **Sí** — no viaja al trial. |
| `model`, `provider` | `LlmResult` | **Sí** — el trial no los copia. |
| `tokens_pre`, `tokens_post`, `ratio` | `ReducedContext` / `RunMetrics` | **Sí** — el trial no los copia. |
| `t_comp_ms` | `reduced.latency_ms` + `PipelineContext.t_comp_ms` | **Sí**. |
| `retrieval_route` | `ctx.extras["retrieval_route"]` | **Sí** — el compare ni siquiera corre S4 hoy (glosario C6). |
| `chunk_ids` | `CandidateSet.chunks[].id` | **Sí**. |
| `chunk_ids_post` | `ReducedContext.chunks` si `kind=CHUNKS` | **Sí** (summarization puede no tener ids). |
| `run_id`, `query_id`, `gold_answer` | No existen | Hay que crearlos. |
| `delta_c_usd` | No existe | Requiere tarifa oficial × tokens (+ juez). |

---

## Para qué sirve cada campo en la tabla comparativa

La tesis necesita celdas del tipo **técnica × métrica**, en porcentaje
respecto de un baseline (típicamente `identity` = C0, mismo `query_id`,
mismo `run_id` o mismo snapshot).

Fórmulas de inventario (C5 fija la variante):

- **% compresión** = \((1 - \texttt{ratio}) \times 100\) = \((1 - \texttt{tokens\_post}/\texttt{tokens\_pre}) \times 100\)
- **% Δ métrica** = \((\bar{m}_{tec} - \bar{m}_{C0}) / \bar{m}_{C0} \times 100\)
- **\(\Delta C\)** = \(C_0 - C_{comp}\) (tarifas oficiales; restar también el costo del compresor auxiliar si lo hay)
- **Likert medio** = promedio de `user_rating` no-null por `technique_id`
- **% votos ganadores** = veces que esa técnica quedó rank 1 / N compares

| Campo | Métrica de tesis que habilita | Por qué sin él no hay % comparable |
|-------|-------------------------------|------------------------------------|
| `run_id` | Agrupar las ≤3 ramas de un mismo compare | Sin esto se mezclan días, modelos y seeds. |
| `query_id` | Emparejar la misma pregunta entre técnicas y réplicas | El % es por query, no un promedio opaco de textos distintos. |
| `gold_answer` | BERTScore, RAGChecker, Context Precision *with reference* | Sin gold esas celdas quedan vacías; el campo es opcional a propósito. |
| `chunk_ids` / `chunk_ids_post` | Context Precision, overlap S4→S5, diagnóstico “¿S5 tiró el chunk bueno?” | El % de evidencia conservada es un numerador/denominador de ids. |
| `ratio`, `tokens_pre`, `tokens_post` | Eje X de “ahorro vs calidad”; % compresión | Hoy la ficha solo tiene tokens de **prompt S6**, no del reduce. |
| `tokens_in`, `tokens_out` | Costo S6, \(\Delta C\), alerta `tokens_out=0` | Denominador de plata y de “¿hubo generación?”. |
| `t_comp_ms`, `t_inf_ms` | Overhead temporal del anteproyecto (\(T_{comp}\), \(T_{inf}\), \(T_{total}\)) | `latency_ms` actual es solo API; un 10× de S5 quedaría invisible. |
| `model`, `params` | Control de covariables | Comparar `truncate_chars@1200` contra `@400` no es la misma técnica. |
| `retrieval_route` | Separar fallos de router (`none`/`once`/`iterative`) vs de S5 | Si `none`, Context Precision no mide compresión: mide “no hubo chunks”. |
| `user_rating` | Likert medio y % preferencia ciega | `null` no entra al promedio; hay que reportar N votados vs N mostrados. |
| `ragas.*` | Columnas Faithfulness / Relevancy / Precision | Hoy son `pending`: la tabla automática no existe. |
| `ares.*` | Columnas ARES (si C5 lo implementa de verdad) | Placeholder; no rellenar con ceros. |
| `flags` | Informe de fuera de rango | Un promedio sin flags esconde el colapso. Ver [`alertas-fuera-de-rango.md`](alertas-fuera-de-rango.md). |

---

## Tabla objetivo (técnica × métrica)

Filas = técnicas del compare (máx. 3 + C0 `identity` si no está ya).
Columnas = lo que el inventario puede sostener **cuando deje de ser
pending**. Los % son vs C0 en el mismo `query_id` (media ± flags).

| Técnica | % compresión | Faithfulness | Δ Faith. % | Ans. Rel. | Ctx. Prec. | Likert \(\bar{x}\) | % rank 1 | \(T_{comp}\) | \(T_{inf}\) | \(\Delta C\) | N flags |
|---------|--------------|--------------|------------|-----------|------------|--------------------|----------|--------------|-------------|--------------|---------|
| identity | 0 | — | 0 | — | — | — | — | — | — | 0 | — |
| truncate_chars | \((1-r)\times100\) | ragas | vs C0 | ragas | ragas | user_rating | forced_choice | t_comp | t_inf | \(C_0-C\) | count |
| llmlingua2 | ídem | ídem | ídem | ídem | ídem | ídem | ídem | ídem | ídem | ídem | ídem |

Celdas ARES / BERTScore / RAGChecker se agregan **solo** si hay motor
real y (para las dos últimas) `gold_answer`. No inventar columnas
llenas de `pending` como si fueran resultados.

---

## Campos que C5 puede sumar sin romper el esquema

- `seed`, `judge_model`, `judge_tokens_in/out` (overhead del evaluador)
- `tester_id` (anónimo) para Likert
- `kb_hash` por PDF además del snapshot
- `adaptive_retrieval` si algún día se experimenta el router

Hasta entonces, el mínimo para porcentajes honestos es: **ids + tokens
pre/post + tiempos partidos + rating + ragas no-pending**.
