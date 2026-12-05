"""Cobertura del catálogo canónico vs códigos usados en tests."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from prototipo.core.error_catalog import ALL_ERRORS, ERRORS, ERROR_CATALOG, get_error
from prototipo.tests.test_error_reporting import FORCED_CODES

TESTS_DIR = Path(__file__).resolve().parent


def test_catalog_tiene_al_menos_45_codigos():
    assert len(ALL_ERRORS) >= 45
    assert len(ALL_ERRORS) == 90
    assert len(ERRORS) == len(ALL_ERRORS)
    assert ERROR_CATALOG is ERRORS or set(ERROR_CATALOG) == set(ERRORS)


def test_cada_entrada_tiene_campos_requeridos():
    for item in ALL_ERRORS:
        assert item.code in ERRORS
        assert isinstance(item.status, int)
        assert item.status == 0 or 200 <= item.status < 600
        assert item.message and item.message.strip()
        assert isinstance(item.hint, str)
        assert isinstance(item.where, str)


def test_get_error_desconocido_falla():
    with pytest.raises(KeyError):
        get_error("CODIGO_INVENTADO_XYZ")


def test_forced_codes_existen_en_catalogo():
    missing = [c for c in FORCED_CODES if c not in ERRORS]
    assert not missing, f"Códigos en tests ausentes del catálogo: {missing}"
    assert len(FORCED_CODES) >= 45


def test_prefijos_canonicos_presentes():
    prefixes = (
        "AUTH_",
        "LAB_",
        "CHAT_",
        "COMPARE_",
        "RESEARCH_",
        "SEC_",
        "INFRA_",
        "VAL_",
        "FE_",
    )
    codes = {e.code for e in ALL_ERRORS}
    for prefix in prefixes:
        assert any(c.startswith(prefix) for c in codes), f"Falta familia {prefix}"


def _string_literals(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add(node.value)
    return found


def test_codigos_literales_en_test_error_reporting_estan_catalogados():
    path = TESTS_DIR / "test_error_reporting.py"
    seeming = {
        s
        for s in _string_literals(path)
        if "_" in s
        and s.upper() == s
        and any(
            s.startswith(p)
            for p in (
                "AUTH_",
                "LAB_",
                "CHAT_",
                "COMPARE_",
                "RESEARCH_",
                "SEC_",
                "INFRA_",
                "VAL_",
                "FE_",
            )
        )
    }
    missing = sorted(seeming - set(ERRORS))
    assert not missing, f"Literales de código sin entrada en catálogo: {missing}"
