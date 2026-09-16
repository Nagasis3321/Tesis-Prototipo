"""Filtro local de mensajes: dos modos de respuesta, sin LLM externo.

`simple` — charla trivial o sin uso de la KB. Una sola respuesta, sin
opciones A/B/C ni puntuación, sin retrieve ni técnicas de compresión.

`context` — consulta de trámite o follow-up del hilo. Corre S4–S5 y,
en compare, hasta tres técnicas en paralelo.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, Optional, Sequence, Union

from prototipo.core.chitchat import is_smalltalk, normalize_talk, smalltalk_reply

HistoryItem = Union[str, dict[str, Any], Any]

MODE_SIMPLE = "simple"
MODE_CONTEXT = "context"

ResponseMode = str


class Intent(str, Enum):
    GREETING = "greeting"
    THANKS = "thanks"
    IDENTITY = "identity"
    ACK = "ack"
    OFF_TOPIC = "off_topic"
    TRAMITE = "tramite"
    FOLLOWUP = "followup"


_IDENTITY = {
    "quien sos",
    "que sos",
    "quien eres",
    "que eres",
    "who are you",
}
_THANKS = {"gracias", "muchas gracias"}
_ACK = {
    "ok",
    "okay",
    "okey",
    "dale",
    "listo",
    "perfecto",
    "si",
    "sip",
    "va",
}

_TRAMITE_PHRASES = (
    "agencia tributaria",
    "clave fiscal",
    "situacion fiscal",
    "situación fiscal",
    "carta organica",
    "boleto estudiantil",
    "certificado de domicilio",
    "documento nacional",
    "licencia de conducir",
    "hospital publico",
    "hospital madariaga",
    "mi anses",
    "cuadros tarifarios",
    "vacuna antigripal",
    "calendario de vacunacion",
    "calendario de vacunación",
)

_TRAMITE_TOKENS = {
    "anses",
    "arancel",
    "atiende",
    "atm",
    "boleto",
    "castracion",
    "certificado",
    "clave",
    "comisaria",
    "conducir",
    "constancia",
    "costo",
    "cuanto",
    "cuando",
    "cuil",
    "dni",
    "documentos",
    "documento",
    "domicilio",
    "donde",
    "adonde",
    "emsa",
    "estudiantil",
    "factura",
    "fiscal",
    "fotocopia",
    "horario",
    "horarios",
    "hospital",
    "imusa",
    "inscripcion",
    "licencia",
    "madariaga",
    "municipalidad",
    "organismo",
    "organismos",
    "partida",
    "posadas",
    "prorroga",
    "renaper",
    "renovar",
    "requisito",
    "requisitos",
    "sede",
    "sedes",
    "sube",
    "tarifario",
    "tramite",
    "tramites",
    "tramitar",
    "tramito",
    "transporte",
    "tributaria",
    "turno",
    "turnos",
    "vacuna",
    "vacunas",
    "vacunacion",
    "vacunatorio",
    "vacunatorios",
    "antigripal",
    "calendario",
    "gripe",
}

_FOLLOWUP_PHRASES = (
    "y el",
    "y la",
    "y los",
    "y las",
    "y eso",
    "y aquello",
    "lo anterior",
    "lo ultimo",
    "decime mas",
    "mas info",
    "mas datos",
    "sirve si",
    "y ahi",
    "y alla",
    "y despues",
    "que documentos",
    "que mas",
    "y el horario",
    "y los requisitos",
)

_OFF_TOPIC_REPLY = (
    "Puedo orientarte en trámites de Misiones "
    "(DNI, EMSA, municipalidad, salud, transporte y más). "
    "¿Qué trámite necesitás hacer?"
)


@dataclass(frozen=True)
class FilterDecision:
    mode: str
    intent: str
    reply: str = ""
    reason: str = ""

    @property
    def needs_rating(self) -> bool:
        return self.mode == MODE_CONTEXT

    @property
    def is_simple(self) -> bool:
        return self.mode == MODE_SIMPLE


def _history_texts(history: Optional[Iterable[HistoryItem]]) -> list[str]:
    texts: list[str] = []
    for item in history or []:
        if isinstance(item, str):
            texts.append(item)
            continue
        content = getattr(item, "content", None)
        if content is None and isinstance(item, dict):
            content = item.get("content")
        texts.append(str(content or ""))
    return texts


def _intent_for_smalltalk(compact: str) -> str:
    if compact in _THANKS:
        return Intent.THANKS.value
    if compact in _IDENTITY or any(marker in compact for marker in _IDENTITY):
        return Intent.IDENTITY.value
    if compact in _ACK:
        return Intent.ACK.value
    return Intent.GREETING.value


def has_tramite_signal(text: str) -> bool:
    compact = normalize_talk(text)
    if not compact:
        return False
    if any(phrase in compact for phrase in _TRAMITE_PHRASES):
        return True
    tokens = set(compact.split())
    return bool(tokens & _TRAMITE_TOKENS)


def is_followup(text: str) -> bool:
    compact = normalize_talk(text)
    if not compact:
        return False
    if compact.startswith("y ") or compact.startswith("y el") or compact.startswith("y la"):
        return True
    return any(phrase in compact for phrase in _FOLLOWUP_PHRASES)


def should_search_history_questions(text: str) -> bool:
    """Buscar chunks de preguntas previas solo si el turno actual es follow-up
    y no nombra su propio trámite. Cada pregunta nueva toma la fuente de verdad.
    """
    if not is_followup(text):
        return False
    from prototipo.evaluation.answer_logic import infer_domain

    return infer_domain(text) is None


def history_has_tramite(history: Optional[Iterable[HistoryItem]]) -> bool:
    return any(has_tramite_signal(item) for item in _history_texts(history))


def simple_reply(intent: str, text: str = "") -> str:
    if intent == Intent.OFF_TOPIC.value:
        return _OFF_TOPIC_REPLY
    return smalltalk_reply(text)


def filter_message(
    text: str,
    history: Optional[Sequence[HistoryItem]] = None,
) -> FilterDecision:
    compact = normalize_talk(text)
    if not compact:
        return FilterDecision(
            mode=MODE_SIMPLE,
            intent=Intent.ACK.value,
            reply=simple_reply(Intent.ACK.value, text),
            reason="empty",
        )
    if has_tramite_signal(text):
        intent = Intent.FOLLOWUP.value if is_followup(text) else Intent.TRAMITE.value
        return FilterDecision(
            mode=MODE_CONTEXT,
            intent=intent,
            reason="tramite_signal",
        )
    if is_followup(text) and history_has_tramite(history):
        return FilterDecision(
            mode=MODE_CONTEXT,
            intent=Intent.FOLLOWUP.value,
            reason="followup_with_history",
        )
    if is_smalltalk(text):
        intent = _intent_for_smalltalk(compact)
        return FilterDecision(
            mode=MODE_SIMPLE,
            intent=intent,
            reply=simple_reply(intent, text),
            reason="smalltalk",
        )
    return FilterDecision(
        mode=MODE_SIMPLE,
        intent=Intent.OFF_TOPIC.value,
        reply=simple_reply(Intent.OFF_TOPIC.value, text),
        reason="no_content",
    )
