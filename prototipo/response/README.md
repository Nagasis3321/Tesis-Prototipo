# Módulo de respuesta al usuario

Convierte la salida del orquestador (`LabeledApiBundle`) en la estructura que
muestra la UI de evaluación comparativa del prototipo.

La evaluación es **ciega**: el usuario valora sin ver el nombre de la técnica.
El DTO `UserFacingTrial` **sí** guarda `technique_id` para el análisis
posterior. `to_display_dict(..., reveal_technique=False)` lo oculta.

No implementa ARES ni RAGAS: usa `AutomatedScores.pending()` de
`prototipo.core.trials`.

## Firmas públicas

```python
from prototipo.response import (
    build_user_facing_response,
    apply_user_rating,
    attach_automated_scores,
    to_display_dict,
    build_user_facing_response_from_orchestrator,
)

build_user_facing_response(bundle: LabeledApiBundle) -> UserFacingResponse
apply_user_rating(response, technique_id: str, rating: float) -> UserFacingResponse
attach_automated_scores(response, technique_id, *, ares=None, adaptive_retrieval=None, ragas=None) -> UserFacingResponse
to_display_dict(response, *, reveal_technique: bool = False) -> dict
```

`build_user_facing_response_from_orchestrator(*args, **kwargs)` encadena
`prototipo.orchestration.run_labeled_api_calls` si está disponible; si no,
lanza `ImportError`.

Likert: `rating` debe estar en `[1, 5]`; si no, `ValueError`.

## Campos por trial (`UserFacingTrial`)

| Campo | Tipo | Qué es |
|-------|------|--------|
| `technique_id` | `str` | Id interno de la técnica. En el DTO; no en la UI ciega. |
| `order` | `int` | Orden de presentación (no implica ranking). |
| `user_message` | `str` | Mensaje actual del usuario (`UserMessage.text`). |
| `history` | `list[ChatTurn]` | Historial previo al turno actual. |
| `compressed_context` | `str` | Texto comprimido **enviado** al LLM (`ReducedContext.as_text()`), no el `CandidateSet` crudo. |
| `answer` | `str` | Respuesta del LLM (`LlmResult.text`). |
| `user_rating` | `Optional[float]` | `None` hasta que el usuario valore; Likert 1–5 después. |
| `tokens_in` | `Optional[int]` | Tokens de entrada (`llm.tokens_in`, fallback `prompt.token_estimate`). |
| `tokens_out` | `Optional[int]` | Tokens de salida (`llm.tokens_out`). |
| `latency_ms` | `int` | Tiempo de respuesta de la API (`llm.latency_ms`). |
| `automated_scores` | `AutomatedScores` | Placeholders pending: ARES, políticas adaptativas, RAGAS. |
| `extras` | `dict` | Interno: `method_id`, `warnings` del `ReducedContext`, `conversation_id`. No se serializa en la UI ciega. |

`UserFacingResponse` agrupa `conversation_id`, `user_id` y la lista `trials`
(una por `LabeledApiResult`, mismo orden).

### Valoración automática (`automated_scores`)

Placeholders; no se llaman APIs.

- **ARES** (Saad-Falcon et al., 2024): `context_relevance`, `answer_faithfulness`, `answer_relevance`.
- **Políticas adaptativas de recuperación**: Self-RAG (Asai et al., 2024) y Adaptive-RAG (Jeong et al., 2024).
- **RAGAS** (complemento del anteproyecto): `faithfulness`, `answer_relevancy`, `context_precision`.

`attach_automated_scores` pisa solo las ramas que reciba; el resto sigue `pending`.

## Ejemplo de `to_display_dict` (ciego)

```json
{
  "conversation_id": 42,
  "user_id": 7,
  "trials": [
    {
      "order": 0,
      "user_message": "¿Cuál es el horario de inscripción?",
      "history": [
        {"role": "user", "content": "Hola"},
        {"role": "assistant", "content": "¿En qué te ayudo?"}
      ],
      "compressed_context": "Inscripciones de 8 a 14.",
      "answer": "De 8 a 14.",
      "user_rating": null,
      "tokens_in": 50,
      "tokens_out": 12,
      "latency_ms": 120,
      "automated_scores": {
        "ares": {
          "status": "pending",
          "source": "saadfalcon2024ares",
          "context_relevance": null,
          "answer_faithfulness": null,
          "answer_relevance": null
        },
        "adaptive_retrieval": {
          "status": "pending",
          "source": ["asai2024selfrag", "jeong2024adaptive"],
          "policy": null,
          "self_rag_retrieve": null
        },
        "ragas": {
          "status": "pending",
          "source": "es2024ragas",
          "faithfulness": null,
          "answer_relevancy": null,
          "context_precision": null
        }
      }
    }
  ]
}
```

Con `reveal_technique=True` cada trial incluye `"technique_id": "truncate_chars"`.
