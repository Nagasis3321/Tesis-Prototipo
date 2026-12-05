/** Informe de error estructurado (espejo del catálogo canónico HTTP). */

export interface ApiErrorDetail {
  code: string;
  message: string;
  where?: string;
  hint?: string;
}

export interface ParsedApiError {
  code: string;
  message: string;
  where: string;
  hint: string;
  httpStatus: number | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function readDetail(raw: unknown): ApiErrorDetail | null {
  if (!isRecord(raw)) {
    return null;
  }
  const nested = raw["detail"];
  const detail = isRecord(nested) ? nested : raw;
  if (typeof detail["code"] === "string" && typeof detail["message"] === "string") {
    return {
      code: detail["code"],
      message: detail["message"],
      where: typeof detail["where"] === "string" ? detail["where"] : undefined,
      hint: typeof detail["hint"] === "string" ? detail["hint"] : undefined,
    };
  }
  return null;
}

/** Textos de framework / genéricos que no ayudan al participante. */
const OPAQUE_MESSAGES = new Set([
  "method not allowed",
  "not found",
  "internal server error",
  "bad request",
  "unauthorized",
  "forbidden",
  "error interno del servidor",
  "error desconocido",
]);

function isOpaqueMessage(message: string): boolean {
  const key = message.trim().replace(/\.$/, "").toLowerCase();
  return !key || OPAQUE_MESSAGES.has(key);
}

/** Extrae code/message/where/hint desde HttpErrorResponse, Error o payload suelto. */
export function parseApiError(err: unknown): ParsedApiError {
  const http = err as {
    status?: number;
    statusText?: string;
    error?: unknown;
    message?: string;
    name?: string;
  };

  const status = typeof http?.status === "number" ? http.status : null;
  const structured = readDetail(http?.error) || readDetail(err);

  if (structured) {
    const code = structured.code || codeFromHttpStatus(status);
    const fallback = CLIENT_DEFAULTS[code] || "Ocurrió un problema";
    const message = isOpaqueMessage(structured.message) ? fallback : structured.message;
    const hint = structured.hint || CLIENT_HINTS[code] || "";
    return {
      code,
      message,
      where: structured.where || "",
      hint,
      httpStatus: status,
    };
  }

  if (status === 0 || (http?.name === "HttpErrorResponse" && status === 0)) {
    return clientError("FE_NETWORK_ERROR", undefined, status);
  }

  const msg = String(http?.message || http?.statusText || "").toLowerCase();
  if (msg.includes("timeout") || status === 408 || status === 504) {
    return clientError("FE_TIMEOUT", undefined, status);
  }

  if (typeof http?.error === "string" && http.error.trim()) {
    const code = codeFromHttpStatus(status);
    const raw = http.error.trim();
    return {
      code,
      message: isOpaqueMessage(raw) ? CLIENT_DEFAULTS[code] || raw : raw,
      where: "",
      hint: CLIENT_HINTS[code] || "",
      httpStatus: status,
    };
  }

  if (isRecord(http?.error) && typeof http.error["detail"] === "string") {
    const code = codeFromHttpStatus(status);
    const raw = String(http.error["detail"]);
    return {
      code,
      message: isOpaqueMessage(raw) ? CLIENT_DEFAULTS[code] || raw : raw,
      where: "",
      hint: CLIENT_HINTS[code] || "",
      httpStatus: status,
    };
  }

  if (status != null && status >= 400) {
    return clientError(codeFromHttpStatus(status), undefined, status);
  }

  return clientError("FE_NETWORK_ERROR", "Error desconocido.", status);
}

function codeFromHttpStatus(status: number | null): string {
  if (status === 401) {
    return "AUTH_TOKEN_MISSING";
  }
  if (status === 403) {
    return "SEC_IP_BLOCKED";
  }
  if (status === 404) {
    return "HTTP_NOT_FOUND";
  }
  if (status === 405) {
    return "HTTP_METHOD_NOT_ALLOWED";
  }
  if (status === 408 || status === 504) {
    return "FE_TIMEOUT";
  }
  if (status === 422) {
    return "VAL_REQUEST_BODY_INVALID";
  }
  if (status === 503) {
    return "INFRA_HEALTH_UNREACHABLE";
  }
  if (status != null && status >= 500) {
    return "INFRA_INTERNAL_ERROR";
  }
  if (status != null && status >= 400) {
    return "VAL_REQUEST_BODY_INVALID";
  }
  return "FE_NETWORK_ERROR";
}

/**
 * Texto para UI: mensaje accionable + hint (si aporta) + código para soporte.
 * Ej: `Esta operación no acepta ese método HTTP. Usá POST… [HTTP_METHOD_NOT_ALLOWED]`
 */
export function formatErrorForUi(parsed: ParsedApiError): string {
  const code = (parsed.code || "FE_NETWORK_ERROR").trim();
  let message = (parsed.message || CLIENT_DEFAULTS[code] || "Ocurrió un problema").trim();
  if (isOpaqueMessage(message)) {
    message = CLIENT_DEFAULTS[code] || "Ocurrió un problema";
  }
  message = message.replace(/\.$/, "");
  const hint = (parsed.hint || CLIENT_HINTS[code] || "").trim().replace(/\.$/, "");
  let text = message;
  if (hint) {
    const overlap = hint.toLowerCase().slice(0, Math.min(28, hint.length));
    if (overlap && !message.toLowerCase().includes(overlap)) {
      text = `${message}. ${hint}`;
    }
  }
  return `${text}. [${code}]`;
}

export function formatApiError(err: unknown): string {
  return formatErrorForUi(parseApiError(err));
}

const CLIENT_DEFAULTS: Record<string, string> = {
  FE_NETWORK_ERROR: "Error de red al hablar con la API",
  FE_TIMEOUT: "La solicitud a la API superó el tiempo de espera",
  CHAT_API_ECHO_MODE: "La API está en modo eco: no hay modelo externo",
  CHAT_API_UNREACHABLE: "No hay conexión con la API",
  LAB_ASSIGN_FAILED: "No se pudieron asignar las consultas. Recargá e intentá de nuevo",
  LAB_PROFILE_INCOMPLETE_UI: "Completá nombre, DNI y todos los datos de muestra",
  LAB_PROFILE_SAVE_FAILED: "No se pudo guardar la ficha. Intentá de nuevo",
  LAB_IDENTIFY_MISSING_EMAIL_DNI: "Hacen falta correo y DNI",
  LAB_IDENTIFY_MISSING_NAME: "Para registrarte hacen falta nombre y apellido",
  LAB_IDENTIFY_NOT_FOUND:
    "No encontramos ese correo y DNI. Completá nombre y apellido para registrarte",
  COMPARE_UI_NEED_QUERY_AND_TECHS: "Hace falta una consulta y al menos dos técnicas",
  CHAT_OPTIONS_EMPTY_QUERY_UI: "Hace falta una consulta",
  CHAT_GENERATION_FAILED: "No se pudieron generar las respuestas",
  COMPARE_BUSY: "Hay mucha demanda ahora. Probá de nuevo en unos minutos",
  AUTH_FRONTEND_SESSION_LOST: "Tu sesión de administrador ya no es válida",
  AUTH_FRONTEND_GUARD_BLOCKED: "No hay sesión de administrador activa",
  LAB_HIPOTESIS_BOARD_FAILED: "No se pudo cargar el tablero. ¿Estás autenticada como admin?",
  LAB_HIPOTESIS_INSPECT_FAILED: "No se pudo abrir la instancia",
  LAB_HIPOTESIS_INSPECT_NO_SCORE: "Esa fila no tiene score_id para inspeccionar",
  FE_FLOW_BRIEFING_LOAD: "No se pudo cargar el briefing del participante",
  FE_FLOW_FICHA_LOAD: "No se pudo cargar el paso de ficha",
  FE_FLOW_CHAT_LOAD: "No se pudo cargar el paso de chat",
  FE_FLOW_COMPARE_LOAD: "No se pudo cargar el paso de comparación",
  FE_FLOW_RESUMEN_LOAD: "No se pudo cargar el resumen de sesión",
  FE_CATALOG_FALLBACK: "No se pudo cargar el catálogo; se usa respaldo local",
  FE_PROMPTS_FALLBACK: "No se pudieron cargar los prompts; se usa respaldo local",
  INFRA_HEALTH_UNREACHABLE: "No se pudo consultar el estado del servicio",
  INFRA_INTERNAL_ERROR: "Algo falló en el servidor. Probá de nuevo en un momento",
  HTTP_METHOD_NOT_ALLOWED: "Esta operación no acepta ese método HTTP",
  HTTP_NOT_FOUND: "No encontramos ese recurso",
  VAL_REQUEST_BODY_INVALID: "Los datos enviados no son válidos",
  AUTH_TOKEN_MISSING: "Hace falta iniciar sesión de administrador",
  SEC_IP_BLOCKED: "Acceso bloqueado",
};

const CLIENT_HINTS: Record<string, string> = {
  HTTP_METHOD_NOT_ALLOWED: "Usá el flujo de la app (p. ej. registrarte desde la ficha), no abras la URL del API a mano",
  HTTP_NOT_FOUND: "Revisá la URL o el id",
  INFRA_INTERNAL_ERROR: "Si se repite, anotá el código, la hora y qué estabas haciendo",
  VAL_REQUEST_BODY_INVALID: "Revisá los campos requeridos e intentá de nuevo",
  FE_NETWORK_ERROR: "Revisá la conexión y que el servicio esté disponible",
  FE_TIMEOUT: "Reintentá; el modelo puede estar saturado",
  LAB_IDENTIFY_NOT_FOUND: "Registráte con nombre y apellido o revisá el DNI",
  COMPARE_BUSY: "Esperá un momento y reintentá",
};

export function clientError(
  code: string,
  message?: string,
  httpStatus: number | null = null,
): ParsedApiError {
  return {
    code,
    message: message || CLIENT_DEFAULTS[code] || code,
    where: "",
    hint: CLIENT_HINTS[code] || "",
    httpStatus,
  };
}
