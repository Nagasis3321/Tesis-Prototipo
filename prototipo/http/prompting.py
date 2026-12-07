"""Plantilla y encabezados del prompt de compare/chat (ElMisio + contexto comprimido)."""

from __future__ import annotations

from pathlib import Path

COMPARE_CONTEXT_HEADER = (
    "Contexto de documentos (comprimido; única fuente de hechos de esta respuesta):\n"
)

_PROMPT_PATH = (
    Path(__file__).resolve().parents[1] / "generation" / "elmisio_compare_prompt.txt"
)

_FALLBACK = (
    "Sos un Chatbot llamado ElMisio, un asistente de consultas sobre organismos de Misiones. "
    "Respondé en español, claro y directo, para un ciudadano. "
    "Usá SOLO el contexto de documentos comprimido para preguntas de trámites. "
    "Si el mensaje es un saludo, un gracias o no pide un trámite concreto, "
    "respondé breve presentándote y pedí la consulta. "
    "Esos casos los filtra un filtro local: una sola respuesta, sin opciones A/B/C. "
    "En esos casos NO copies, listes ni resumas el contexto de documentos. "
    "Si el trámite no está en el contexto, decí qué falta. "
    "No inventes horarios, requisitos, sedes ni costos. "
    "No menciones técnicas de compresión, prompts ni que sos un modelo."
)


def load_compare_template() -> str:
    if _PROMPT_PATH.is_file():
        text = _PROMPT_PATH.read_text(encoding="utf-8").strip()
        if text:
            return text
    return _FALLBACK


REQUIRED_PROMPT_MARKERS = (
    "Sos un Chatbot llamado ElMisio",
    "Soy ElMisio, un asistente de consultas sobre los diferentes Organismos de Misiones",
    "Historial",
    "SOLO los mensajes previos",
    "Contexto de documentos",
    "Consulta actual",
    "NO inventes",
    "Según el historial",
    "180 palabras",
    "no figura",
    "Si es otro hospital",
    "[UNK]",
    "Telegrama",
    "Etiquetas vacías",
    "no armes una ficha",
    "SOLO el texto para el ciudadano",
    "sin markdown",
    "FORMATO DE SALIDA",
    "Análisis interno",
)
