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
    return {
      code: structured.code,
      message: structured.message,
      where: structured.where || "",
      hint: structured.hint || "",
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
    return {
      code: "VAL_REQUEST_BODY_INVALID",
      message: http.error.trim(),
      where: "",
      hint: "",
      httpStatus: status,
    };
  }

  if (isRecord(http?.error) && typeof http.error["detail"] === "string") {
    return {
      code: "VAL_REQUEST_BODY_INVALID",
      message: String(http.error["detail"]),
      where: "",
      hint: "",
      httpStatus: status,
    };
  }

  return clientError("FE_NETWORK_ERROR", "Error desconocido.", status);
}

/** Texto para UI según catálogo: `mensaje. [CODIGO]`. */
export function formatErrorForUi(parsed: ParsedApiError): string {
  const code = (parsed.code || "FE_NETWORK_ERROR").trim();
  const message = (parsed.message || "Error desconocido.").trim().replace(/\.$/, "");
  return `${message}. [${code}]`;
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
    hint: "",
    httpStatus,
  };
}
