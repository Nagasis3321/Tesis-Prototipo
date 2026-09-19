"""Juez LLM (Claude) para las 3 métricas RAGAS reference-free del anteproyecto.

Usa el mismo Anthropic del prototipo. Devuelve JSON con scores 0–1 por
faithfulness / answer_relevancy / context_precision, mirando la tripleta real.
"""

from __future__ import annotations

import json
import logging
import re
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


@dataclass
class LlmJudgeEngine:
    """Juez Claude; si falla, cae al ContentJudgeEngine (sigue siendo por contenido)."""

    model: Optional[str] = None
    temperature: float = 0.0
    max_tokens: int = 400
    fallback: ContentJudgeEngine | None = None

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
        from prototipo.secrets import anthropic_api_key, anthropic_model, live_llm_enabled

        if not live_llm_enabled() or not anthropic_api_key():
            return (self.fallback or ContentJudgeEngine()).score(
                question=question,
                answer=answer,
                contexts=contexts,
                retrieved_contexts=retrieved_contexts,
                compressed_context=compressed_context,
            )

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
        model = self.model or anthropic_model()
        try:
            raw = self._complete(model=model, user=user)
            parsed = _parse_scores(raw)
            if parsed is None:
                _LOG.warning("llm_judge: JSON inválido; fallback contenido")
                return (self.fallback or ContentJudgeEngine()).score(
                    question=question,
                    answer=answer,
                    contexts=contexts,
                    retrieved_contexts=retrieved_contexts,
                    compressed_context=compressed_context,
                )
            payload = ready_ragas(
                faithfulness=parsed["faithfulness"],
                answer_relevancy=parsed["answer_relevancy"],
                context_precision=parsed["context_precision"],
                judge_model=self.model or model,
                extras={
                    "engine": "llm_judge",
                    "rationale": parsed.get("rationale"),
                    "contexts_n": len(cleaned),
                },
            )
            payload["source"] = "es2024ragas"
            return payload
        except Exception as exc:  # noqa: BLE001
            _LOG.warning("llm_judge falló (%s); fallback contenido", type(exc).__name__)
            fallback = (self.fallback or ContentJudgeEngine()).score(
                question=question,
                answer=answer,
                contexts=contexts,
                retrieved_contexts=retrieved_contexts,
                compressed_context=compressed_context,
            )
            fallback["extras"] = {
                **(fallback.get("extras") or {}),
                "llm_judge_error": f"{type(exc).__name__}: {exc}",
            }
            return fallback

    def _complete(self, *, model: str, user: str) -> str:
        from anthropic import Anthropic

        from prototipo.adapters.anthropic.llm import _is_missing_model, _model_candidates
        from prototipo.secrets import anthropic_api_key

        client = Anthropic(api_key=anthropic_api_key())
        last_error: Exception | None = None
        response = None
        used = model
        for candidate in _model_candidates(model):
            try:
                response = client.messages.create(
                    model=candidate,
                    max_tokens=self.max_tokens,
                    system=_SYSTEM,
                    messages=[{"role": "user", "content": user}],
                    extra_body={"temperature": self.temperature},
                )
                used = candidate
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if _is_missing_model(exc):
                    continue
                raise
        if response is None:
            raise last_error or RuntimeError("llm_judge: sin respuesta del juez")
        self.model = used
        parts: list[str] = []
        for block in response.content or []:
            text = getattr(block, "text", None)
            if text:
                parts.append(text)
        return "\n".join(parts).strip()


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
