"""Pool de preguntas gold / stubs de técnicas para stress y personas."""

from __future__ import annotations

from typing import Any

CHOICES = ("A", "B", "C")
DEFAULT_TECHNIQUES = ["identity", "truncate_chars", "pruning"]


def _load_gold_prompts() -> list[str]:
    try:
        from prototipo.lab.seed import GOLD  # type: ignore

        out = [str(item.get("prompt") or "").strip() for item in GOLD]
        return [q for q in out if q]
    except Exception:
        return [
            "¿Cómo tramito el DNI en RENAPER?",
            "¿Qué es el boleto estudiantil provincial?",
            "¿Cómo denuncio un corte de luz ante EMSA?",
            "¿Cómo saco un turno en el Hospital Madariaga?",
            "¿Cómo obtengo la clave fiscal de ATM Misiones?",
            "¿Cuál es el horario de la oficina comercial de EMSA en Posadas?",
            "¿Qué documentos pide ALEGRAMED para un turno de especialista?",
            "¿Dónde pago la factura de EMSA?",
            "¿Cómo tramito el boleto estudiantil gratuito en Posadas?",
            "¿Qué es ElMisio?",
        ]


QUESTIONS: list[str] = _load_gold_prompts()


def question_at(i: int) -> str:
    if not QUESTIONS:
        return f"consulta-test-{i}"
    return QUESTIONS[i % len(QUESTIONS)]


def assigned_methods_from_bundle(body: dict[str, Any] | None) -> list[str]:
    if not isinstance(body, dict):
        return []
    people = body.get("participants") or body.get("people") or []
    if isinstance(body.get("participant"), dict):
        people = [body["participant"]]
    person: dict[str, Any] = {}
    if isinstance(people, list) and people and isinstance(people[0], dict):
        person = people[0]
    elif isinstance(body.get("assigned"), dict):
        return [str(m).strip() for m in (body["assigned"].get("method_ids") or []) if str(m).strip()]
    assigned = person.get("assigned") if isinstance(person, dict) else None
    if not isinstance(assigned, dict):
        # session_bundle a veces trae assigned en raíz / current
        cur = body.get("current") if isinstance(body.get("current"), dict) else {}
        assigned = cur.get("assigned") if isinstance(cur, dict) else None
    if not isinstance(assigned, dict):
        return []
    return [str(m).strip() for m in (assigned.get("method_ids") or []) if str(m).strip()]
