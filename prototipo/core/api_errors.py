"""Errores API estructurados + handlers FastAPI (catálogo canónico)."""

from __future__ import annotations

import logging
from typing import Any, Optional, Union

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from prototipo.core.error_catalog import ERRORS, build_detail, status_for
from prototipo.core.exceptions import (
    EmptyTechniquesError,
    GateDeniedError,
    KnowledgeBaseMissingError,
    PrototipoError,
    RequiresQueryError,
    SequenceNameMismatchError,
    TooManyTechniquesError,
    UnknownComponentError,
    UnknownMethodError,
    UnknownSequenceError,
    UnsupportedRepresentationError,
)

_LOG = logging.getLogger(__name__)

_MESSAGE_TO_CODE: dict[str, str] = {
    "hacen falta usuario y contraseña.": "AUTH_LOGIN_MISSING_FIELDS",
    "usuario o contraseña incorrectos.": "AUTH_LOGIN_BAD_CREDENTIALS",
    "falta tesis_jwt_secret (mínimo 16 caracteres).": "AUTH_JWT_SECRET_MISSING",
    "administración no configurada: falta tesis_admin_password.": "AUTH_LOGIN_ADMIN_NOT_CONFIGURED",
    "hace falta iniciar sesión de administrador.": "AUTH_TOKEN_MISSING",
    "token inválido.": "AUTH_TOKEN_INVALID",
    "la sesión expiró. volvé a ingresar.": "AUTH_SESSION_EXPIRED",
    "el refresco ya no es válido. iniciá sesión de nuevo.": "AUTH_REFRESH_INVALID",
    "el refresco expiró. iniciá sesión de nuevo.": "AUTH_REFRESH_EXPIRED",
    "hace falta un refresh_token válido.": "AUTH_REFRESH_MISSING",
    "hacen falta correo y dni.": "LAB_IDENTIFY_MISSING_EMAIL_DNI",
    "para registrarte hacen falta nombre y apellido.": "LAB_IDENTIFY_MISSING_NAME",
    "el correo y el dni ya están asociados a registros distintos.": "LAB_IDENTIFY_EMAIL_DNI_CONFLICT",
    "ese registro está excluido del corte.": "LAB_IDENTIFY_EXCLUDED",
    "ese dni ya está asociado a otro registro.": "LAB_PROFILE_DNI_DUPLICATE",
    "hacen falta nombre y dni.": "LAB_PROFILE_MISSING_NAME_DNI",
    "no hay un usuario con ese id.": "LAB_PARTICIPANT_NOT_FOUND",
    "el protocolo está congelado.": "LAB_PROTOCOL_FROZEN",
    "utilidad y completitud van de 1 a 5.": "LAB_LIKERT_OUT_OF_RANGE",
    "el puntaje global va de 1 a 5.": "LAB_FEEDBACK_OVERALL_OUT_OF_RANGE",
    "hace falta la consulta gold.": "LAB_GOLD_PROMPT_MISSING",
    "hace falta una ip.": "SEC_IP_REQUIRED",
    "esa ip no está bloqueada.": "SEC_IP_NOT_BLOCKED",
    "acceso bloqueado.": "SEC_IP_BLOCKED",
}

# Textos genéricos de Starlette/FastAPI: no sirven al usuario; preferimos el del catálogo.
_OPAQUE_HTTP_MESSAGES = frozenset(
    {
        "method not allowed",
        "not found",
        "internal server error",
        "bad request",
        "unauthorized",
        "forbidden",
        "error interno del servidor.",
        "error interno del servidor",
    }
)


class ApiError(Exception):
    """Error de puerto HTTP con código del catálogo canónico."""

    def __init__(
        self,
        code: str,
        *,
        message: Optional[str] = None,
        where: Optional[str] = None,
        hint: Optional[str] = None,
        status_code: Optional[int] = None,
    ) -> None:
        edef = ERRORS.get(code)
        self.code = code
        self.message = message if message is not None else (edef.message if edef else code)
        self.where = where if where is not None else (edef.where if edef else "")
        self.hint = hint if hint is not None else (edef.hint if edef else "")
        if status_code is not None:
            self.status_code = status_code
        elif edef is not None:
            # status 0 = solo-cliente; al materializar HTTP usamos 502.
            self.status_code = edef.status if edef.status != 0 else 502
        else:
            self.status_code = 500
        super().__init__(self.message)


def api_error(code: str, **kw: Any) -> ApiError:
    return ApiError(code, **kw)


def _code_from_message(message: str) -> Optional[str]:
    key = (message or "").strip().casefold()
    if key in _MESSAGE_TO_CODE:
        return _MESSAGE_TO_CODE[key]
    if key.startswith("no hay métricas para la técnica"):
        return "LAB_METRICS_TECHNIQUE_NOT_FOUND"
    return None


def _code_from_status(status_code: int) -> str:
    """Código canónico por status HTTP cuando el detail no trae code propio."""
    if status_code == 401:
        return "AUTH_TOKEN_MISSING"
    if status_code == 403:
        return "SEC_IP_BLOCKED"
    if status_code == 404:
        return "HTTP_NOT_FOUND"
    if status_code == 405:
        return "HTTP_METHOD_NOT_ALLOWED"
    if status_code == 408 or status_code == 504:
        return "FE_TIMEOUT"
    if status_code == 422:
        return "VAL_REQUEST_BODY_INVALID"
    if status_code == 503:
        return "INFRA_HEALTH_UNREACHABLE"
    if status_code >= 500:
        return "INFRA_INTERNAL_ERROR"
    if status_code >= 400:
        return "VAL_REQUEST_BODY_INVALID"
    return "INFRA_INTERNAL_ERROR"


def _user_message_for(code: str, raw_message: str) -> str:
    """Evita filtrar al usuario textos opacos de framework (Method Not Allowed, etc.)."""
    edef = ERRORS.get(code)
    key = (raw_message or "").strip().casefold()
    if not key or key in _OPAQUE_HTTP_MESSAGES:
        return edef.message if edef else (raw_message or code)
    return raw_message


def map_prototipo_error(exc: PrototipoError, *, where: str = "") -> ApiError:
    path = where.lower()
    if isinstance(exc, UnknownMethodError):
        code = "COMPARE_UNKNOWN_METHOD" if "compare" in path else "CHAT_UNKNOWN_METHOD"
        return api_error(code, message=str(exc), where=where)
    if isinstance(exc, UnknownSequenceError):
        code = "COMPARE_UNKNOWN_SEQUENCE" if "compare" in path else "CHAT_UNKNOWN_SEQUENCE"
        return api_error(code, message=str(exc), where=where)
    if isinstance(exc, TooManyTechniquesError):
        return api_error("COMPARE_TECHNIQUES_TOO_MANY", message=str(exc), where=where)
    if isinstance(exc, EmptyTechniquesError):
        return api_error("COMPARE_TECHNIQUES_EMPTY_CORE", message=str(exc), where=where)
    if isinstance(exc, KnowledgeBaseMissingError):
        return api_error("INFRA_KB_MISSING", message=str(exc), where=where)
    if isinstance(exc, UnsupportedRepresentationError):
        return api_error("INFRA_UNSUPPORTED_REPRESENTATION", message=str(exc), where=where)
    if isinstance(exc, UnknownComponentError):
        return api_error("INFRA_UNKNOWN_COMPONENT", message=str(exc), where=where)
    if isinstance(exc, GateDeniedError):
        return api_error("VAL_REQUEST_BODY_INVALID", message=str(exc), where=where)
    if isinstance(exc, SequenceNameMismatchError):
        return api_error("CHAT_UNKNOWN_SEQUENCE", message=str(exc), where=where)
    if isinstance(exc, RequiresQueryError):
        return api_error("INFRA_REQUIRES_QUERY", message=str(exc), where=where)
    return api_error("VAL_REQUEST_BODY_INVALID", message=str(exc) or None, where=where)


def api_error_from_exception(exc: BaseException, *, where: str = "") -> ApiError:
    if isinstance(exc, ApiError):
        if where and not exc.where:
            return ApiError(
                exc.code,
                message=exc.message,
                where=where,
                hint=exc.hint,
                status_code=exc.status_code,
            )
        return exc
    if isinstance(exc, str):
        return ApiError(exc, where=where)
    if isinstance(exc, PrototipoError):
        return map_prototipo_error(exc, where=where)

    code = getattr(exc, "code", None)
    message = getattr(exc, "message", None) or str(exc)
    status = getattr(exc, "status_code", None)
    hint = getattr(exc, "hint", None)
    exc_where = getattr(exc, "where", None) or where

    if not code:
        code = _code_from_message(message)
    if not code and isinstance(exc, ValueError):
        code = _code_from_message(message) or "VAL_REQUEST_BODY_INVALID"
    if not code:
        if status is not None:
            code = _code_from_status(int(status))
        else:
            code = "INFRA_INTERNAL_ERROR"

    return ApiError(
        code,
        message=_user_message_for(code, message or ""),
        where=exc_where,
        hint=hint,
        status_code=int(status) if status is not None else None,
    )


def http_exception_from_api(
    exc: Union[ApiError, BaseException, str],
    *,
    where: str = "",
) -> HTTPException:
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, str):
        api = ApiError(exc, where=where)
    elif isinstance(exc, ApiError):
        api = (
            ApiError(
                exc.code,
                message=exc.message,
                where=where or exc.where,
                hint=exc.hint,
                status_code=exc.status_code,
            )
            if where
            else exc
        )
    else:
        api = api_error_from_exception(exc, where=where)
    detail = build_detail(
        api.code,
        message=api.message,
        where=api.where or where,
        hint=api.hint,
    )
    return HTTPException(status_code=api.status_code, detail=detail)


def json_error_response(
    code: str,
    *,
    where: str = "",
    message: Optional[str] = None,
    hint: Optional[str] = None,
    status_code: Optional[int] = None,
) -> JSONResponse:
    overrides: dict[str, Any] = {}
    if where:
        overrides["where"] = where
    if message is not None:
        overrides["message"] = message
    if hint is not None:
        overrides["hint"] = hint
    detail = build_detail(code, **overrides)
    return JSONResponse(
        status_code=status_code if status_code is not None else status_for(code),
        content={"detail": detail},
    )


def _where_from_request(request: Optional[Request], fallback: str = "") -> str:
    if request is None:
        return fallback
    return f"{request.method} {request.url.path}"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        resp = json_error_response(
            exc.code,
            where=exc.where or _where_from_request(request),
            message=exc.message,
            hint=exc.hint,
            status_code=exc.status_code,
        )
        if exc.code == "COMPARE_BUSY":
            try:
                from prototipo.http.compare_limits import compare_retry_after_seconds

                resp.headers["Retry-After"] = str(compare_retry_after_seconds())
            except Exception:
                resp.headers["Retry-After"] = "120"
        return resp

    try:
        from prototipo.lab.auth import AuthError
    except Exception:  # pragma: no cover
        AuthError = None  # type: ignore[misc, assignment]

    try:
        from prototipo.lab.service import LabError
    except Exception:  # pragma: no cover
        LabError = None  # type: ignore[misc, assignment]

    if AuthError is not None:

        @app.exception_handler(AuthError)
        async def _auth_error_handler(request: Request, exc: AuthError) -> JSONResponse:
            api = api_error_from_exception(exc, where=_where_from_request(request))
            return json_error_response(
                api.code,
                where=api.where or _where_from_request(request),
                message=api.message,
                hint=api.hint,
                status_code=api.status_code,
            )

    if LabError is not None:

        @app.exception_handler(LabError)
        async def _lab_error_handler(request: Request, exc: LabError) -> JSONResponse:
            api = api_error_from_exception(exc, where=_where_from_request(request))
            return json_error_response(
                api.code,
                where=api.where or _where_from_request(request),
                message=api.message,
                hint=api.hint,
                status_code=api.status_code,
            )

    @app.exception_handler(PrototipoError)
    async def _prototipo_error_handler(request: Request, exc: PrototipoError) -> JSONResponse:
        where = _where_from_request(request)
        mapped = map_prototipo_error(exc, where=where)
        return json_error_response(
            mapped.code,
            where=mapped.where or where,
            message=mapped.message,
            hint=mapped.hint,
            status_code=mapped.status_code,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        where = _where_from_request(request)
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail and "message" in detail:
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "detail": {
                        "code": str(detail.get("code")),
                        "message": str(detail.get("message") or ""),
                        "where": str(detail.get("where") or where),
                        "hint": str(detail.get("hint") or ""),
                    }
                },
            )
        message = detail if isinstance(detail, str) else str(detail or "")
        mapped = _code_from_message(message)
        code = mapped or _code_from_status(exc.status_code)
        # 403 "Acceso bloqueado." ya mapea a SEC_IP_BLOCKED vía mensaje.
        return json_error_response(
            code,
            where=where,
            message=_user_message_for(code, message),
            status_code=exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        where = _where_from_request(request)
        errors = exc.errors()
        code = "VAL_REQUEST_BODY_INVALID"
        msg = ERRORS["VAL_REQUEST_BODY_INVALID"].message
        if errors:
            loc = " ".join(str(x) for x in (errors[0].get("loc") or ())).lower()
            err_msg = str(errors[0].get("msg") or msg)
            path = request.url.path
            if "techniques" in loc:
                low = err_msg.casefold()
                if "máximo" in low or "max" in low or "3" in low:
                    code = "VAL_COMPARE_MAX_TECHNIQUES"
                else:
                    code = "COMPARE_TECHNIQUES_MISSING"
                msg = ERRORS[code].message
            elif "message" in loc or "question" in loc or "text" in loc:
                code = "COMPARE_EMPTY_QUERY" if path.rstrip("/").endswith("compare") else "CHAT_EMPTY_QUERY"
                msg = ERRORS[code].message
            elif "rating" in loc:
                code = "LAB_RATING_VALIDATION"
                msg = ERRORS[code].message
            else:
                # Mensajes Pydantic en inglés no ayudan: catálogo + detalle corto.
                msg = ERRORS[code].message
                if err_msg and err_msg.casefold() not in _OPAQUE_HTTP_MESSAGES:
                    short = err_msg.strip()
                    if len(short) <= 160:
                        msg = f"{msg} ({short})"
        return json_error_response(code, where=where, message=msg, status_code=ERRORS[code].status)

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        _LOG.exception("Error no controlado en %s", _where_from_request(request))
        return json_error_response(
            "INFRA_INTERNAL_ERROR",
            where=_where_from_request(request),
            message=ERRORS["INFRA_INTERNAL_ERROR"].message,
            hint=ERRORS["INFRA_INTERNAL_ERROR"].hint,
            status_code=500,
        )
