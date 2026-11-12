# Streaming A/B — `POST /v1/compare/stream`

Guía para **implementar** el endpoint SSE en el prototipo (FastAPI).  
El portafolio ya consume este contrato vía `POST /api/playground/compare/stream` (ver espejo en el repo Portafolio: `Front-End/server/ELMISIO-COMPARE-STREAM.md`).

Hoy existe `POST /v1/compare` (JSON de una sola respuesta). Este documento define el stream equivalente para que el front pinte texto **a medida que llega**.

---

## 1. Objetivo

Misma semántica que `/v1/compare`:

1. Una pregunta.
2. Un solo retrieve S4 compartido.
3. Hasta 3 técnicas en paralelo (A/B/C).
4. Respuestas **ciegas** (sin `technique_id` hasta revelar).
5. Métricas de brazos al final (o tras choice), no mezcladas en el texto.

La diferencia: en vez de un `CompareResponse` JSON al cerrar, se emiten **eventos SSE** mientras corre el pipeline y mientras el LLM genera cada brazo.

---

## 2. Endpoint

| | |
| --- | --- |
| Método | `POST` |
| Ruta | `/v1/compare/stream` |
| Prefijo público típico | `/api` → URL completa `…/api/v1/compare/stream` |
| Request `Content-Type` | `application/json` |
| Response `Content-Type` | `text/event-stream; charset=utf-8` |
| Headers response | `Cache-Control: no-cache, no-transform` · `Connection: keep-alive` · `X-Accel-Buffering: no` (nginx) |

### Body (igual que `CompareRequest`)

```json
{
  "question": "¿Qué trámites puedo hacer en la ATM?",
  "techniques": ["identity", "rerank_then_truncate"],
  "message": "",
  "history": [],
  "conversation_id": null,
  "user_id": 1,
  "participant_id": null
}
```

Reglas (mismas que hoy):

- Hace falta `question` o `message` no vacío.
- `techniques`: 1 a 3 ids del catálogo.
- El retrieve S4 se hace **una** vez; cada técnica comprime/genera sobre el mismo `C_ret`.

### Qué **no** debe hacer este endpoint

- No disparar RAGAS en vivo en el stream (caro, ~45 s).
- No revelar `technique_id` dentro de `answer_delta` / `answer_done` (rompe el A/B a ciegas).
- No bufferizar toda la generación para mandar un solo evento al final (eso ya lo cubre `/v1/compare`).

---

## 3. Formato SSE (wire)

Cada evento:

```
event: <nombre>
data: <json en una línea>

```

(línea en blanco = fin del evento).  
`data` siempre es JSON. Un evento = un objeto.

### Eventos que el lab **envía**

| `event` | `data` (schema) | Cuándo | Obligatorio |
| --- | --- | --- | --- |
| `phase` | `{ "id": "S1"\|"S2"\|…, "title": "…" }` | Progreso de pipeline (filtro, retrieve, compresión, LLM) | recomendado |
| `answer_delta` | `{ "label": "A"\|"B"\|"C", "delta": "texto parcial" }` | Cada chunk de tokens del LLM de ese brazo | **sí** (modo context) |
| `answer_done` | `{ "label": "A"\|"B"\|"C", "answer": "texto completo" }` | Cierra el brazo; el cliente puede corregir el acumulado | **sí** |
| `meta` | ver abajo | Tras generar (y opcionalmente tras armar arms) | **sí** |
| `done` | `{ "ok": true }` | Fin limpio del stream | **sí** |
| `error` | `{ "message": "…", "code": "…" }` | Fallo; después conviene `done` con `ok: false` | si falla |

#### `meta` (mínimo)

```json
{
  "mode": "context",
  "conversation_id": 12345,
  "question": "¿Qué trámites…?",
  "intent": "tramite",
  "technique_count": 2,
  "arms": []
}
```

- Modo `simple` (chitchat / sin contexto): en vez de A/B, se puede streamear un solo brazo `A` o usar `answer_delta` con label `A` y en `meta` poner `"mode": "simple"` + `reply` opcional.
- `arms`: lista de métricas **sin romper ceguera en el texto**. El portafolio las muestra recién cuando el usuario elige (igual que hoy tras `/v1/compare/choice`).

#### `arms[]` (campos que el portafolio ya entiende)

Alias aceptados (el proxy normaliza):

| Campo canónico (lab hoy) | Alias portafolio |
| --- | --- |
| `label` | `label` |
| `technique_id` | `technique_id` |
| `tokens_received` | `tokens_pre` |
| `tokens_reduced_to` | `tokens_post` |
| `reduce_ms` | `t_comp_ms` |
| `llm_ms` | `t_inf_ms` |

Opcional: `tokens_in`, `tokens_out`, `latency_ms`, `compression_ratio`, costos, etc. (el portafolio puede ignorarlos).

> Si preferís no mandar `arms` en el stream (para no filtrar técnica antes del voto), mandá `arms: []` en `meta` y dejá que el cliente llame después a `POST /v1/compare/choice` como ahora. El portafolio ya soporta ambos caminos.

---

## 4. Orden recomendado de eventos

```
phase S1 (normalizar / filtro)
phase S2 (retrieve S4)          ← una sola vez
phase S3 (comprimir A)
answer_delta A …
answer_delta A …
answer_done  A
phase S3 (comprimir B)          ← o en paralelo: intercalar deltas A/B
answer_delta B …
answer_done  B
meta  { conversation_id, mode, arms? }
done  { ok: true }
```

**Paralelo:** si A y B generan a la vez, intercalá `answer_delta` con distinto `label`. El cliente acumula por label.

**Serie:** más simple de implementar al principio (A completo, luego B). El contrato lo admite.

---

## 5. Cómo construirlo en FastAPI (esqueleto)

```python
from fastapi.responses import StreamingResponse
import json

def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

@router.post("/v1/compare/stream")
async def compare_stream(body: CompareRequest):
    async def gen():
        yield _sse("phase", {"id": "S1", "title": "Normalizar pregunta"})
        # 1) filter_message / mode
        # 2) S4 retrieve una vez
        yield _sse("phase", {"id": "S2", "title": "Recuperar fragmentos"})
        # 3) por cada técnica (o en paralelo con colas):
        yield _sse("phase", {"id": "S4", "title": "Generar respuestas"})
        async for chunk in llm_stream(...):  # streamear el cliente LLM
            yield _sse("answer_delta", {"label": "A", "delta": chunk})
        yield _sse("answer_done", {"label": "A", "answer": full_a})
        # … brazo B …
        yield _sse("meta", {
            "mode": "context",
            "conversation_id": conv_id,
            "question": body.text,
            "technique_count": len(body.techniques),
            "arms": arms_stats,  # o []
        })
        yield _sse("done", {"ok": True})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
```

Notas de implementación:

1. Reutilizá la lógica de `http/compare.py` (mismo S4, mismas técnicas, misma persistencia).
2. El LLM tiene que exponerse en modo stream (Groq/OpenAI/Anthropic ya lo soportan); hoy el compare espera el completion entero.
3. Persistí `conversation_id` y respuestas al terminar (o al cerrar cada `answer_done`) para que `/v1/compare/choice` siga funcionando.
4. Timeouts: el proxy del portafolio corta a **120 s**.

---

## 6. Qué recibe / qué envía (resumen)

```
Cliente (portafolio u otro)
   │  POST JSON CompareRequest
   │  Accept: text/event-stream
   ▼
API  /v1/compare/stream
   │  event:phase / answer_delta / answer_done / meta / done|error
   ▼
Cliente acumula por label → UI A/B → (opcional) POST /v1/compare/choice
```

| Dirección | Contenido |
| --- | --- |
| **Entrada** | JSON `CompareRequest` (question/message + techniques[1..3]) |
| **Salida** | Flujo SSE con eventos de la tabla §3 |
| **Errores HTTP** | 422 validación (antes de abrir stream). Una vez abierto el stream, fallos → evento `error` + `done.ok=false` |

---

## 7. Compatibilidad

| Endpoint | Estado |
| --- | --- |
| `POST /v1/compare` | Se mantiene (lab Angular, scripts, tests). |
| `POST /v1/compare/stream` | Nuevo; mismo input, salida SSE. |
| `POST /v1/compare/choice` | Igual; revela `arms` tras el voto. |

Si `/v1/compare/stream` no existe o no es SSE, el **proxy del portafolio** llama a `/v1/compare` y **sintetiza** deltas (typewriter). Eso es solo fallback de UX; no sustituye el stream real.

---

## 8. Checklist de aceptación

- [ ] `curl -N -H Accept:text/event-stream` muestra `answer_delta` antes de terminar.
- [ ] Dos técnicas → labels `A` y `B` sin `technique_id` en deltas.
- [ ] `meta.conversation_id` permite `/v1/compare/choice`.
- [ ] Nginx/NPM no bufferea (`X-Accel-Buffering: no`, proxy buffering off).
- [ ] Tests: al menos un test que lea 2–3 eventos del stream (mock LLM).

---

## 9. Espejo en el portafolio

Consumo y proxy: repo **Portafolio** → `Front-End/server/ELMISIO-COMPARE-STREAM.md`.  
Front Angular: `PlaygroundComponent` → `fetch('/api/playground/compare/stream')`.
