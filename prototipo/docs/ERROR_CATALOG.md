# Catálogo de errores del prototipo (QA)

Inventario exhaustivo de códigos de error que el sistema **debe** emitir con el contrato estructurado. Hoy la mayoría de fallos salen como `detail: string`; este documento define el contrato objetivo para testers y tesista.

## Contrato obligatorio

```json
{
  "detail": {
    "code": "AUTH_LOGIN_BAD_CREDENTIALS",
    "message": "Usuario o contraseña incorrectos.",
    "where": "POST /v1/auth/login",
    "hint": "Verificá usuario y contraseña de administrador."
  }
}
```

- El **HTTP status** viaja aparte (401, 403, 404, 409, 422, 500, 503, 502, o `0` en errores solo-cliente).
- En UI, el usuario debe ver al menos: **mensaje + código** (p. ej. `Usuario o contraseña incorrectos. [AUTH_LOGIN_BAD_CREDENTIALS]`).
- Módulo de referencia (constantes): `prototipo/core/error_catalog.py`.

**Total de códigos en este catálogo: 90** (fuente de verdad: `len(ALL_ERRORS)` en `error_catalog.py`).

En UI el texto preferido es **mensaje + hint (si aporta) + código**, p. ej.  
`Esta operación no acepta ese método HTTP. Usá el flujo de la app… [HTTP_METHOD_NOT_ALLOWED]`.  
No mostrar textos opacos del framework (`Method Not Allowed`, `Error interno del servidor`) sin recodificar.

---

## Cómo informar un error (guía para testers)

1. Anotar **HTTP status**, **code**, **message** del JSON, URL/vista y pasos de reproducción.
2. Pegar captura o copia del texto en pantalla (debe incluir el código).
3. Si `detail` sigue siendo string plano → marcar gap: *sin código estructurado*.
4. Si el mensaje UI no muestra el código → marcar gap: *UI no propaga code*.

---

## 1. Autenticación administrador

### AUTH_LOGIN_MISSING_FIELDS
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_LOGIN_MISSING_FIELDS` |
| **http_status** | 401 |
| **message** | Hacen falta usuario y contraseña. |
| **where** | `POST /v1/auth/login` |
| **trigger** | Enviar login con `username` o `password` vacío. |
| **ui_message** | `Hacen falta usuario y contraseña. [AUTH_LOGIN_MISSING_FIELDS]` |

### AUTH_LOGIN_BAD_CREDENTIALS
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_LOGIN_BAD_CREDENTIALS` |
| **http_status** | 401 |
| **message** | Usuario o contraseña incorrectos. |
| **where** | `POST /v1/auth/login` |
| **trigger** | Usuario o contraseña que no coinciden con el admin configurado. |
| **ui_message** | `Usuario o contraseña incorrectos. [AUTH_LOGIN_BAD_CREDENTIALS]` |

### AUTH_LOGIN_ADMIN_NOT_CONFIGURED
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_LOGIN_ADMIN_NOT_CONFIGURED` |
| **http_status** | 503 |
| **message** | Administración no configurada: falta TESIS_ADMIN_PASSWORD. |
| **where** | `POST /v1/auth/login` |
| **trigger** | Arrancar API sin `TESIS_ADMIN_PASSWORD` ni hash e intentar login. |
| **ui_message** | `Administración no configurada: falta TESIS_ADMIN_PASSWORD. [AUTH_LOGIN_ADMIN_NOT_CONFIGURED]` |

### AUTH_JWT_SECRET_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_JWT_SECRET_MISSING` |
| **http_status** | 503 |
| **message** | Falta TESIS_JWT_SECRET (mínimo 16 caracteres). |
| **where** | `POST /v1/auth/login`, refresh, emisión JWT |
| **trigger** | `.env` sin `TESIS_JWT_SECRET` (o &lt; 16 chars) al firmar/validar JWT. |
| **ui_message** | `Falta TESIS_JWT_SECRET (mínimo 16 caracteres). [AUTH_JWT_SECRET_MISSING]` |

### AUTH_TOKEN_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_TOKEN_MISSING` |
| **http_status** | 401 |
| **message** | Hace falta iniciar sesión de administrador. |
| **where** | Rutas admin (`/v1/lab` admin) vía `require_admin` |
| **trigger** | Llamar `GET /v1/lab/stats` sin header `Authorization: Bearer`. |
| **ui_message** | `Hace falta iniciar sesión de administrador. [AUTH_TOKEN_MISSING]` |

### AUTH_TOKEN_INVALID
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_TOKEN_INVALID` |
| **http_status** | 401 |
| **message** | Token inválido. |
| **where** | `decode_jwt` / `require_access` / refresh |
| **trigger** | Bearer malformado, firma incorrecta o `typ` distinto al esperado. |
| **ui_message** | `Token inválido. [AUTH_TOKEN_INVALID]` |

### AUTH_SESSION_EXPIRED
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_SESSION_EXPIRED` |
| **http_status** | 401 |
| **message** | La sesión expiró. Volvé a ingresar. |
| **where** | `decode_jwt` (claim `exp`) |
| **trigger** | Usar access token tras &gt;15 min sin refresh exitoso. |
| **ui_message** | `La sesión expiró. Volvé a ingresar. [AUTH_SESSION_EXPIRED]` |

### AUTH_REFRESH_INVALID
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_REFRESH_INVALID` |
| **http_status** | 401 |
| **message** | El refresco ya no es válido. Iniciá sesión de nuevo. |
| **where** | `POST /v1/auth/refresh` |
| **trigger** | Reusar refresh ya rotado/revocado o de otro admin. |
| **ui_message** | `El refresco ya no es válido. Iniciá sesión de nuevo. [AUTH_REFRESH_INVALID]` |

### AUTH_REFRESH_EXPIRED
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_REFRESH_EXPIRED` |
| **http_status** | 401 |
| **message** | El refresco expiró. Iniciá sesión de nuevo. |
| **where** | `POST /v1/auth/refresh` |
| **trigger** | Refresh con TTL vencido (~7 días). |
| **ui_message** | `El refresco expiró. Iniciá sesión de nuevo. [AUTH_REFRESH_EXPIRED]` |

### AUTH_REFRESH_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_REFRESH_MISSING` |
| **http_status** | 401 |
| **message** | Hace falta un refresh_token válido. |
| **where** | `POST /v1/auth/refresh` |
| **trigger** | Body sin `refresh_token` o vacío. |
| **ui_message** | `Hace falta un refresh_token válido. [AUTH_REFRESH_MISSING]` |

### AUTH_ME_UNAUTHORIZED
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_ME_UNAUTHORIZED` |
| **http_status** | 401 |
| **message** | Hace falta iniciar sesión de administrador. |
| **where** | `GET /v1/auth/me` |
| **trigger** | Pedir `/me` sin access válido. |
| **ui_message** | `Hace falta iniciar sesión de administrador. [AUTH_ME_UNAUTHORIZED]` |

### AUTH_LOGOUT_TOKEN_IGNORED
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_LOGOUT_TOKEN_IGNORED` |
| **http_status** | 200 |
| **message** | Sesión cerrada (refresh inválido ignorado). |
| **where** | `POST /v1/auth/logout` |
| **trigger** | Logout con refresh basura (hoy es silenciosamente OK). |
| **ui_message** | `Sesión cerrada. [AUTH_LOGOUT_TOKEN_IGNORED]` (opcional en UI) |

### AUTH_FRONTEND_SESSION_LOST
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_FRONTEND_SESSION_LOST` |
| **http_status** | 401 |
| **message** | Tu sesión de administrador ya no es válida. |
| **where** | `adminAuthInterceptor` + rutas `/administracion/*` |
| **trigger** | 401 en ruta admin y `tryRefresh()` falla → redirect a login. |
| **ui_message** | `Tu sesión de administrador ya no es válida. [AUTH_FRONTEND_SESSION_LOST]` |

### AUTH_FRONTEND_GUARD_BLOCKED
| Campo | Valor |
|--------|--------|
| **code** | `AUTH_FRONTEND_GUARD_BLOCKED` |
| **http_status** | 401 |
| **message** | No hay sesión de administrador activa. |
| **where** | `adminGuard` |
| **trigger** | Entrar a `/administracion/panel` sin tokens. |
| **ui_message** | Redirección a login; toast/banner: `No hay sesión de administrador activa. [AUTH_FRONTEND_GUARD_BLOCKED]` |

---

## 2. Identify / registro / DNI / exclusión

### LAB_IDENTIFY_MISSING_EMAIL_DNI
| Campo | Valor |
|--------|--------|
| **code** | `LAB_IDENTIFY_MISSING_EMAIL_DNI` |
| **http_status** | 400 |
| **message** | Hacen falta correo y DNI. |
| **where** | `POST /v1/lab/identify` / vista consentimiento |
| **trigger** | Identify sin email o sin DNI numérico. |
| **ui_message** | `Hacen falta correo y DNI. [LAB_IDENTIFY_MISSING_EMAIL_DNI]` |

### LAB_IDENTIFY_MISSING_NAME
| Campo | Valor |
|--------|--------|
| **code** | `LAB_IDENTIFY_MISSING_NAME` |
| **http_status** | 400 |
| **message** | Para registrarte hacen falta nombre y apellido. |
| **where** | `POST /v1/lab/identify` (`create=true`) |
| **trigger** | Registro nuevo sin `first_name`/`last_name`. |
| **ui_message** | `Para registrarte hacen falta nombre y apellido. [LAB_IDENTIFY_MISSING_NAME]` |

### LAB_IDENTIFY_EMAIL_DNI_CONFLICT
| Campo | Valor |
|--------|--------|
| **code** | `LAB_IDENTIFY_EMAIL_DNI_CONFLICT` |
| **http_status** | 409 |
| **message** | El correo y el DNI ya están asociados a registros distintos. |
| **where** | `POST /v1/lab/identify` (`create=true`) |
| **trigger** | Email de P1 + DNI de P2 en el mismo create. |
| **ui_message** | `El correo y el DNI ya están asociados a registros distintos. [LAB_IDENTIFY_EMAIL_DNI_CONFLICT]` |

### LAB_IDENTIFY_EXCLUDED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_IDENTIFY_EXCLUDED` |
| **http_status** | 403 |
| **message** | Ese registro está excluido del corte. |
| **where** | `POST /v1/lab/identify` |
| **trigger** | Identify de participante con `status=excluded`. |
| **ui_message** | `Ese registro está excluido del corte. [LAB_IDENTIFY_EXCLUDED]` |

### LAB_IDENTIFY_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `LAB_IDENTIFY_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No encontramos un participante con ese correo y DNI. |
| **where** | `POST /v1/lab/identify` (`create=false`) / consentimiento |
| **trigger** | Continuar sesión con par inexistente (hoy a veces no 404 explícito). |
| **ui_message** | `No encontramos un participante con ese correo y DNI. [LAB_IDENTIFY_NOT_FOUND]` |

### LAB_PROFILE_MISSING_NAME_DNI
| Campo | Valor |
|--------|--------|
| **code** | `LAB_PROFILE_MISSING_NAME_DNI` |
| **http_status** | 400 |
| **message** | Hacen falta nombre y DNI. |
| **where** | `POST /v1/lab/profile` |
| **trigger** | Guardar ficha sin nombre o DNI. |
| **ui_message** | `Hacen falta nombre y DNI. [LAB_PROFILE_MISSING_NAME_DNI]` |

### LAB_PROFILE_DNI_DUPLICATE
| Campo | Valor |
|--------|--------|
| **code** | `LAB_PROFILE_DNI_DUPLICATE` |
| **http_status** | 409 |
| **message** | Ese DNI ya está asociado a otro registro. |
| **where** | `POST /v1/lab/profile` |
| **trigger** | Cambiar DNI de ficha al de otro participante. |
| **ui_message** | `Ese DNI ya está asociado a otro registro. [LAB_PROFILE_DNI_DUPLICATE]` |

### LAB_PROFILE_INCOMPLETE_UI
| Campo | Valor |
|--------|--------|
| **code** | `LAB_PROFILE_INCOMPLETE_UI` |
| **http_status** | 400 |
| **message** | Completá nombre, DNI y todos los datos de muestra. |
| **where** | Vista `/ficha` (validación cliente) |
| **trigger** | Submit con campos demográficos incompletos. |
| **ui_message** | `Completá nombre, DNI y todos los datos de muestra. [LAB_PROFILE_INCOMPLETE_UI]` |

### LAB_PROFILE_SAVE_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_PROFILE_SAVE_FAILED` |
| **http_status** | 500 |
| **message** | No se pudo guardar la ficha. Intentá de nuevo. |
| **where** | Vista `/ficha` |
| **trigger** | Fallo de red o LabError al guardar perfil. |
| **ui_message** | `No se pudo guardar la ficha. Intentá de nuevo. [LAB_PROFILE_SAVE_FAILED]` |

### LAB_CONSENT_PARTICIPANT_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `LAB_CONSENT_PARTICIPANT_MISSING` |
| **http_status** | 404 |
| **message** | No hay un usuario con ese id. |
| **where** | `POST /v1/lab/consent` |
| **trigger** | Consent con `participant_id` inexistente. |
| **ui_message** | `No hay un usuario con ese id. [LAB_CONSENT_PARTICIPANT_MISSING]` |

### LAB_PARTICIPANT_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `LAB_PARTICIPANT_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay un usuario con ese id. |
| **where** | `assign` / `likert` / `compare` / `feedback` / `_require` |
| **trigger** | Operación de lab con id inventado. |
| **ui_message** | `No hay un usuario con ese id. [LAB_PARTICIPANT_NOT_FOUND]` |

### LAB_PROTOCOL_FROZEN
| Campo | Valor |
|--------|--------|
| **code** | `LAB_PROTOCOL_FROZEN` |
| **http_status** | 409 |
| **message** | El protocolo está congelado. |
| **where** | `PUT /v1/lab/protocol` |
| **trigger** | Editar protocolo tras `POST /v1/lab/protocol/freeze`. |
| **ui_message** | `El protocolo está congelado. [LAB_PROTOCOL_FROZEN]` |

### LAB_GOLD_PROMPT_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `LAB_GOLD_PROMPT_MISSING` |
| **http_status** | 400 |
| **message** | Hace falta la consulta gold. |
| **where** | `POST /v1/lab/gold` |
| **trigger** | Alta gold con `prompt` vacío. |
| **ui_message** | `Hace falta la consulta gold. [LAB_GOLD_PROMPT_MISSING]` |

### LAB_ASSIGN_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_ASSIGN_FAILED` |
| **http_status** | 500 |
| **message** | No se pudieron asignar las consultas. Recargá e intentá de nuevo. |
| **where** | Vista `/chat` / `POST /v1/lab/assign` |
| **trigger** | Fallo al sortear bloque gold/métodos. |
| **ui_message** | `No se pudieron asignar las consultas. Recargá e intentá de nuevo. [LAB_ASSIGN_FAILED]` |

---

## 3. Likert / feedback / rating

### LAB_LIKERT_OUT_OF_RANGE
| Campo | Valor |
|--------|--------|
| **code** | `LAB_LIKERT_OUT_OF_RANGE` |
| **http_status** | 400 |
| **message** | Utilidad y completitud van de 1 a 5. |
| **where** | `POST /v1/lab/likert` |
| **trigger** | Enviar utilidad=0 o completitud=6. |
| **ui_message** | `Utilidad y completitud van de 1 a 5. [LAB_LIKERT_OUT_OF_RANGE]` |

### LAB_FEEDBACK_OVERALL_OUT_OF_RANGE
| Campo | Valor |
|--------|--------|
| **code** | `LAB_FEEDBACK_OVERALL_OUT_OF_RANGE` |
| **http_status** | 400 |
| **message** | El puntaje global va de 1 a 5. |
| **where** | `POST /v1/lab/feedback` |
| **trigger** | Feedback con `overall` fuera de [1,5]. |
| **ui_message** | `El puntaje global va de 1 a 5. [LAB_FEEDBACK_OVERALL_OUT_OF_RANGE]` |

### LAB_RATING_VALIDATION
| Campo | Valor |
|--------|--------|
| **code** | `LAB_RATING_VALIDATION` |
| **http_status** | 422 |
| **message** | El rating debe estar entre 1 y 5. |
| **where** | `POST /v1/chat/rating` |
| **trigger** | Body con `rating` fuera de rango (validación Pydantic). |
| **ui_message** | `El rating debe estar entre 1 y 5. [LAB_RATING_VALIDATION]` |

---

## 4. Chat

### CHAT_EMPTY_QUERY
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_EMPTY_QUERY` |
| **http_status** | 422 |
| **message** | Hace falta message o question no vacío. |
| **where** | `POST /v1/chat` |
| **trigger** | Chat sin `message` ni `question`. |
| **ui_message** | `Hace falta message o question no vacío. [CHAT_EMPTY_QUERY]` |

### CHAT_UNKNOWN_METHOD
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_UNKNOWN_METHOD` |
| **http_status** | 400 |
| **message** | El método de compresión no está en el catálogo externo. |
| **where** | `POST /v1/chat` |
| **trigger** | `method_id` inexistente (p. ej. `foo_bar`). |
| **ui_message** | `El método de compresión no está en el catálogo externo. [CHAT_UNKNOWN_METHOD]` |

### CHAT_UNKNOWN_SEQUENCE
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_UNKNOWN_SEQUENCE` |
| **http_status** | 400 |
| **message** | No hay una secuencia de compresión con ese nombre. |
| **where** | `POST /v1/chat` (`apply_method`) |
| **trigger** | Pedir secuencia YAML que no existe en disco. |
| **ui_message** | `No hay una secuencia de compresión con ese nombre. [CHAT_UNKNOWN_SEQUENCE]` |

### CHAT_GENERATION_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_GENERATION_FAILED` |
| **http_status** | 502 |
| **message** | No se pudieron generar las respuestas. |
| **where** | Vista `/chat` (modal opciones) / compare |
| **trigger** | Fallo al generar opciones multi-técnica sin detalle parseable. |
| **ui_message** | `No se pudieron generar las respuestas. [CHAT_GENERATION_FAILED]` |

### CHAT_API_ECHO_MODE
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_API_ECHO_MODE` |
| **http_status** | 200 |
| **message** | La API está en modo eco: no hay modelo externo. |
| **where** | Vista `/chat` (health `llm=echo`) |
| **trigger** | Health OK pero LLM = echo. |
| **ui_message** | `La API está en modo eco: no hay modelo externo. [CHAT_API_ECHO_MODE]` |

### CHAT_API_UNREACHABLE
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_API_UNREACHABLE` |
| **http_status** | 503 |
| **message** | No hay conexión con la API. |
| **where** | Vista `/chat` (`GET /v1/health`) |
| **trigger** | API apagada o URL incorrecta. |
| **ui_message** | `No hay conexión con la API. [CHAT_API_UNREACHABLE]` |

### CHAT_OPTIONS_EMPTY_QUERY_UI
| Campo | Valor |
|--------|--------|
| **code** | `CHAT_OPTIONS_EMPTY_QUERY_UI` |
| **http_status** | 400 |
| **message** | Hace falta una consulta. |
| **where** | Vista `/chat` (modal opciones) |
| **trigger** | Abrir generación de opciones con input vacío. |
| **ui_message** | `Hace falta una consulta. [CHAT_OPTIONS_EMPTY_QUERY_UI]` |

---

## 5. Comparación ciega

### COMPARE_EMPTY_QUERY
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_EMPTY_QUERY` |
| **http_status** | 422 |
| **message** | Hace falta message o question no vacío. |
| **where** | `POST /v1/compare` |
| **trigger** | Compare sin texto de consulta. |
| **ui_message** | `Hace falta message o question no vacío. [COMPARE_EMPTY_QUERY]` |

### COMPARE_TECHNIQUES_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_TECHNIQUES_MISSING` |
| **http_status** | 422 |
| **message** | Hace falta 1 a 3 techniques. |
| **where** | `POST /v1/compare` |
| **trigger** | `techniques: []` o solo strings vacíos. |
| **ui_message** | `Hace falta 1 a 3 techniques. [COMPARE_TECHNIQUES_MISSING]` |

### COMPARE_TECHNIQUES_TOO_MANY
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_TECHNIQUES_TOO_MANY` |
| **http_status** | 400 |
| **message** | Se pidieron demasiadas técnicas; el máximo es 3. |
| **where** | `POST /v1/compare` |
| **trigger** | Más de 3 técnicas (core `TooManyTechniquesError`). |
| **ui_message** | `Se pidieron demasiadas técnicas; el máximo es 3. [COMPARE_TECHNIQUES_TOO_MANY]` |

### COMPARE_TECHNIQUES_EMPTY_CORE
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_TECHNIQUES_EMPTY_CORE` |
| **http_status** | 400 |
| **message** | Hace falta al menos una técnica de compresión. |
| **where** | `POST /v1/compare` |
| **trigger** | Orquestador recibe lista vacía (`EmptyTechniquesError`). |
| **ui_message** | `Hace falta al menos una técnica de compresión. [COMPARE_TECHNIQUES_EMPTY_CORE]` |

### COMPARE_UNKNOWN_METHOD
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_UNKNOWN_METHOD` |
| **http_status** | 400 |
| **message** | El método de compresión no está en el catálogo externo. |
| **where** | `POST /v1/compare` |
| **trigger** | Technique id desconocido en el array. |
| **ui_message** | `El método de compresión no está en el catálogo externo. [COMPARE_UNKNOWN_METHOD]` |

### COMPARE_UNKNOWN_SEQUENCE
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_UNKNOWN_SEQUENCE` |
| **http_status** | 400 |
| **message** | No hay una secuencia de compresión con ese nombre. |
| **where** | `POST /v1/compare` |
| **trigger** | Secuencia inexistente en compare. |
| **ui_message** | `No hay una secuencia de compresión con ese nombre. [COMPARE_UNKNOWN_SEQUENCE]` |

### COMPARE_MODEL_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_MODEL_FAILED` |
| **http_status** | 502 |
| **message** | No se pudo generar la respuesta con el modelo. |
| **where** | `POST /v1/compare` |
| **trigger** | Excepción del LLM al armar ramas A/B/C. |
| **ui_message** | `No se pudo generar la respuesta con el modelo. [COMPARE_MODEL_FAILED]` |

### COMPARE_BUSY
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_BUSY` |
| **http_status** | 503 |
| **message** | Hay mucha demanda ahora. Probá de nuevo en unos minutos. |
| **where** | `POST /v1/compare` |
| **trigger** | Cupo CPU + cola de admisión (`TESIS_COMPARE_ADMIT_QUEUE`) llenos. |
| **ui_message** | `Hay mucha demanda ahora. Probá de nuevo en unos minutos. [COMPARE_BUSY]` |

### COMPARE_BLIND_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_BLIND_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay una comparación ciega para esa conversación o etiqueta. |
| **where** | `POST /v1/compare/choice` |
| **trigger** | Elegir A/B/C sin compare previo para ese `conversation_id`. |
| **ui_message** | `No hay una comparación ciega para esa conversación o etiqueta. [COMPARE_BLIND_NOT_FOUND]` |

### COMPARE_UI_NEED_QUERY_AND_TECHS
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_UI_NEED_QUERY_AND_TECHS` |
| **http_status** | 400 |
| **message** | Hace falta una consulta y al menos dos técnicas. |
| **where** | Vista `/comparacion` |
| **trigger** | Submit UI sin query o con &lt;2 técnicas. |
| **ui_message** | `Hace falta una consulta y al menos dos técnicas. [COMPARE_UI_NEED_QUERY_AND_TECHS]` |

### COMPARE_RUN_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `COMPARE_RUN_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay una corrida compare para esa conversación. |
| **where** | Research / auditoría compare |
| **trigger** | Pedir ficha de auditoría sin corrida previa. |
| **ui_message** | `No hay una corrida compare para esa conversación. [COMPARE_RUN_NOT_FOUND]` |

---

## 6. Research / métricas / auditoría / trazas

### RESEARCH_MODULE_PENDING
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_MODULE_PENDING` |
| **http_status** | 503 |
| **message** | Módulo de investigación pendiente. |
| **where** | Handlers research bajo `/v1/lab` |
| **trigger** | Pedir endpoints research cuando el módulo no está listo. |
| **ui_message** | `Módulo de investigación pendiente. [RESEARCH_MODULE_PENDING]` |

### RESEARCH_QUERY_NOT_OBJECT
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_QUERY_NOT_OBJECT` |
| **http_status** | 500 |
| **message** | La consulta de investigación no devolvió un objeto. |
| **where** | Research HTTP |
| **trigger** | Respuesta interna inesperada del módulo. |
| **ui_message** | `La consulta de investigación no devolvió un objeto. [RESEARCH_QUERY_NOT_OBJECT]` |

### RESEARCH_AUDIT_FICHA_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_AUDIT_FICHA_MISSING` |
| **http_status** | 404 |
| **message** | No hay ficha de auditoría para esa corrida. |
| **where** | GET ficha auditoría |
| **trigger** | Corrida sin ficha persistida. |
| **ui_message** | `No hay ficha de auditoría para esa corrida. [RESEARCH_AUDIT_FICHA_MISSING]` |

### RESEARCH_COMPARE_ID_REQUIRED
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_COMPARE_ID_REQUIRED` |
| **http_status** | 400 |
| **message** | Indicá compare_run_id o conversation_id. |
| **where** | GET audit research |
| **trigger** | Llamada sin ninguno de los dos ids. |
| **ui_message** | `Indicá compare_run_id o conversation_id. [RESEARCH_COMPARE_ID_REQUIRED]` |

### RESEARCH_QUERY_HASH_REQUIRED
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_QUERY_HASH_REQUIRED` |
| **http_status** | 400 |
| **message** | Indicá query_hash o query_id. |
| **where** | GET runs-by-query |
| **trigger** | Sin hash/id de consulta. |
| **ui_message** | `Indicá query_hash o query_id. [RESEARCH_QUERY_HASH_REQUIRED]` |

### RESEARCH_RUNS_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_RUNS_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay corridas para esa consulta. |
| **where** | GET runs-by-query |
| **trigger** | Query sin instancias asociadas. |
| **ui_message** | `No hay corridas para esa consulta. [RESEARCH_RUNS_NOT_FOUND]` |

### RESEARCH_RAGAS_INSTANCE_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `RESEARCH_RAGAS_INSTANCE_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay esa instancia RAGAS. |
| **where** | GET instancia RAGAS |
| **trigger** | `score_id` inventado. |
| **ui_message** | `No hay esa instancia RAGAS. [RESEARCH_RAGAS_INSTANCE_NOT_FOUND]` |

### LAB_METRICS_TECHNIQUE_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `LAB_METRICS_TECHNIQUE_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay métricas para la técnica indicada. |
| **where** | `GET /v1/lab/metrics/techniques/{method_id}` |
| **trigger** | method_id sin filas de métricas. |
| **ui_message** | `No hay métricas para la técnica indicada. [LAB_METRICS_TECHNIQUE_NOT_FOUND]` |

### LAB_METRICS_PARTICIPANT_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `LAB_METRICS_PARTICIPANT_NOT_FOUND` |
| **http_status** | 404 |
| **message** | No hay un usuario con ese id. |
| **where** | `GET /v1/lab/metrics/participants/{participant_id}` |
| **trigger** | Participante inexistente al pedir métricas. |
| **ui_message** | `No hay un usuario con ese id. [LAB_METRICS_PARTICIPANT_NOT_FOUND]` |

### LAB_TRACES_LOAD_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_TRACES_LOAD_FAILED` |
| **http_status** | 503 |
| **message** | No se pudieron cargar las trazas del laboratorio. |
| **where** | `GET /v1/lab/traces` / vista `/trazas` |
| **trigger** | Fallo store/auth al listar chats/trazas antiguos. |
| **ui_message** | `No se pudieron cargar las trazas del laboratorio. [LAB_TRACES_LOAD_FAILED]` |

### LAB_STATS_LOAD_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_STATS_LOAD_FAILED` |
| **http_status** | 503 |
| **message** | No se pudieron cargar las estadísticas. |
| **where** | `GET /v1/lab/stats|/bundle` / panel / hipótesis |
| **trigger** | Bundle admin caído (DB/auth/red). |
| **ui_message** | `No se pudieron cargar las estadísticas. [LAB_STATS_LOAD_FAILED]` |

### LAB_AUDIT_LOAD_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_AUDIT_LOAD_FAILED` |
| **http_status** | 503 |
| **message** | No se pudo cargar la auditoría. |
| **where** | `GET /v1/lab/data/audit` |
| **trigger** | Fallo al leer filas de auditoría. |
| **ui_message** | `No se pudo cargar la auditoría. [LAB_AUDIT_LOAD_FAILED]` |

### LAB_OPS_LOGS_UNAVAILABLE
| Campo | Valor |
|--------|--------|
| **code** | `LAB_OPS_LOGS_UNAVAILABLE` |
| **http_status** | 503 |
| **message** | No se pudieron cargar los logs de infraestructura (Loki). |
| **where** | `GET /v1/lab/ops-logs` / `GET /v1/lab/export/ops-logs*.csv` |
| **trigger** | Loki caído o `TESIS_LOKI_URL` ausente. |
| **ui_message** | `No se pudieron cargar los logs de infraestructura (Loki). [LAB_OPS_LOGS_UNAVAILABLE]` |

### LAB_HIPOTESIS_BOARD_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_HIPOTESIS_BOARD_FAILED` |
| **http_status** | 401 |
| **message** | No se pudo cargar el tablero. ¿Estás autenticada como admin? |
| **where** | Vista `/hipotesis` |
| **trigger** | Abrir tablero sin sesión admin. |
| **ui_message** | `No se pudo cargar el tablero. ¿Estás autenticada como admin? [LAB_HIPOTESIS_BOARD_FAILED]` |

### LAB_HIPOTESIS_INSPECT_NO_SCORE
| Campo | Valor |
|--------|--------|
| **code** | `LAB_HIPOTESIS_INSPECT_NO_SCORE` |
| **http_status** | 400 |
| **message** | Esa fila no tiene score_id para inspeccionar. |
| **where** | Vista `/hipotesis` |
| **trigger** | Inspeccionar fila sin `score_id`. |
| **ui_message** | `Esa fila no tiene score_id para inspeccionar. [LAB_HIPOTESIS_INSPECT_NO_SCORE]` |

### LAB_HIPOTESIS_INSPECT_FAILED
| Campo | Valor |
|--------|--------|
| **code** | `LAB_HIPOTESIS_INSPECT_FAILED` |
| **http_status** | 404 |
| **message** | No se pudo abrir la instancia. |
| **where** | Vista `/hipotesis` |
| **trigger** | GET instancia RAGAS falla. |
| **ui_message** | `No se pudo abrir la instancia. [LAB_HIPOTESIS_INSPECT_FAILED]` |

---

## 7. Seguridad IP e infraestructura

### SEC_IP_BLOCKED
| Campo | Valor |
|--------|--------|
| **code** | `SEC_IP_BLOCKED` |
| **http_status** | 403 |
| **message** | Acceso bloqueado. |
| **where** | Middleware `lab_request_guard` |
| **trigger** | Request desde IP en `lab_blocked_ips` (excepto health). |
| **ui_message** | `Acceso bloqueado. [SEC_IP_BLOCKED]` |

### SEC_IP_REQUIRED
| Campo | Valor |
|--------|--------|
| **code** | `SEC_IP_REQUIRED` |
| **http_status** | 400 |
| **message** | Hace falta una IP. |
| **where** | `POST /v1/lab/security/block` |
| **trigger** | Block con `ip` vacío. |
| **ui_message** | `Hace falta una IP. [SEC_IP_REQUIRED]` |

### SEC_IP_NOT_BLOCKED
| Campo | Valor |
|--------|--------|
| **code** | `SEC_IP_NOT_BLOCKED` |
| **http_status** | 404 |
| **message** | Esa IP no está bloqueada. |
| **where** | `DELETE /v1/lab/security/block/{ip}` |
| **trigger** | Unblock de IP que no está en la lista. |
| **ui_message** | `Esa IP no está bloqueada. [SEC_IP_NOT_BLOCKED]` |

### INFRA_DB_DOWN
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_DB_DOWN` |
| **http_status** | 503 |
| **message** | La base de datos del laboratorio no responde. |
| **where** | `GET /v1/health` (`db_ok=false`) / store |
| **trigger** | Postgres/SQLite caído o URL incorrecta. |
| **ui_message** | `La base de datos del laboratorio no responde. [INFRA_DB_DOWN]` |

### INFRA_CACHE_DOWN
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_CACHE_DOWN` |
| **http_status** | 503 |
| **message** | La caché no está disponible. |
| **where** | `GET /v1/health` (`cache_ok=false`) |
| **trigger** | Cache backend sin ping. |
| **ui_message** | `La caché no está disponible. [INFRA_CACHE_DOWN]` |

### INFRA_REDIS_DOWN
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_REDIS_DOWN` |
| **http_status** | 503 |
| **message** | Redis no está disponible. |
| **where** | `GET /v1/health` (`redis_ok=false`) |
| **trigger** | Redis down con backend redis. |
| **ui_message** | `Redis no está disponible. [INFRA_REDIS_DOWN]` |

### INFRA_HEALTH_UNREACHABLE
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_HEALTH_UNREACHABLE` |
| **http_status** | 503 |
| **message** | No se pudo consultar el estado del servicio. |
| **where** | Cliente health |
| **trigger** | Timeout/conexión rechazada a `/v1/health`. |
| **ui_message** | `No se pudo consultar el estado del servicio. [INFRA_HEALTH_UNREACHABLE]` |

### INFRA_KB_MISSING
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_KB_MISSING` |
| **http_status** | 503 |
| **message** | No hay base de conocimiento disponible en el runtime. |
| **where** | Pipeline S3/S4 / `KnowledgeBaseMissingError` |
| **trigger** | Imagen sin `base_conocimiento_resumido/`. |
| **ui_message** | `No hay base de conocimiento disponible en el runtime. [INFRA_KB_MISSING]` |

### INFRA_UNSUPPORTED_REPRESENTATION
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_UNSUPPORTED_REPRESENTATION` |
| **http_status** | 400 |
| **message** | Representación no soportada por el cliente LLM. |
| **where** | S6 / adapters |
| **trigger** | Enviar EMBEDDINGS a un cliente que solo acepta texto. |
| **ui_message** | `Representación no soportada por el cliente LLM. [INFRA_UNSUPPORTED_REPRESENTATION]` |

### INFRA_UNKNOWN_COMPONENT
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_UNKNOWN_COMPONENT` |
| **http_status** | 500 |
| **message** | Componente de pipeline no registrado. |
| **where** | `Registry.build_pipeline` |
| **trigger** | Config YAML con gate/retriever/llm desconocido. |
| **ui_message** | `Componente de pipeline no registrado. [INFRA_UNKNOWN_COMPONENT]` |

### INFRA_REQUIRES_QUERY
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_REQUIRES_QUERY` |
| **http_status** | 400 |
| **message** | La técnica requiere una consulta de usuario. |
| **where** | `RequiresQueryError` |
| **trigger** | Reducer `requires_query` sin Query. |
| **ui_message** | `La técnica requiere una consulta de usuario. [INFRA_REQUIRES_QUERY]` |

---

## 8. Validación 422 y red frontend

### VAL_REQUEST_BODY_INVALID
| Campo | Valor |
|--------|--------|
| **code** | `VAL_REQUEST_BODY_INVALID` |
| **http_status** | 422 |
| **message** | El cuerpo de la solicitud no cumple el esquema. |
| **where** | Cualquier `/v1/*` (RequestValidationError) |
| **trigger** | Tipos incorrectos, campos faltantes, JSON mal formado a nivel FastAPI. |
| **ui_message** | `El cuerpo de la solicitud no cumple el esquema. [VAL_REQUEST_BODY_INVALID]` |

### VAL_COMPARE_MAX_TECHNIQUES
| Campo | Valor |
|--------|--------|
| **code** | `VAL_COMPARE_MAX_TECHNIQUES` |
| **http_status** | 422 |
| **message** | Como máximo 3 techniques. |
| **where** | `POST /v1/compare` (validator) |
| **trigger** | Más de 3 techniques en el body (validación Pydantic). |
| **ui_message** | `Como máximo 3 techniques. [VAL_COMPARE_MAX_TECHNIQUES]` |

### FE_NETWORK_ERROR
| Campo | Valor |
|--------|--------|
| **code** | `FE_NETWORK_ERROR` |
| **http_status** | 0 |
| **message** | Error de red al hablar con la API. |
| **where** | Angular `HttpClient` (cualquier vista) |
| **trigger** | Offline, CORS, DNS, contenedor caído (status 0). |
| **ui_message** | `Error de red al hablar con la API. [FE_NETWORK_ERROR]` |

### FE_TIMEOUT
| Campo | Valor |
|--------|--------|
| **code** | `FE_TIMEOUT` |
| **http_status** | 0 |
| **message** | La solicitud a la API superó el tiempo de espera. |
| **where** | Angular timeout |
| **trigger** | Compare/chat con LLM que no responde a tiempo. |
| **ui_message** | `La solicitud a la API superó el tiempo de espera. [FE_TIMEOUT]` |

---

## 9. Pasos del flujo participante

### FE_FLOW_BRIEFING_LOAD
| Campo | Valor |
|--------|--------|
| **code** | `FE_FLOW_BRIEFING_LOAD` |
| **http_status** | 503 |
| **message** | No se pudo cargar el briefing del participante. |
| **where** | Vista `/briefing` |
| **trigger** | Sin sesión identify/assign o bundle lab caído. |
| **ui_message** | `No se pudo cargar el briefing del participante. [FE_FLOW_BRIEFING_LOAD]` |

### FE_FLOW_FICHA_LOAD
| Campo | Valor |
|--------|--------|
| **code** | `FE_FLOW_FICHA_LOAD` |
| **http_status** | 503 |
| **message** | No se pudo cargar el paso de ficha. |
| **where** | Vista `/ficha` |
| **trigger** | Sin participante actual al entrar al paso. |
| **ui_message** | `No se pudo cargar el paso de ficha. [FE_FLOW_FICHA_LOAD]` |

### FE_FLOW_CHAT_LOAD
| Campo | Valor |
|--------|--------|
| **code** | `FE_FLOW_CHAT_LOAD` |
| **http_status** | 503 |
| **message** | No se pudo cargar el paso de chat. |
| **where** | Vista `/chat` |
| **trigger** | Fallo health/catálogo/prompts/assign. |
| **ui_message** | `No se pudo cargar el paso de chat. [FE_FLOW_CHAT_LOAD]` |

### FE_FLOW_COMPARE_LOAD
| Campo | Valor |
|--------|--------|
| **code** | `FE_FLOW_COMPARE_LOAD` |
| **http_status** | 503 |
| **message** | No se pudo cargar el paso de comparación. |
| **where** | Vista `/comparacion` |
| **trigger** | Sin corrida ciega o catálogo caído. |
| **ui_message** | `No se pudo cargar el paso de comparación. [FE_FLOW_COMPARE_LOAD]` |

### FE_FLOW_RESUMEN_LOAD
| Campo | Valor |
|--------|--------|
| **code** | `FE_FLOW_RESUMEN_LOAD` |
| **http_status** | 503 |
| **message** | No se pudo cargar el resumen de sesión. |
| **where** | Vista `/resumen` |
| **trigger** | Métricas de sesión o RAGAS no disponibles. |
| **ui_message** | `No se pudo cargar el resumen de sesión. [FE_FLOW_RESUMEN_LOAD]` |

### FE_CATALOG_FALLBACK
| Campo | Valor |
|--------|--------|
| **code** | `FE_CATALOG_FALLBACK` |
| **http_status** | 503 |
| **message** | No se pudo cargar el catálogo; se usa respaldo local. |
| **where** | `GET /v1/catalog` / vistas chat-comparación |
| **trigger** | Error al cargar catálogo (UI silencia con fallback). |
| **ui_message** | `No se pudo cargar el catálogo; se usa respaldo local. [FE_CATALOG_FALLBACK]` |

### FE_PROMPTS_FALLBACK
| Campo | Valor |
|--------|--------|
| **code** | `FE_PROMPTS_FALLBACK` |
| **http_status** | 503 |
| **message** | No se pudieron cargar los prompts; se usa respaldo local. |
| **where** | `GET /v1/prompts` / vista chat |
| **trigger** | Error al cargar prompts (UI silencia con fallback). |
| **ui_message** | `No se pudieron cargar los prompts; se usa respaldo local. [FE_PROMPTS_FALLBACK]` |

---

## Índice rápido por código

| # | code | status |
|---|------|--------|
| 1 | AUTH_LOGIN_MISSING_FIELDS | 401 |
| 2 | AUTH_LOGIN_BAD_CREDENTIALS | 401 |
| 3 | AUTH_LOGIN_ADMIN_NOT_CONFIGURED | 503 |
| 4 | AUTH_JWT_SECRET_MISSING | 503 |
| 5 | AUTH_TOKEN_MISSING | 401 |
| 6 | AUTH_TOKEN_INVALID | 401 |
| 7 | AUTH_SESSION_EXPIRED | 401 |
| 8 | AUTH_REFRESH_INVALID | 401 |
| 9 | AUTH_REFRESH_EXPIRED | 401 |
| 10 | AUTH_REFRESH_MISSING | 401 |
| 11 | AUTH_ME_UNAUTHORIZED | 401 |
| 12 | AUTH_LOGOUT_TOKEN_IGNORED | 200 |
| 13 | AUTH_FRONTEND_SESSION_LOST | 401 |
| 14 | AUTH_FRONTEND_GUARD_BLOCKED | 401 |
| 15 | LAB_IDENTIFY_MISSING_EMAIL_DNI | 400 |
| 16 | LAB_IDENTIFY_MISSING_NAME | 400 |
| 17 | LAB_IDENTIFY_EMAIL_DNI_CONFLICT | 409 |
| 18 | LAB_IDENTIFY_EXCLUDED | 403 |
| 19 | LAB_IDENTIFY_NOT_FOUND | 404 |
| 20 | LAB_PROFILE_MISSING_NAME_DNI | 400 |
| 21 | LAB_PROFILE_DNI_DUPLICATE | 409 |
| 22 | LAB_PROFILE_INCOMPLETE_UI | 400 |
| 23 | LAB_PROFILE_SAVE_FAILED | 500 |
| 24 | LAB_CONSENT_PARTICIPANT_MISSING | 404 |
| 25 | LAB_PARTICIPANT_NOT_FOUND | 404 |
| 26 | LAB_PROTOCOL_FROZEN | 409 |
| 27 | LAB_GOLD_PROMPT_MISSING | 400 |
| 28 | LAB_ASSIGN_FAILED | 500 |
| 29 | LAB_LIKERT_OUT_OF_RANGE | 400 |
| 30 | LAB_FEEDBACK_OVERALL_OUT_OF_RANGE | 400 |
| 31 | LAB_RATING_VALIDATION | 422 |
| 32 | CHAT_EMPTY_QUERY | 422 |
| 33 | CHAT_UNKNOWN_METHOD | 400 |
| 34 | CHAT_UNKNOWN_SEQUENCE | 400 |
| 35 | CHAT_GENERATION_FAILED | 502 |
| 36 | CHAT_API_ECHO_MODE | 200 |
| 37 | CHAT_API_UNREACHABLE | 503 |
| 38 | CHAT_OPTIONS_EMPTY_QUERY_UI | 400 |
| 39 | COMPARE_EMPTY_QUERY | 422 |
| 40 | COMPARE_TECHNIQUES_MISSING | 422 |
| 41 | COMPARE_TECHNIQUES_TOO_MANY | 400 |
| 42 | COMPARE_TECHNIQUES_EMPTY_CORE | 400 |
| 43 | COMPARE_UNKNOWN_METHOD | 400 |
| 44 | COMPARE_UNKNOWN_SEQUENCE | 400 |
| 45 | COMPARE_MODEL_FAILED | 502 |
| 46 | COMPARE_BUSY | 503 |
| 47 | COMPARE_BLIND_NOT_FOUND | 404 |
| 47 | COMPARE_UI_NEED_QUERY_AND_TECHS | 400 |
| 48 | COMPARE_RUN_NOT_FOUND | 404 |
| 49 | RESEARCH_MODULE_PENDING | 503 |
| 50 | RESEARCH_QUERY_NOT_OBJECT | 500 |
| 51 | RESEARCH_AUDIT_FICHA_MISSING | 404 |
| 52 | RESEARCH_COMPARE_ID_REQUIRED | 400 |
| 53 | RESEARCH_QUERY_HASH_REQUIRED | 400 |
| 54 | RESEARCH_RUNS_NOT_FOUND | 404 |
| 55 | RESEARCH_RAGAS_INSTANCE_NOT_FOUND | 404 |
| 56 | LAB_METRICS_TECHNIQUE_NOT_FOUND | 404 |
| 57 | LAB_METRICS_PARTICIPANT_NOT_FOUND | 404 |
| 58 | LAB_TRACES_LOAD_FAILED | 503 |
| 59 | LAB_STATS_LOAD_FAILED | 503 |
| 60 | LAB_AUDIT_LOAD_FAILED | 503 |
| 60b | LAB_OPS_LOGS_UNAVAILABLE | 503 |
| 61 | LAB_HIPOTESIS_BOARD_FAILED | 401 |
| 62 | LAB_HIPOTESIS_INSPECT_NO_SCORE | 400 |
| 63 | LAB_HIPOTESIS_INSPECT_FAILED | 404 |
| 64 | SEC_IP_BLOCKED | 403 |
| 65 | SEC_IP_REQUIRED | 400 |
| 66 | SEC_IP_NOT_BLOCKED | 404 |
| 67 | INFRA_DB_DOWN | 503 |
| 68 | INFRA_CACHE_DOWN | 503 |
| 69 | INFRA_REDIS_DOWN | 503 |
| 70 | INFRA_HEALTH_UNREACHABLE | 503 |
| 71 | INFRA_KB_MISSING | 503 |
| 72 | INFRA_UNSUPPORTED_REPRESENTATION | 400 |
| 73 | INFRA_UNKNOWN_COMPONENT | 500 |
| 74 | INFRA_REQUIRES_QUERY | 400 |
| 75 | VAL_REQUEST_BODY_INVALID | 422 |
| 76 | VAL_COMPARE_MAX_TECHNIQUES | 422 |
| 77 | HTTP_METHOD_NOT_ALLOWED | 405 |
| 78 | HTTP_NOT_FOUND | 404 |
| 79 | INFRA_INTERNAL_ERROR | 500 |
| 80 | FE_NETWORK_ERROR | 0 |
| 81 | FE_TIMEOUT | 0 |
| 82 | FE_FLOW_BRIEFING_LOAD | 503 |
| 83 | FE_FLOW_FICHA_LOAD | 503 |
| 84 | FE_FLOW_CHAT_LOAD | 503 |
| 85 | FE_FLOW_COMPARE_LOAD | 503 |
| 86 | FE_FLOW_RESUMEN_LOAD | 503 |
| 87 | FE_CATALOG_FALLBACK | 503 |
| 88 | FE_PROMPTS_FALLBACK | 503 |
| 89 | COMPARE_BUSY | 503 |

### HTTP_METHOD_NOT_ALLOWED
| Campo | Valor |
|--------|--------|
| **code** | `HTTP_METHOD_NOT_ALLOWED` |
| **status** | `405` |
| **where** | Cualquier `/v1/*` con método incorrecto (p. ej. `GET /v1/lab/identify`) |
| **message** | Esta operación no acepta ese método HTTP. |
| **hint** | Usá el método documentado (p. ej. POST /v1/lab/identify, no GET). |

### HTTP_NOT_FOUND
| Campo | Valor |
|--------|--------|
| **code** | `HTTP_NOT_FOUND` |
| **status** | `404` |
| **where** | Ruta `/v1/*` inexistente |
| **message** | No encontramos ese recurso. |
| **hint** | Revisá la URL o el id; puede que el endpoint no exista. |

### INFRA_INTERNAL_ERROR
| Campo | Valor |
|--------|--------|
| **code** | `INFRA_INTERNAL_ERROR` |
| **status** | `500` |
| **where** | Exception no controlada en `/v1/*` |
| **message** | Algo falló en el servidor. Probá de nuevo en un momento. |
| **hint** | Si se repite, anotá el código, la hora y qué estabas haciendo. |

---

## Gaps residuales vs este catálogo

1. **Health degradado** (`db_ok`/`cache_ok`/`redis_ok=false`) sigue en HTTP 200; no emite `INFRA_*` accionable.
2. **Sesión expirada vs token inválido** en el interceptor admin: conviene distinguir `AUTH_SESSION_EXPIRED` de `AUTH_TOKEN_INVALID` en UI.
3. Ampliar cobertura de códigos en vistas que aún muestran solo `formatApiError` sin hint contextual.
