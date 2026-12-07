# C5 — Protocolo experimental (preparación; sin ejecutar OE5 aún)

Define cómo se medirá el experimento. La **ejecución** (OE5), el análisis cruzado (OE6) y la propuesta final (OE7) quedan fuera de este documento de diseño.

## Participantes

- **N** objetivo: definir antes de abrir la campaña (p. ej. 5–10 testers).
- Registro vía lab identify; sesión con progreso Chat → Resumen → Cierre.

## Preguntas gold

- Set fijo de preguntas (mismos textos para todos).
- Rotación entre testers si el protocolo de campaña lo exige (`gold` obligatorias).
- Incluir al menos un caso por organismo crítico (EMSA, ATM, Madariaga, RENAPER, boleto).

## Técnicas fijas (terna)

Congeladas en [C3-inclusion-descarte.md](C3-inclusion-descarte.md). Siempre:

1. Mismo retrieve S4 (soft-route duro + filtro rivales).
2. Hasta 3 brazos S5 en paralelo.
3. LLM de runtime (Gemini) con fallback extractivo documentado.

## Métricas a recolectar

| Familia | Campos |
|---------|--------|
| Elección | `compare_choice`, `win_rate` |
| Likert | escalas del lab (fidelidad, fluidez, etc.) |
| Volumen | `tokens_received`, `tokens_reduced_to`, `tokens_cut`, `tokens_in`/`out` LLM |
| Tiempo | `retrieve_ms` (compartido), `reduce_ms`, `llm_ms`, `answer_from_t0_ms` |
| RAGAS | fidelity / relevancy / etc. cuando el barrido esté habilitado |
| Contexto | `retrieved_context`, `compressed_context_raw`, `compressed_context` |

## Criterios de cierre de una corrida

- Mínimo de preguntas gold respondidas por tester.
- Sin brazos con labels A/A/A (etiquetado A/B/C válido).
- Si Gemini falla: registrar `llm_fallback` y no mezclar con tiempos de API externa.
- Cache S4 invalidado al cambiar política (`TESIS_S4_POLICY_VER`).

## Precondiciones de calidad de contexto (FASE 1 RAG)

Antes de abrir OE5:

- Pregunta EMSA: RAG post-filtro ≤4 chunks y del organismo.
- Las 3 técnicas ven el mismo `retrieved_context`.
- Rerank/summarization en library cuando el VPS lo permita.
