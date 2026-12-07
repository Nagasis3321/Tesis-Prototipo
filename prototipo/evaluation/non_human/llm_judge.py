"""Juez LLM (Gemini) para las 3 métricas RAGAS reference-free del anteproyecto.

Usa el mismo Gemini del prototipo (Anthropic quedó deshabilitado). Devuelve
JSON con scores 0–1 por faithfulness / answer_relevancy / context_precision,
mirando la tripleta real. Si el juez falla se cae al juez por contenido y se
abre un corte (cooldown) para no repetir llamadas fallidas en cada consulta.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from typing import Any, Optional

from prototipo.evaluation.non_human.contract import ready_ragas
from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

_LOG = logging.getLogger(__name__)

# Tope de contexto al juez: baja latencia/costo sin vaciar la señal.
_MAX_CTX_CHARS = 4000
_MAX_ANSWER_CHARS = 2500

_SYSTEM = """Sos un evaluador automático de sistemas RAG (métricas estilo RAGAS).
Respondé SOLO un JSON válido, sin markdown, con exactamente estas claves:
{
  "faithfulness": <float 0..1>,
  "answer_relevancy": <float 0..1>,
  "context_precision": <float 0..1>,
  "rationale": "<una oración>"
}

Definiciones:
- faithfulness: fracción de afirmaciones de la RESPUESTA que se sostienen en el CONTEXTO (1 = sin alucinación).
- answer_relevancy: qué tan bien la RESPUESTA atiende la PREGUNTA (no mide factualidad).
- context_precision: qué tan útil/relevante es el CONTEXTO aportado para responder la PREGUNTA.
Si el contexto está vacío o es irrelevante, bajá faithfulness y context_precision.
Si la respuesta no habla de la pregunta, bajá answer_relevancy.
"""

# Corte tras un fallo del juez: evita 3 llamadas fallidas por consulta (una por brazo).
_BREAKER_LOCK = threading.Lock()
_BREAKER_UNTIL = 0.0
_BREAKER_REASON = ""


def _breaker_cooldown_s() -> float:
    raw = (os.environ.get("TESIS_RAGAS_JUDGE_COOLDOWN_S") or "").strip()
    try:
        return max(0.0, float(raw)) if raw else 120.0
    except ValueError:
        return 120.0


def _breaker_open() -> str:
    """Devuelve el motivo si el corte sigue abierto, o '' si se puede llamar."""
    with _BREAKER_LOCK:
        if _BREAKER_UNTIL and time.monotonic() < _BREAKER_UNTIL:
            return _BREAKER_REASON or "breaker_open"
    return ""


def _breaker_trip(reason: str) -> None:
    global _BREAKER_UNTIL, _BREAKER_REASON
    cooldown = _breaker_cooldown_s()
    if cooldown <= 0:
        return
    with _BREAKER_LOCK:
        _BREAKER_UNTIL = time.monotonic() + cooldown
        _BREAKER_REASON = reason[:200]


def _breaker_reset() -> None:
    global _BREAKER_UNTIL, _BREAKER_REASON
    with _BREAKER_LOCK:
        _BREAKER_UNTIL = 0.0
        _BREAKER_REASON = ""


def judge_model_name() -> str:
    """Modelo Gemini del juez (PROTOTIPO_RAGAS_JUDGE_MODEL o el modelo runtime)."""
    from prototipo.secrets import gemini_model

    raw = (os.environ.get("PROTOTIPO_RAGAS_JUDGE_MODEL") or "").strip()
    return raw or gemini_model()


@dataclass
class LlmJudgeEngine:
    """Juez Gemini; si falla, cae al ContentJudgeEngine (sigue siendo por contenido)."""

    model: Optional[str] = None
    temperature: float = 0.0
    max_tokens: int = 600
    fallback: ContentJudgeEngine | None = None

    def _fallback_score(
        self,
        *,
        question: str,
        answer: str,
        contexts: list[str],
        retrieved_contexts: Optional[list[str]],
        compressed_context: Optional[str],
        error: str = "",
    ) -> dict[str, Any]:
        out = (self.fallback or ContentJudgeEngine()).score(
            question=question,
            answer=answer,
            contexts=contexts,
            retrieved_contexts=retrieved_contexts,
            compressed_context=compressed_context,
        )
        if error:
            out["extras"] = {**(out.get("extras") or {}), "llm_judge_error": error}
        return out

    def score(
        self,
        *,
        question: str,
        answer: str,
        contexts: list[str],
        reference: Optional[str] = None,
        retrieved_contexts: Optional[list[str]] = None,
        compressed_context: Optional[str] = None,
    ) -> dict[str, Any]:
        del reference
        from prototipo.secrets import gemini_api_key, live_llm_enabled

        fb_args = dict(
            question=question,
            answer=answer,
            contexts=contexts,
            retrieved_contexts=retrieved_contexts,
            compressed_context=compressed_context,
        )
        if not live_llm_enabled() or not gemini_api_key():
            return self._fallback_score(**fb_args)

        open_reason = _breaker_open()
        if open_reason:
            return self._fallback_score(**fb_args, error=f"breaker_open: {open_reason}")

        # Faithfulness mira C_comp (contexts / compressed_context).
        cleaned = [str(c).strip() for c in (contexts or []) if str(c).strip()]
        if not cleaned and compressed_context:
            from prototipo.evaluation.non_human.engine import contexts_from_text

            cleaned = contexts_from_text(compressed_context)
        ctx_block = "\n---\n".join(cleaned) if cleaned else "(vacío)"
        if len(ctx_block) > _MAX_CTX_CHARS:
            ctx_block = ctx_block[:_MAX_CTX_CHARS] + "\n…[contexto truncado para el juez]"
        answer_block = (answer or "").strip()
        if len(answer_block) > _MAX_ANSWER_CHARS:
            answer_block = answer_block[:_MAX_ANSWER_CHARS] + "\n…[respuesta truncada para el juez]"
        user = (
            f"PREGUNTA:\n{question.strip()}\n\n"
            f"CONTEXTO:\n{ctx_block}\n\n"
            f"RESPUESTA:\n{answer_block}\n"
        )
        model = self.model or judge_model_name()
        try:
            raw = self._complete(model=model, user=user)
            parsed = _parse_scores(raw)
            if parsed is None:
                _LOG.warning("llm_judge: JSON inválido; fallback contenido")
                return self._fallback_score(**fb_args, error="json_invalido")
            _breaker_reset()
            payload = ready_ragas(
                faithfulness=parsed["faithfulness"],
                answer_relevancy=parsed["answer_relevancy"],
                context_precision=parsed["context_precision"],
                judge_model=self.model or model,
                extras={
                    "engine": "llm_judge",
                    "judge_provider": "gemini",
                    "rationale": parsed.get("rationale"),
                    "contexts_n": len(cleaned),
                },
            )
            payload["source"] = "es2024ragas"
            return payload
        except Exception as exc:  # noqa: BLE001
            _LOG.warning("llm_judge falló (%s); fallback contenido", type(exc).__name__)
            detail = f"{type(exc).__name__}: {exc}"
            _breaker_trip(detail)
            return self._fallback_score(**fb_args, error=detail)

    def _complete(self, *, model: str, user: str) -> str:
        from google import genai
        from google.genai import types

        from prototipo.adapters.gemini.llm import _model_candidates, _response_text
        from prototipo.secrets import gemini_api_key

        client = genai.Client(api_key=gemini_api_key())
        config = types.GenerateContentConfig(
            temperature=float(self.temperature),
            max_output_tokens=int(self.max_tokens),
            system_instruction=_SYSTEM,
            response_mime_type="application/json",
        )
        last_error: Exception | None = None
        for candidate in _model_candidates(model):
            try:
                response = client.models.generate_content(
                    model=candidate, contents=user, config=config
                )
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                # Modelo inexistente: probar el siguiente; el resto sube al breaker.
                if "404" in str(exc) or "NOT_FOUND" in str(exc).upper():
                    continue
                raise
            self.model = candidate
            return _response_text(response)
        raise last_error or RuntimeError("llm_judge: sin respuesta del juez")


def _parse_scores(raw: str) -> Optional[dict[str, Any]]:
    text = (raw or "").strip()
    if not text:
        return None
    fence = re.search(r"\{[\s\S]*\}", text)
    if fence:
        text = fence.group(0)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    try:
        return {
            "faithfulness": float(data["faithfulness"]),
            "answer_relevancy": float(data["answer_relevancy"]),
            "context_precision": float(data["context_precision"]),
            "rationale": str(data.get("rationale") or "")[:400],
        }
    except (KeyError, TypeError, ValueError):
        return None
