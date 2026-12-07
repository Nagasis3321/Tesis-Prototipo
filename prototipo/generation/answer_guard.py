"""Guardas de respuesta alrededor del LLM (todas las rutas: compare, stream, chat).

Dos guardas simples y deterministas:

* **Pre-LLM** — si el contexto que llegaría al modelo está vacío o es basura
  (casi sin texto, en bucle, o solo la pregunta repetida) se responde
  «Eso no figura en la información disponible.» **sin llamar al LLM**
  (ahorra la latencia y los tokens de esa llamada).
* **Post-LLM** — si el modelo devolvió prácticamente la pregunta (eco), se
  trata como «no figura».

No toca mensajes de charla (saludos, gracias, fuera de tema): esos los
resuelve el filtro local antes y aquí se dejan pasar sin modificar.
Tampoco corta si hay historial con trámites: ahí el modelo puede responder
con lo ya dicho en el hilo.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from prototipo.core.context import LlmResult, PackedPrompt

NO_FIGURA_ANSWER = "Eso no figura en la información disponible."

_CONTEXT_PREFIXES = ("Contexto de documentos",)
_MIN_ALNUM = 10  # menos que esto no es un hecho aprovechable
_ECHO_RATIO = 0.85


@dataclass(frozen=True)
class PromptParts:
    question: str
    context: str
    has_context_turn: bool
    history_has_answer: bool


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFKD", (text or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def prompt_parts(prompt: PackedPrompt) -> PromptParts:
    """Extrae pregunta actual, contexto de documentos e info de historial."""
    messages = list(getattr(prompt, "messages", None) or [])
    question = ""
    last_user_idx = -1
    for idx in range(len(messages) - 1, -1, -1):
        if getattr(messages[idx], "role", "") == "user":
            question = (messages[idx].content or "").strip()
            last_user_idx = idx
            break
    context = ""
    has_ctx = False
    history_has_answer = False
    for idx, turn in enumerate(messages):
        content = turn.content or ""
        role = getattr(turn, "role", "")
        if role == "system" and content.startswith(_CONTEXT_PREFIXES):
            has_ctx = True
            _, _, rest = content.partition("\n")
            context = (context + "\n" + rest).strip() if context else rest.strip()
        elif role == "assistant" and idx < last_user_idx and content.strip():
            history_has_answer = True
    return PromptParts(
        question=question,
        context=context,
        has_context_turn=has_ctx,
        history_has_answer=history_has_answer,
    )


def context_is_unusable(context: str, question: str = "") -> str:
    """Devuelve el motivo si el contexto no sirve ("" si es usable)."""
    text = (context or "").strip()
    if not text:
        return "empty"
    folded = _fold(text)
    alnum = re.sub(r"[^a-z0-9]", "", folded)
    if len(alnum) < _MIN_ALNUM:
        return "too_short"
    words = folded.split()
    if len(words) >= 12 and len(set(words)) / len(words) < 0.25:
        return "repetitive"
    fq = _fold(question)
    if fq and len(folded) <= int(len(fq) * 1.5) + 16:
        if SequenceMatcher(None, folded, fq).ratio() >= _ECHO_RATIO:
            return "question_only"
    return ""


def is_question_echo(answer: str, question: str) -> bool:
    """True si la respuesta es (casi) la pregunta repetida."""
    fa, fq = _fold(answer), _fold(question)
    if not fa or not fq:
        return False
    if fa == fq:
        return True
    if len(fa) <= int(len(fq) * 1.4) + 12:
        if SequenceMatcher(None, fa, fq).ratio() >= _ECHO_RATIO:
            return True
        if fq in fa and len(fa) <= len(fq) + 14:
            return True
    return False


def _is_chitchat(question: str) -> bool:
    """Charla/fuera de tema: la resuelve el filtro local, no esta guarda."""
    try:
        from prototipo.core.message_filter import MODE_SIMPLE, filter_message

        return filter_message(question, None).mode == MODE_SIMPLE
    except Exception:  # noqa: BLE001
        return True  # ante la duda, no cortar


def _guard_result(prompt: PackedPrompt, reason: str, *, stage: str, base: LlmResult | None = None) -> LlmResult:
    extras: dict[str, Any] = dict(getattr(base, "extras", None) or {})
    extras["answer_guard"] = stage
    extras["answer_guard_reason"] = reason
    if stage == "pre_llm":
        extras["llm_skipped"] = True
    return LlmResult(
        text=NO_FIGURA_ANSWER,
        tokens_in=0 if stage == "pre_llm" else getattr(base, "tokens_in", 0),
        tokens_out=max(1, len(NO_FIGURA_ANSWER) // 4) if stage == "pre_llm" else getattr(base, "tokens_out", 0),
        latency_ms=0 if stage == "pre_llm" else int(getattr(base, "latency_ms", 0) or 0),
        model=("answer_guard" if stage == "pre_llm" else getattr(base, "model", "")),
        provider=("answer_guard" if stage == "pre_llm" else getattr(base, "provider", "")),
        extras=extras,
    )


def pre_llm_guard(prompt: PackedPrompt) -> LlmResult | None:
    """Respuesta «no figura» sin LLM si el contexto es vacío o basura; si no, None."""
    parts = prompt_parts(prompt)
    if not parts.question:
        return None
    if parts.history_has_answer:
        return None  # puede responderse desde el hilo
    if not parts.has_context_turn:
        # Sin turno de contexto: o es charla (la maneja el filtro) o no hay KB.
        if _is_chitchat(parts.question):
            return None
        return _guard_result(prompt, "empty", stage="pre_llm")
    reason = context_is_unusable(parts.context, parts.question)
    if reason:
        return _guard_result(prompt, reason, stage="pre_llm")
    return None


def post_llm_guard(prompt: PackedPrompt, result: LlmResult) -> LlmResult:
    """Si la respuesta es un eco de la pregunta, la reemplaza por «no figura»."""
    if result is None:
        return result
    parts = prompt_parts(prompt)
    question = parts.question
    if len(_fold(question).split()) < 3:
        return result  # «hola» → «¡Hola!» no es un eco defectuoso
    if not parts.has_context_turn and _is_chitchat(question):
        return result
    if is_question_echo(result.text or "", question):
        return _guard_result(prompt, "question_echo", stage="post_llm", base=result)
    return result


def guarded_complete(llm: Any, prompt: PackedPrompt) -> LlmResult:
    """`llm.complete(prompt)` con ambas guardas. Úsalo en cualquier ruta."""
    if getattr(llm, "name", "") == "echo":
        # El Echo (LLM bloqueado/tests) repite la pregunta por diseño.
        return llm.complete(prompt)
    skipped = pre_llm_guard(prompt)
    if skipped is not None:
        return skipped
    return post_llm_guard(prompt, llm.complete(prompt))
