"""Motor RAGAS enchufable. El núcleo no importa `ragas`; solo este adapter/engine."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional, Protocol

from prototipo.evaluation.non_human.contract import (
    error_ragas,
    pending_ragas,
    ready_ragas,
    skipped_ragas,
)


class RagasEngine(Protocol):
    """Evalúa una tripleta (pregunta, contextos, respuesta)."""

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
        ...


@dataclass
class SkipRagasEngine:
    """No puntúa: deja el contrato en skipped (CI / sin lib / sin juez)."""

    reason: str = "ragas_engine_disabled"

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
        del question, answer, contexts, reference, retrieved_contexts, compressed_context
        return skipped_ragas(self.reason)


@dataclass
class StubRagasEngine:
    """Juez fijo para tests. No es RAGAS real; status=ready con source explícito."""

    faithfulness: float = 0.8
    answer_relevancy: float = 0.75
    context_precision: float = 0.7
    judge_model: str = "stub"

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
        del question, answer, contexts, reference, retrieved_contexts, compressed_context
        payload = ready_ragas(
            faithfulness=self.faithfulness,
            answer_relevancy=self.answer_relevancy,
            context_precision=self.context_precision,
            judge_model=self.judge_model,
            extras={"engine": "stub"},
        )
        # Honestidad: no fingir paper RAGAS en el stub de tests.
        payload["source"] = "stub_non_human"
        return payload


@dataclass
class LibraryRagasEngine:
    """Llama a la librería `ragas` si está instalada y hay juez configurado.

    Usa Context Precision *WithoutReference* cuando no hay `reference` (gold),
    como exige el inventario reference-free del anteproyecto.
    Si la lib falla o deja skipped/error, cae a ContentJudge (nunca vacío para tesis).
    """

    judge_model: Optional[str] = None
    llm: Any = None
    embeddings: Any = None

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
        kwargs = dict(
            question=question,
            answer=answer,
            contexts=contexts,
            reference=reference,
            retrieved_contexts=retrieved_contexts,
            compressed_context=compressed_context,
        )
        if not (question or "").strip() or not (answer or "").strip():
            return self._content_fallback(**kwargs, reason="empty_question_or_answer")
        cleaned = [str(c).strip() for c in (contexts or []) if str(c).strip()]
        if not cleaned and compressed_context:
            cleaned = contexts_from_text(compressed_context)
        if not cleaned:
            return self._content_fallback(**kwargs, reason="empty_contexts")
        cret = [str(c).strip() for c in (retrieved_contexts or []) if str(c).strip()]

        try:
            payload = self._evaluate_library(
                question=question.strip(),
                answer=answer.strip(),
                contexts=cleaned,
                reference=(reference.strip() if reference else None),
                retrieved_contexts=cret or None,
            )
            if (payload or {}).get("status") == "ready":
                return payload
            return self._content_fallback(
                **kwargs, reason=str((payload or {}).get("reason") or "library_not_ready")
            )
        except ImportError:
            return self._content_fallback(**kwargs, reason="ragas_not_installed")
        except Exception as exc:  # noqa: BLE001 — auditoria S7: no tumbar el compare
            return self._content_fallback(
                **kwargs, reason=f"{type(exc).__name__}: {exc}"
            )

    def _content_fallback(
        self,
        *,
        question: str,
        answer: str,
        contexts: list[str],
        reference: Optional[str] = None,
        retrieved_contexts: Optional[list[str]] = None,
        compressed_context: Optional[str] = None,
        reason: str = "library_fallback",
    ) -> dict[str, Any]:
        from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

        payload = ContentJudgeEngine().score(
            question=question,
            answer=answer,
            contexts=contexts,
            reference=reference,
            retrieved_contexts=retrieved_contexts,
            compressed_context=compressed_context,
        )
        extras = dict(payload.get("extras") or {})
        extras["library_fallback_reason"] = reason
        payload["extras"] = extras
        return payload

    def _evaluate_library(
        self,
        *,
        question: str,
        answer: str,
        contexts: list[str],
        reference: Optional[str],
        retrieved_contexts: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        from datasets import Dataset

        from ragas import evaluate

        # Faithfulness usa C_comp (`contexts`). retrieved_contexts = C_ret si hay.
        # Si la lib no distingue, `contexts` sigue siendo C_comp (como antes).
        row: dict[str, Any] = {
            "question": question,
            "answer": answer,
            "contexts": contexts,
            "user_input": question,
            "response": answer,
            "retrieved_contexts": retrieved_contexts or contexts,
        }
        if reference:
            row["ground_truth"] = reference
            row["reference"] = reference

        metrics = self._build_metrics()
        result = evaluate(Dataset.from_list([row]), metrics=metrics)
        scores = _scores_from_result(result)
        return ready_ragas(
            faithfulness=scores.get("faithfulness"),
            answer_relevancy=scores.get("answer_relevancy")
            or scores.get("answer_relevance")
            or scores.get("response_relevancy"),
            context_precision=scores.get("context_precision")
            or scores.get("llm_context_precision_without_reference")
            or scores.get("llm_context_precision_with_reference"),
            judge_model=self.judge_model or "ragas_default",
            extras={"engine": "library", "raw_keys": sorted(scores.keys())},
        )

    def _build_metrics(self) -> list[Any]:
        """Soporta API legacy (0.1) y collections recientes."""
        try:
            from ragas.metrics import (
                faithfulness,
                answer_relevancy,
                context_precision,
            )

            return [faithfulness, answer_relevancy, context_precision]
        except ImportError:
            pass

        metrics: list[Any] = []
        try:
            from ragas.metrics import Faithfulness

            metrics.append(Faithfulness(llm=self.llm) if self.llm is not None else Faithfulness())
        except Exception:
            from ragas.metrics import faithfulness as faith_fn

            metrics.append(faith_fn)

        try:
            from ragas.metrics import ResponseRelevancy

            kwargs: dict[str, Any] = {}
            if self.llm is not None:
                kwargs["llm"] = self.llm
            if self.embeddings is not None:
                kwargs["embeddings"] = self.embeddings
            metrics.append(ResponseRelevancy(**kwargs))
        except Exception:
            from ragas.metrics import answer_relevancy as ar_fn

            metrics.append(ar_fn)

        try:
            from ragas.metrics import LLMContextPrecisionWithoutReference

            metrics.append(
                LLMContextPrecisionWithoutReference(llm=self.llm)
                if self.llm is not None
                else LLMContextPrecisionWithoutReference()
            )
        except Exception:
            from ragas.metrics import context_precision as cp_fn

            metrics.append(cp_fn)

        return metrics


def _scores_from_result(result: Any) -> dict[str, float]:
    out: dict[str, float] = {}
    if hasattr(result, "scores") and isinstance(result.scores, dict):
        for key, value in result.scores.items():
            try:
                out[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
        if out:
            return out
    try:
        frame = result.to_pandas()
        row = frame.iloc[0].to_dict()
        for key, value in row.items():
            try:
                out[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
    except Exception:
        if isinstance(result, dict):
            for key, value in result.items():
                try:
                    out[str(key)] = float(value)
                except (TypeError, ValueError):
                    continue
    return out


def resolve_engine(name: Optional[str] = None) -> RagasEngine:
    """Elige el motor de puntuación.

    `PROTOTIPO_RAGAS_ENGINE`:
      - auto (default): library ragas → juez Claude → juez de contenido
      - library / ragas: paquete ragas
      - llm: juez Claude (Anthropic)
      - content: overlap léxico real sobre la tripleta
      - stub: solo tests (notas fijas; NO usar en demo/lab)
      - skip: no puntúa
    """
    choice = (name or os.environ.get("PROTOTIPO_RAGAS_ENGINE") or "auto").strip().lower()
    if choice in {"0", "off", "false", "skip", "disabled", "none"}:
        return SkipRagasEngine()
    if choice in {"stub", "test", "fake"}:
        return StubRagasEngine()
    if choice in {"content", "lexical", "overlap"}:
        from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

        return ContentJudgeEngine()
    if choice in {"llm", "claude", "judge"}:
        from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine
        from prototipo.evaluation.non_human.llm_judge import LlmJudgeEngine

        return LlmJudgeEngine(fallback=ContentJudgeEngine())
    if choice in {"1", "on", "true", "library", "ragas"}:
        judge = os.environ.get("PROTOTIPO_RAGAS_JUDGE") or os.environ.get("RAGAS_JUDGE_MODEL")
        return LibraryRagasEngine(judge_model=judge)
    if choice in {"auto", "default", ""}:
        return _auto_engine()
    return SkipRagasEngine(reason=f"unknown_engine:{choice}")


def _auto_engine() -> RagasEngine:
    """Prioridad: ragas instalado + LLM vivo → juez Claude → contenido."""
    from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine
    from prototipo.evaluation.non_human.llm_judge import LlmJudgeEngine
    from prototipo.secrets import live_llm_enabled

    try:
        import ragas  # noqa: F401

        if live_llm_enabled():
            return LibraryRagasEngine(
                judge_model=os.environ.get("PROTOTIPO_RAGAS_JUDGE")
                or os.environ.get("RAGAS_JUDGE_MODEL")
                or "ragas+anthropic"
            )
    except ImportError:
        pass
    if live_llm_enabled():
        return LlmJudgeEngine(fallback=ContentJudgeEngine())
    return ContentJudgeEngine()


def contexts_from_text(compressed_context: str, *, max_chunks: int = 12) -> list[str]:
    """Parte el contexto comprimido en fragmentos para RAGAS `retrieved_contexts`."""
    text = (compressed_context or "").strip()
    if not text:
        return []
    parts = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
    if len(parts) <= 1:
        lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
        parts = lines if len(lines) > 1 else [text]
    return parts[: max(1, int(max_chunks))]
