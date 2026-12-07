"""Catálogo canónico de códigos de error HTTP del prototipo (90).

Fuente de verdad alineada con `docs/ERROR_CATALOG.md`.

Contrato de respuesta:
```json
{"detail": {"code": "...", "message": "...", "where": "...", "hint": "..."}}
```
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class ErrorDef:
    code: str
    status: int
    message: str
    hint: str = ""
    where: str = ""


ERRORS: dict[str, ErrorDef] = {}


def _e(
    code: str,
    status: int,
    message: str,
    *,
    hint: str = "",
    where: str = "",
) -> ErrorDef:
    edef = ErrorDef(code=code, status=status, message=message, hint=hint, where=where)
    ERRORS[code] = edef
    return edef


# --- AUTH (14) ---
_e("AUTH_LOGIN_MISSING_FIELDS", 401, "Hacen falta usuario y contraseña.", where="POST /v1/auth/login", hint="Completá usuario y contraseña.")
_e("AUTH_LOGIN_BAD_CREDENTIALS", 401, "Usuario o contraseña incorrectos.", where="POST /v1/auth/login", hint="Verificá usuario y contraseña de administrador.")
_e("AUTH_LOGIN_ADMIN_NOT_CONFIGURED", 503, "Administración no configurada: falta TESIS_ADMIN_PASSWORD.", where="POST /v1/auth/login", hint="Definí TESIS_ADMIN_PASSWORD o TESIS_ADMIN_PASSWORD_HASH.")
_e("AUTH_JWT_SECRET_MISSING", 503, "Falta TESIS_JWT_SECRET (mínimo 16 caracteres).", where="POST /v1/auth/login", hint="Definilo en prototipo/.env y reiniciá la API.")
_e("AUTH_TOKEN_MISSING", 401, "Hace falta iniciar sesión de administrador.", where="require_admin", hint="Ingresá en /administracion/login.")
_e("AUTH_TOKEN_INVALID", 401, "Token inválido.", where="decode_jwt", hint="Volvé a iniciar sesión.")
_e("AUTH_SESSION_EXPIRED", 401, "La sesión expiró. Volvé a ingresar.", where="decode_jwt", hint="Usá el refresh o iniciá sesión de nuevo.")
_e("AUTH_REFRESH_INVALID", 401, "El refresco ya no es válido. Iniciá sesión de nuevo.", where="POST /v1/auth/refresh", hint="El refresh se usa una sola vez.")
_e("AUTH_REFRESH_EXPIRED", 401, "El refresco expiró. Iniciá sesión de nuevo.", where="POST /v1/auth/refresh", hint="La sesión de refresh duró más de 7 días.")
_e("AUTH_REFRESH_MISSING", 401, "Hace falta un refresh_token válido.", where="POST /v1/auth/refresh", hint="Enviá refresh_token en el cuerpo.")
_e("AUTH_ME_UNAUTHORIZED", 401, "Hace falta iniciar sesión de administrador.", where="GET /v1/auth/me", hint="Ingresá con usuario y contraseña.")
_e("AUTH_LOGOUT_TOKEN_IGNORED", 200, "Sesión cerrada (refresh inválido ignorado).", where="POST /v1/auth/logout", hint="No había refresh válido que revocar.")
_e("AUTH_FRONTEND_SESSION_LOST", 401, "Tu sesión de administrador ya no es válida.", where="adminAuthInterceptor", hint="Volvé a ingresar en /administracion/login.")
_e("AUTH_FRONTEND_GUARD_BLOCKED", 401, "No hay sesión de administrador activa.", where="adminGuard", hint="Iniciá sesión antes de entrar al panel.")

# --- LAB identify / profile / protocol ---
_e("LAB_IDENTIFY_MISSING_EMAIL_DNI", 400, "Hacen falta correo y DNI.", where="POST /v1/lab/identify", hint="Para registrarte completá correo y DNI. Para reingresar alcanza el DNI.")
_e("LAB_IDENTIFY_MISSING_NAME", 400, "Para registrarte hacen falta nombre y apellido.", where="POST /v1/lab/identify", hint="Completá ambos campos al crear el registro.")
_e("LAB_IDENTIFY_EMAIL_DNI_CONFLICT", 409, "El correo y el DNI ya están asociados a registros distintos.", where="POST /v1/lab/identify", hint="Unificá los datos o contactá al equipo.")
_e("LAB_IDENTIFY_EXCLUDED", 403, "Ese registro está excluido del corte.", where="POST /v1/lab/identify", hint="Pedí rehabilitación al equipo de investigación.")
_e("LAB_IDENTIFY_NOT_FOUND", 404, "No encontramos un participante con ese correo y DNI.", where="POST /v1/lab/identify", hint="Registráte con create=true o revisá los datos.")
_e("LAB_PROFILE_MISSING_NAME_DNI", 400, "Hacen falta nombre y DNI.", where="POST /v1/lab/profile", hint="Completá nombre y DNI en la ficha.")
_e("LAB_PROFILE_DNI_DUPLICATE", 409, "Ese DNI ya está asociado a otro registro.", where="POST /v1/lab/profile", hint="Usá el DNI del registro correcto.")
_e("LAB_PROFILE_INCOMPLETE_UI", 400, "Completá nombre, correo, DNI y todos los datos de muestra.", where="vista /ficha", hint="Completá todos los campos demográficos.")
_e("LAB_PROFILE_SAVE_FAILED", 500, "No se pudo guardar la ficha. Intentá de nuevo.", where="vista /ficha", hint="Reintentá; si persiste, revisá la API.")
_e("LAB_CONSENT_PARTICIPANT_MISSING", 404, "No hay un usuario con ese id.", where="POST /v1/lab/consent", hint="Verificá participant_id.")
_e("LAB_PARTICIPANT_NOT_FOUND", 404, "No hay un usuario con ese id.", where="lab/_require", hint="Verificá el participant_id.")
_e("LAB_PROTOCOL_FROZEN", 409, "El protocolo está congelado.", where="PUT /v1/lab/protocol", hint="No se puede editar tras el freeze.")
_e("LAB_GOLD_PROMPT_MISSING", 400, "Hace falta la consulta gold.", where="POST /v1/lab/gold", hint="El campo prompt no puede estar vacío.")
_e("LAB_ASSIGN_FAILED", 500, "No se pudieron asignar las consultas. Recargá e intentá de nuevo.", where="POST /v1/lab/assign", hint="Recargá e intentá de nuevo.")
_e("LAB_LIKERT_OUT_OF_RANGE", 400, "Utilidad y completitud van de 1 a 5.", where="POST /v1/lab/likert", hint="Usá enteros entre 1 y 5.")
_e("LAB_FEEDBACK_OVERALL_OUT_OF_RANGE", 400, "El puntaje global va de 1 a 5.", where="POST /v1/lab/feedback", hint="Elegí un valor entre 1 y 5.")
_e("LAB_RATING_VALIDATION", 422, "El rating debe estar entre 1 y 5.", where="POST /v1/chat/rating", hint="Enviá un entero de 1 a 5.")
_e("LAB_METRICS_TECHNIQUE_NOT_FOUND", 404, "No hay métricas para la técnica indicada.", where="GET /v1/lab/metrics/techniques/{method_id}", hint="Corrí evaluaciones o verificá el method_id.")
_e("LAB_METRICS_PARTICIPANT_NOT_FOUND", 404, "No hay un usuario con ese id.", where="GET /v1/lab/metrics/participants/{id}", hint="Verificá el participant_id.")
_e("LAB_TRACES_LOAD_FAILED", 503, "No se pudieron cargar las trazas del laboratorio.", where="GET /v1/lab/traces", hint="Revisá DB/auth y reintentá.")
_e("LAB_STATS_LOAD_FAILED", 503, "No se pudieron cargar las estadísticas.", where="GET /v1/lab/stats", hint="Revisá DB/auth y reintentá.")
_e("LAB_AUDIT_LOAD_FAILED", 503, "No se pudo cargar la auditoría.", where="GET /v1/lab/data/audit", hint="Revisá DB y reintentá.")
_e("LAB_OPS_LOGS_UNAVAILABLE", 503, "No se pudieron cargar los logs de infraestructura (Loki).", where="GET /v1/lab/ops-logs|/v1/lab/export/ops-logs*.csv", hint="Revisá que Loki esté arriba (TESIS_LOKI_URL) y reintentá.")
_e("LAB_HIPOTESIS_BOARD_FAILED", 401, "No se pudo cargar el tablero. ¿Estás autenticada como admin?", where="vista /hipotesis", hint="Iniciá sesión de administrador.")
_e("LAB_HIPOTESIS_INSPECT_NO_SCORE", 400, "Esa fila no tiene score_id para inspeccionar.", where="vista /hipotesis", hint="Elegí una fila con score_id.")
_e("LAB_HIPOTESIS_INSPECT_FAILED", 404, "No se pudo abrir la instancia.", where="vista /hipotesis", hint="Revisá el score_id o reintentá.")

# --- CHAT ---
_e("CHAT_EMPTY_QUERY", 422, "Hace falta message o question no vacío.", where="POST /v1/chat", hint="Enviá message o question con texto.")
_e("CHAT_UNKNOWN_METHOD", 400, "El método de compresión no está en el catálogo externo.", where="POST /v1/chat", hint="Usá un method_id del catálogo.")
_e("CHAT_UNKNOWN_SEQUENCE", 400, "No hay una secuencia de compresión con ese nombre.", where="POST /v1/chat", hint="Revisá compression/sequences/.")
_e("CHAT_GENERATION_FAILED", 502, "No se pudieron generar las respuestas.", where="POST /v1/chat|/v1/compare", hint="Revisá el LLM y reintentá.")
_e("CHAT_API_ECHO_MODE", 200, "La API está en modo eco: no hay modelo externo.", where="vista /chat", hint="Configurá un LLM real.")
_e("CHAT_API_UNREACHABLE", 503, "No hay conexión con la API.", where="vista /chat", hint="Levantá el backend o revisá la URL.")
_e("CHAT_OPTIONS_EMPTY_QUERY_UI", 400, "Hace falta una consulta.", where="vista /chat", hint="Escribí o elegí una consulta antes de generar opciones.")

# --- COMPARE ---
_e("COMPARE_EMPTY_QUERY", 422, "Hace falta message o question no vacío.", where="POST /v1/compare", hint="Enviá una consulta no vacía.")
_e("COMPARE_TECHNIQUES_MISSING", 422, "Hace falta 1 a 3 techniques.", where="POST /v1/compare", hint="Indicá entre 1 y 3 técnicas.")
_e("COMPARE_TECHNIQUES_TOO_MANY", 400, "Se pidieron demasiadas técnicas; el máximo es 3.", where="POST /v1/compare", hint="Como máximo 3 técnicas.")
_e("COMPARE_TECHNIQUES_EMPTY_CORE", 400, "Hace falta al menos una técnica de compresión.", where="POST /v1/compare", hint="Indicá al menos una técnica.")
_e("COMPARE_UNKNOWN_METHOD", 400, "El método de compresión no está en el catálogo externo.", where="POST /v1/compare", hint="Usá technique ids del catálogo.")
_e("COMPARE_UNKNOWN_SEQUENCE", 400, "No hay una secuencia de compresión con ese nombre.", where="POST /v1/compare", hint="Revisá compression/sequences/.")
_e("COMPARE_MODEL_FAILED", 502, "No se pudo generar la respuesta con el modelo.", where="POST /v1/compare", hint="Revisá el LLM y reintentá.")
_e(
    "COMPARE_BUSY",
    503,
    "Hay mucha demanda ahora. Probá de nuevo en unos minutos.",
    where="POST /v1/compare",
    hint="La cola de consultas está llena; esperá un momento y reintentá.",
)
_e("COMPARE_BLIND_NOT_FOUND", 404, "No hay una comparación ciega para esa conversación o etiqueta.", where="POST /v1/compare/choice", hint="Generá la comparación antes de elegir A/B/C.")
_e("COMPARE_UI_NEED_QUERY_AND_TECHS", 400, "Hace falta una consulta y al menos dos técnicas.", where="vista /comparacion", hint="Completá consulta y ≥2 técnicas.")
_e("COMPARE_RUN_NOT_FOUND", 404, "No hay una corrida compare para esa conversación.", where="research/audit", hint="Generá la comparación antes de consultar.")

# --- RESEARCH ---
_e("RESEARCH_MODULE_PENDING", 503, "Módulo de investigación pendiente.", where="/v1/lab/research", hint="La integración research aún no está lista.")
_e("RESEARCH_QUERY_NOT_OBJECT", 500, "La consulta de investigación no devolvió un objeto.", where="/v1/lab/research", hint="Revisá el módulo research.")
_e("RESEARCH_AUDIT_FICHA_MISSING", 404, "No hay ficha de auditoría para esa corrida.", where="GET research/audit", hint="Verificá compare_run_id.")
_e("RESEARCH_COMPARE_ID_REQUIRED", 400, "Indicá compare_run_id o conversation_id.", where="GET research/audit", hint="Pasá al menos uno de los dos ids.")
_e("RESEARCH_QUERY_HASH_REQUIRED", 400, "Indicá query_hash o query_id.", where="GET research/dashboard/side-by-side", hint="Pasá query_hash o query_id.")
_e("RESEARCH_RUNS_NOT_FOUND", 404, "No hay corridas para esa consulta.", where="GET research/dashboard/side-by-side", hint="Elegí una consulta con corridas.")
_e("RESEARCH_RAGAS_INSTANCE_NOT_FOUND", 404, "No hay esa instancia RAGAS.", where="GET research/dashboard/inspect", hint="Revisá el score_id.")
_e("RESEARCH_CONSULTATION_ID_REQUIRED", 400, "Indicá consultation_id (compare_run_id o run_id).", where="GET research/dashboard/consultations/{id}", hint="Pasá el id de la consulta.")
_e("RESEARCH_CONSULTATION_NOT_FOUND", 404, "No hay esa consulta de usuario.", where="GET research/dashboard/consultations/{id}", hint="Elegí una consulta de la lista.")

# --- SEC / INFRA ---
_e("SEC_IP_BLOCKED", 403, "Acceso bloqueado.", where="lab_request_guard", hint="Tu IP fue bloqueada por administración.")
_e("SEC_IP_REQUIRED", 400, "Hace falta una IP.", where="POST /v1/lab/security/block", hint="Enviá una IP no vacía.")
_e("SEC_IP_NOT_BLOCKED", 404, "Esa IP no está bloqueada.", where="DELETE /v1/lab/security/block/{ip}", hint="No hay registro de bloqueo.")
_e("INFRA_DB_DOWN", 503, "La base de datos del laboratorio no responde.", where="GET /v1/health", hint="Revisá Postgres/SQLite y la URL.")
_e("INFRA_CACHE_DOWN", 503, "La caché no está disponible.", where="GET /v1/health", hint="Revisá el backend de caché.")
_e("INFRA_REDIS_DOWN", 503, "Redis no está disponible.", where="GET /v1/health", hint="Revisá Redis o usá memoria.")
_e("INFRA_HEALTH_UNREACHABLE", 503, "No se pudo consultar el estado del servicio.", where="cliente health", hint="Revisá red y que la API esté arriba.")
_e("INFRA_KB_MISSING", 503, "No hay base de conocimiento disponible en el runtime.", where="KnowledgeBaseMissingError", hint="Copiá la KB de ElMisio y reiniciá.")
_e("INFRA_UNSUPPORTED_REPRESENTATION", 400, "Representación no soportada por el cliente LLM.", where="S6/adapters", hint="Evitá embeddings con clientes de texto.")
_e("INFRA_UNKNOWN_COMPONENT", 500, "Componente de pipeline no registrado.", where="Registry.build_pipeline", hint="Revisá el nombre en el registry.")
_e("INFRA_REQUIRES_QUERY", 400, "La técnica requiere una consulta de usuario.", where="RequiresQueryError", hint="Enviá message/question.")

# --- VAL / HTTP genéricos / FE ---
_e("VAL_REQUEST_BODY_INVALID", 422, "El cuerpo de la solicitud no cumple el esquema.", where="/v1/*", hint="Revisá tipos y campos requeridos.")
_e("VAL_COMPARE_MAX_TECHNIQUES", 422, "Como máximo 3 techniques.", where="POST /v1/compare", hint="Enviá como máximo 3 técnicas.")
_e(
    "HTTP_METHOD_NOT_ALLOWED",
    405,
    "Esta operación no acepta ese método HTTP.",
    where="/v1/*",
    hint="Usá el método documentado (p. ej. POST /v1/lab/identify, no GET).",
)
_e(
    "HTTP_NOT_FOUND",
    404,
    "No encontramos ese recurso.",
    where="/v1/*",
    hint="Revisá la URL o el id; puede que el endpoint no exista.",
)
_e(
    "INFRA_INTERNAL_ERROR",
    500,
    "Algo falló en el servidor. Probá de nuevo en un momento.",
    where="/v1/*",
    hint="Si se repite, anotá el código, la hora y qué estabas haciendo.",
)
_e("FE_NETWORK_ERROR", 0, "Error de red al hablar con la API.", where="HttpClient", hint="Revisá red, CORS y que el backend esté levantado.")
_e("FE_TIMEOUT", 0, "La solicitud a la API superó el tiempo de espera.", where="HttpClient", hint="Reintentá; el modelo puede estar saturado.")
_e("FE_FLOW_BRIEFING_LOAD", 503, "No se pudo cargar el briefing del participante.", where="vista /briefing", hint="Completá identify/assign o reintentá.")
_e("FE_FLOW_FICHA_LOAD", 503, "No se pudo cargar el paso de ficha.", where="vista /ficha", hint="Identificate antes de abrir la ficha.")
_e("FE_FLOW_CHAT_LOAD", 503, "No se pudo cargar el paso de chat.", where="vista /chat", hint="Revisá health/catálogo/assign.")
_e("FE_FLOW_COMPARE_LOAD", 503, "No se pudo cargar el paso de comparación.", where="vista /comparacion", hint="Revisá catálogo o corrida ciega.")
_e("FE_FLOW_RESUMEN_LOAD", 503, "No se pudo cargar el resumen de sesión.", where="vista /resumen", hint="Revisá métricas de sesión.")
_e("FE_CATALOG_FALLBACK", 503, "No se pudo cargar el catálogo; se usa respaldo local.", where="GET /v1/catalog", hint="La UI sigue con catálogo embebido.")
_e("FE_PROMPTS_FALLBACK", 503, "No se pudieron cargar los prompts; se usa respaldo local.", where="GET /v1/prompts", hint="La UI sigue con prompts embebidos.")

ALL_ERRORS: tuple[ErrorDef, ...] = tuple(ERRORS.values())
ERROR_CATALOG: Mapping[str, ErrorDef] = ERRORS

assert len(ERRORS) == 92, f"Se esperaban 92 códigos canónicos, hay {len(ERRORS)}"


def get_error(code: str) -> ErrorDef:
    try:
        return ERRORS[code]
    except KeyError as exc:
        raise KeyError(f"Código de error desconocido: {code}") from exc


def all_codes() -> tuple[str, ...]:
    return tuple(sorted(ERRORS))


def codes() -> list[str]:
    return list(all_codes())


def build_detail(
    code: str,
    *,
    message: Optional[str] = None,
    where: Optional[str] = None,
    hint: Optional[str] = None,
) -> dict[str, str]:
    """Arma el objeto `detail` del contrato HTTP."""
    edef = ERRORS.get(code)
    if edef is None:
        return {
            "code": code,
            "message": message or code,
            "where": where or "",
            "hint": hint or "",
        }
    return {
        "code": code,
        "message": message if message is not None else edef.message,
        "where": where if where is not None else (edef.where or ""),
        "hint": hint if hint is not None else edef.hint,
    }


def error_body(code: str, **overrides: Any) -> dict[str, Any]:
    """Arma el cuerpo HTTP `{"detail": {...}}` a partir del catálogo."""
    return {"detail": build_detail(code, **overrides)}


def status_for(code: str, default: int = 500) -> int:
    edef = ERRORS.get(code)
    if edef is None:
        return default
    return edef.status if edef.status != 0 else default


__all__ = [
    "ErrorDef",
    "ERRORS",
    "ALL_ERRORS",
    "ERROR_CATALOG",
    "get_error",
    "all_codes",
    "codes",
    "build_detail",
    "error_body",
    "status_for",
]
