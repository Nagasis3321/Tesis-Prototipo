"""Saludos y charla corta: no se busca en la KB ni se pega el contexto."""

from __future__ import annotations

import unicodedata

_PHRASES = {
    "hola",
    "holi",
    "holis",
    "holaa",
    "hello",
    "hi",
    "hey",
    "buen dia",
    "buenos dias",
    "buenas",
    "buenas tardes",
    "buenas noches",
    "que tal",
    "como estas",
    "como anda",
    "todo bien",
    "gracias",
    "muchas gracias",
    "ok",
    "okay",
    "okey",
    "dale",
    "listo",
    "perfecto",
    "quien sos",
    "que sos",
    "quien eres",
    "que eres",
    "who are you",
}

_SMALL_TOKENS = {
    "hola",
    "holi",
    "holis",
    "holaa",
    "hello",
    "hi",
    "hey",
    "buen",
    "buenos",
    "buena",
    "buenas",
    "dia",
    "dias",
    "tarde",
    "tardes",
    "noche",
    "noches",
    "que",
    "tal",
    "como",
    "estas",
    "anda",
    "andas",
    "todo",
    "bien",
    "gracias",
    "ok",
    "okay",
    "okey",
    "dale",
    "listo",
    "perfecto",
}


def normalize_talk(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed.lower() if not unicodedata.combining(ch))
    cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in stripped)
    return " ".join(cleaned.split())


def is_smalltalk(text: str) -> bool:
    compact = normalize_talk(text)
    if not compact:
        return False
    if compact in _PHRASES:
        return True
    tokens = compact.split()
    return 0 < len(tokens) <= 4 and all(token in _SMALL_TOKENS for token in tokens)


def smalltalk_reply(text: str) -> str:
    compact = normalize_talk(text)
    if compact in {"gracias", "muchas gracias"}:
        return (
            "De nada. Si tenés otra consulta de un trámite de Misiones, "
            "escribila y te oriento."
        )
    if any(
        marker in compact
        for marker in ("quien sos", "que sos", "quien eres", "que eres", "who are you")
    ):
        return (
            "Soy ElMisio, un asistente de consultas sobre los diferentes Organismos de Misiones, "
            "en que puedo ayudarte hoy?."
        )
    return (
        "Hola, soy ElMisio. Puedo orientarte en trámites de Misiones "
        "(DNI, EMSA, municipalidad, salud, transporte y más). "
        "¿Qué necesitás hacer?"
    )
