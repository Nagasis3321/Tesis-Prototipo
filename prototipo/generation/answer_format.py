"""Limpia la salida del LLM: texto ciudadano, sin CoT ni markdown de encabezado."""

from __future__ import annotations

import re
from dataclasses import replace

from prototipo.core.context import LlmResult

MISSING_CONTEXT = "No figura en la información disponible."

_FRAGMENTS_RE = re.compile(
    r"^\s*No hay fragmentos de tr[aá]mites para armar una respuesta",
    re.IGNORECASE,
)
_RESPUESTA_RE = re.compile(
    r"(?is)(?:^|\n)\s*Respuesta\s*:\s*",
)
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
_HEADING_RE = re.compile(r"^#{1,6}\s+")
_HR_RE = re.compile(r"^\s*-{3,}\s*$")
_TITLE_ONLY_RE = re.compile(r"^[^.\n]{1,48}:\s*$")
_CLOSER_RE = re.compile(
    r"(?:\n+\s*)?¿Necesit[aá]s(?:\s+\S+){0,24}\?\s*$",
    re.IGNORECASE,
)

_COT_LINE_RE = re.compile(
    r"(?i)^(?:\s*)(?:"
    r"an[aá]lisis interno"
    r"|clasificaci[oó]n\s*:"
    r"|checklist"
    r"|historial\s*:"
    r"|contexto de documentos"
    r"|consulta actual\s*:"
    r"|banda\s*:"
    r"|campo pedido\s*:"
    r"|organismo dominante\s*:"
    r"|tipo de consulta"
    r"|antes de responder"
    r")\b"
)


def sanitize_citizen_answer(text: str) -> str:
    raw = (text or "").replace("\r\n", "\n").strip()
    if not raw:
        return ""
    if _FRAGMENTS_RE.match(raw):
        return MISSING_CONTEXT

    body = raw
    parts = _RESPUESTA_RE.split(body)
    if len(parts) > 1:
        body = parts[-1].strip()

    cleaned: list[str] = []
    for line in body.split("\n"):
        stripped = line.strip()
        if _HR_RE.match(stripped):
            continue
        if _COT_LINE_RE.match(stripped):
            continue
        stripped = _HEADING_RE.sub("", stripped)
        stripped = _BOLD_RE.sub(r"\1", stripped).strip()
        if _TITLE_ONLY_RE.match(stripped):
            continue
        cleaned.append(stripped)

    while cleaned and not cleaned[0]:
        cleaned.pop(0)
    while cleaned and not cleaned[-1]:
        cleaned.pop()

    # Colapsa más de un renglón vacío.
    compact: list[str] = []
    blank = False
    for line in cleaned:
        if not line:
            if not blank:
                compact.append("")
            blank = True
            continue
        compact.append(line)
        blank = False

    out = "\n".join(compact).strip()
    out = _CLOSER_RE.sub("", out).strip()
    if not out or _COT_LINE_RE.match(out):
        return MISSING_CONTEXT
    return out


def sanitize_llm_result(result: LlmResult) -> LlmResult:
    text = sanitize_citizen_answer(result.text or "")
    if text == (result.text or "").strip():
        return result
    return replace(result, text=text)
