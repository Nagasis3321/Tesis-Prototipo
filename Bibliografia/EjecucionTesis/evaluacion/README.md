# Evaluación — inventario (base para C5)

Esto **no** es el protocolo experimental. Es la **base de inventario** de
herramientas y datos para testear respuestas del prototipo comparativo
(hasta 3 técnicas, ficha ciega, Likert `null` hasta votar).

C5 convertirá este material en protocolo (N, seeds, gold, ciego vs
revelado, umbrales definitivos). No cerrar C5 con estos archivos.

## Por qué existe esta carpeta

El anteproyecto pide, en S7, medir si la reducción de tokens (S5) dañó
la respuesta: RAGAS (Faithfulness, Answer Relevancy, Context Precision),
overhead (tokens / latencia / \(\Delta C\)), Likert y blind A/B.

V20 suma ARES, BERTScore y RAGChecker como auditoría complementaria.

El prototipo **ya tiene el enchufe** y **nadie lo llena**:

| Pieza | Estado real (2026-08-15) |
|-------|--------------------------|
| `AutomatedScores.pending()` en `prototipo/core/trials.py` | Placeholders ARES / adaptive_retrieval / RAGAS con `status: pending` y scores `None`. |
| `UserFacingTrial` | Conserva `technique_id` para análisis; la UI ciega lo oculta. `user_rating` nace `None`. Tokens/latencia de **S6** sí se copian. |
| `attach_automated_scores` | Existe el gancho; ningún evaluador lo llama en el flujo compare. |
| `adapters/ragas/observer.py` | En `RUN_FINISHED` puntúa con el engine configurado y opcionalmente persiste JSONL. |
| ARES | **No está integrado.** Solo el dict pending con `source: saadfalcon2024ares`. No hay adapter, no hay PPI, no hay checkpoints. |
| BERTScore / RAGChecker | Citados en V20 y en el mapa de puertos (`Observer`). Sin código de scoring. |

Conclusión para la tesis: se puede **comparar técnicas en paralelo**,
mostrar fichas ciegas y **registrar** el análisis no humano (JSONL +
`metrics_json.ragas`). El motor RAGAS real se activa con
`PROTOTIPO_RAGAS_ENGINE=library` (extra `ragas`); en CI el default es
`skip`/`stub` sin inventar scores de paper.

El contrato vive en `prototipo/evaluation/non_human/`. Consulta:
`GET /v1/lab/metrics/non-human`.

## Qué hay acá

| Archivo | Contenido |
|---------|-----------|
| [`herramientas.md`](herramientas.md) | RAGAS, ARES, BERTScore, RAGChecker, Likert ciego: qué miden, input, costo, Groq caja negra, URL oficial verificada. |
| [`datos-por-corrida.md`](datos-por-corrida.md) | Esquema JSONL persistible alineado a `trials.py` + campos que hoy se pierden. Para qué sirve cada uno en porcentajes comparativos. |
| [`alertas-fuera-de-rango.md`](alertas-fuera-de-rango.md) | Diseño (no código) de umbrales ejemplo → flag en el informe. |
| [`visualizacion.md`](visualizacion.md) | Gráficos/tablas que harían falta. No implementa UI. |
| [`proxima-oleada.md`](proxima-oleada.md) | Cinco preguntas que C5 debe resolver. |

## Lecturas que alimentaron el inventario

- `Bibliografia/EjecucionTesis/00-glosario-pipeline.md` (S1–S7)
- `shared/anteproyecto/metodologia.md` (fases 3–4)
- `prototipo/core/trials.py`, `prototipo/response/user_response.py`
- `prototipo/adapters/ragas/observer.py`
- Fichas: `saadfalcon2024ares.md`, `zhang2020bertscore.md`, `ru2024ragchecker.md`
- URLs oficiales verificadas en agosto 2026 (ver cada ficha de herramienta)

Regla de honestidad
No afirmar que ARES “ya corre”. RAGAS **sí tiene motor modular**; sin
`PROTOTIPO_RAGAS_ENGINE=library` (+ juez) los scores quedan `skipped`,
no se rellenan con ceros fingidos.
