"""Valida códigos FE_* del catálogo canónico (espejo cliente / sin front testeable)."""

from __future__ import annotations

import pytest

from prototipo.core.api_errors import ApiError, http_exception_from_api
from prototipo.core.error_catalog import ERRORS, build_detail, error_body

FE_CODES = (
    "FE_NETWORK_ERROR",
    "FE_TIMEOUT",
    "FE_FLOW_BRIEFING_LOAD",
    "FE_FLOW_FICHA_LOAD",
    "FE_FLOW_CHAT_LOAD",
    "FE_FLOW_COMPARE_LOAD",
    "FE_FLOW_RESUMEN_LOAD",
    "FE_CATALOG_FALLBACK",
    "FE_PROMPTS_FALLBACK",
)


@pytest.mark.parametrize("code", FE_CODES)
def test_fe_codes_en_catalogo(code: str):
    assert code in ERRORS
    entry = ERRORS[code]
    assert entry.message.strip()
    assert entry.status == 0 or entry.status >= 400


@pytest.mark.parametrize("code", FE_CODES)
def test_fe_codes_contrato_detail(code: str):
    detail = build_detail(code, where=f"fe:{code}")
    assert detail["code"] == code
    assert detail["message"]
    assert detail["where"] == f"fe:{code}"
    assert "hint" in detail

    http = http_exception_from_api(ApiError(code, where=f"fe/{code}"))
    assert http.detail["code"] == code
    assert http.detail["message"].strip()
    assert http.detail["where"] == f"fe/{code}"


def test_parse_api_error_helper_espejo():
    def parse_api_error(payload: dict) -> tuple[str, str]:
        detail = payload.get("detail")
        if isinstance(detail, dict):
            return str(detail.get("code") or ""), str(detail.get("message") or "")
        if isinstance(detail, str):
            return "", detail
        return "", ""

    raw = error_body("FE_TIMEOUT", where="fe")
    code, message = parse_api_error(raw)
    assert code == "FE_TIMEOUT"
    assert message.strip()
