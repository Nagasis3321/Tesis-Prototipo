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
    history_text: str = ""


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
    history_chunks: list[str] = []
    for idx, turn in enumerate(messages):
        content = turn.content or ""
        role = getattr(turn, "role", "")
        if role == "system" and content.startswith(_CONTEXT_PREFIXES):
            has_ctx = True
            _, _, rest = content.partition("\n")
            context = (context + "\n" + rest).strip() if context else rest.strip()
        elif role in {"user", "assistant"} and idx < last_user_idx and content.strip():
            history_chunks.append(content.strip())
            if role == "assistant":
                history_has_answer = True
    return PromptParts(
        question=question,
        context=context,
        has_context_turn=has_ctx,
        history_has_answer=history_has_answer,
        history_text="\n".join(history_chunks),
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


_MONEY_RE = re.compile(r"\$\s*\d+(?:[.,]\d{3})*(?:[.,]\d{1,2})?")
_TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
_PHONE_RE = re.compile(r"\b(?:0800|0376\d?|376\d?)[-\s.]?\d{3,4}[-\s.]?\d{2,4}\b")
_THOUSANDS_RE = re.compile(r"(?<=\d)[.,](?=\d{3}(?!\d))")
_ZERO_DEC_RE = re.compile(r"[.,]00\b")
_DIGIT_SEP_RE = re.compile(r"(?<=\d)[-\s.]+(?=\d)")


def _norm_money_str(raw: str) -> str:
    s = (raw or "").replace("$", "").strip()
    s = _ZERO_DEC_RE.sub("", s)
    prev = None
    while prev != s:
        prev = s
        s = _THOUSANDS_RE.sub("", s)
    return s


def _normalize_ref_numbers(text: str) -> str:
    s = _ZERO_DEC_RE.sub("", text or "")
    prev = None
    while prev != s:
        prev = s
        s = _THOUSANDS_RE.sub("", s)
    return s


def find_ungrounded_facts(answer: str, reference: str) -> tuple[list[str], int]:
    """Detecta montos ($), horarios (HH:MM) y teléfonos en `answer` ausentes en `reference`.

    Devuelve `(ungrounded_facts, total_facts_checked)`. Regex puro (<1 ms).
    Normaliza separadores de miles (`7.500`/`7,500`/`7500`), horarios (`07:00`/`7:00`,
    y `8:00` frente a `8 a 14` / `8 hs`) y separadores de teléfonos (`0800-555-3672`).
    """
    ans = answer or ""
    ref = reference or ""
    norm_ref_nums = _normalize_ref_numbers(ref)
    compact_ref_digits = _DIGIT_SEP_RE.sub("", ref)
    ref_times = {
        f"{int(h)}:{m}"
        for h, m in _TIME_RE.findall(ref)
    }

    ungrounded: list[str] = []
    seen_keys: set[str] = set()
    total = 0

    for match in _MONEY_RE.finditer(ans):
        raw = match.group(0).strip()
        norm = _norm_money_str(raw)
        if not norm:
            continue
        key = f"money:{norm}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        total += 1
        if not re.search(rf"(?<!\d){re.escape(norm)}(?!\d)", norm_ref_nums):
            ungrounded.append(f"money:{raw}")

    for match in _TIME_RE.finditer(ans):
        h_str, m_str = match.group(1), match.group(2)
        hh = int(h_str)
        norm_t = f"{hh}:{m_str}"
        key = f"time:{norm_t}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        total += 1
        grounded = norm_t in ref_times
        if not grounded and m_str == "00":
            grounded = bool(
                re.search(
                    rf"\b0?{hh}\s*(?:hs?|horas?|a\s+\d|y\s+\d)\b",
                    ref,
                    re.IGNORECASE,
                )
            )
        if not grounded:
            ungrounded.append(f"time:{match.group(0)}")

    for match in _PHONE_RE.finditer(ans):
        raw = match.group(0).strip()
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 8:
            continue
        key = f"phone:{digits}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        total += 1
        variants = {digits}
        if digits.startswith("0376"):
            variants.add(digits[1:])
        elif digits.startswith("376"):
            variants.add("0" + digits)
        if not any(v in compact_ref_digits for v in variants):
            ungrounded.append(f"phone:{raw}")

    return ungrounded, total


def post_llm_guard(prompt: PackedPrompt, result: LlmResult) -> LlmResult:
    """Guarda post-LLM: eco de pregunta y cifras concretas sin respaldo en contexto."""
    if result is None:
        return result
    parts = prompt_parts(prompt)
    question = parts.question
    if len(_fold(question).split()) < 3:
        return result  # «hola» → «¡Hola!» no es un eco defectuoso
    if not parts.has_context_turn and _is_chitchat(question):
        return result
    answer_text = result.text or ""
    if is_question_echo(answer_text, question):
        return _guard_result(prompt, "question_echo", stage="post_llm", base=result)
    if parts.has_context_turn and answer_text.strip():
        reference = "\n".join(
            chunk for chunk in (parts.context, parts.history_text, question) if chunk
        )
        ungrounded, total_facts = find_ungrounded_facts(answer_text, reference)
        if ungrounded:
            if total_facts > 0 and len(ungrounded) == total_facts:
                guarded = _guard_result(
                    prompt, "ungrounded_facts", stage="post_llm", base=result
                )
                guarded.extras["ungrounded_facts"] = ungrounded
                guarded.extras["ungrounded_original_preview"] = answer_text[:200]
                return guarded
            extras: dict[str, Any] = dict(getattr(result, "extras", None) or {})
            extras["ungrounded_facts"] = ungrounded
            extras["answer_guard_warning"] = "partial_ungrounded_facts"
            return LlmResult(
                text=result.text,
                tokens_in=result.tokens_in,
                tokens_out=result.tokens_out,
                latency_ms=result.latency_ms,
                model=result.model,
                provider=result.provider,
                extras=extras,
            )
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
