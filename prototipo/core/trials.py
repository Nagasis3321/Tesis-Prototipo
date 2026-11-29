"""Contratos del experimento comparativo (máx. 3 técnicas en paralelo).

Tres módulos encajan acá:

1. Generador de contextos → `LabeledContextBundle`
2. Orquestador de API     → `LabeledApiBundle`
3. Respuesta al usuario   → `UserFacingResponse`

No inventar DTOs paralelos. Reutilizar `UserMessage`, `ReducedContext`,
`PackedPrompt` y `LlmResult`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Optional

from prototipo.core.context import (
    CandidateSet,
    ChatTurn,
    LlmResult,
    PackedPrompt,
    ReducedContext,
    UserMessage,
)
from prototipo.core.exceptions import EmptyTechniquesError, TooManyTechniquesError

MAX_PARALLEL_TECHNIQUES = 3


@dataclass
class TechniqueRequest:
    """Una técnica (catálogo) o secuencia nombrada (YAML) a aplicar.

    `order` es de presentación, no de dependencia: las técnicas se ejecutan
    en paralelo sobre el mismo mensaje y los mismos candidatos.
    """

    technique_id: str
    params: dict[str, Any] = field(default_factory=dict)
    order: int = 0


def normalize_technique_requests(
    techniques: list[str | dict | TechniqueRequest],
) -> list[TechniqueRequest]:
    """Acepta ids, dicts o TechniqueRequest. Exige 1..MAX_PARALLEL_TECHNIQUES."""
    if not techniques:
        raise EmptyTechniquesError()
    if len(techniques) > MAX_PARALLEL_TECHNIQUES:
        raise TooManyTechniquesError(len(techniques), MAX_PARALLEL_TECHNIQUES)

    out: list[TechniqueRequest] = []
    for i, item in enumerate(techniques):
        if isinstance(item, TechniqueRequest):
            req = TechniqueRequest(
                technique_id=item.technique_id,
                params=dict(item.params),
                order=item.order if item.order else i,
            )
        elif isinstance(item, str):
            req = TechniqueRequest(technique_id=item, order=i)
        elif isinstance(item, dict):
            req = TechniqueRequest(
                technique_id=str(item.get("technique_id") or item.get("method") or item.get("id") or ""),
                params=dict(item.get("params") or {}),
                order=int(item.get("order", i)),
            )
        else:
            raise TypeError(f"técnica inválida: {type(item).__name__}")
        if not req.technique_id.strip():
            raise ValueError("technique_id vacío")
        out.append(req)
    if out and all(item.order == 0 for item in out):
        out = [
            TechniqueRequest(technique_id=item.technique_id, params=item.params, order=i)
            for i, item in enumerate(out)
        ]
    return out


@dataclass
class LabeledContext:
    """Contexto comprimido etiquetado por la técnica que lo produjo."""

    technique_id: str
    order: int
    reduced: ReducedContext
    user_message: UserMessage

    def as_text(self) -> str:
        return self.reduced.as_text("labeled_context")


@dataclass
class LabeledContextBundle:
    """Salida del generador de contextos: hasta 3 contextos etiquetados."""

    user_message: UserMessage
    candidates: CandidateSet
    contexts: list[LabeledContext] = field(default_factory=list)

    def by_technique(self) -> dict[str, LabeledContext]:
        return {item.technique_id: item for item in self.contexts}

    def ordered(self) -> list[LabeledContext]:
        return sorted(self.contexts, key=lambda item: item.order)


@dataclass
class LabeledApiResult:
    """Una llamada a la API externa etiquetada por el contexto/técnica enviado."""

    technique_id: str
    order: int
    user_message: UserMessage
    compressed_context: ReducedContext
    prompt: PackedPrompt
    llm: LlmResult
    wall_ms: int = 0
    retrieve_ms: int = 0
    reduce_ms: int = 0
    reduce_done_from_t0_ms: int = 0
    llm_send_from_t0_ms: int = 0
    llm_ms: int = 0
    heavy_wait_ms: int = 0
    s5_from_cache: bool = False
    reduce_ms_orig: int = 0


@dataclass
class LabeledApiBundle:
    """Salida del orquestador: respuestas de API etiquetadas por técnica."""

    user_message: UserMessage
    results: list[LabeledApiResult] = field(default_factory=list)

    def by_technique(self) -> dict[str, LabeledApiResult]:
        return {item.technique_id: item for item in self.results}

    def ordered(self) -> list[LabeledApiResult]:
        return sorted(self.results, key=lambda item: item.order)


@dataclass
class AutomatedScores:
    """Evaluación automática. Queda pending (None) hasta que corra el evaluador.

    - ARES: Saad-Falcon et al., 2024
    - Políticas adaptativas de recuperación: Asai et al., 2024 (Self-RAG);
      Jeong et al., 2024 (Adaptive-RAG)
    - RAGAS: complemento del anteproyecto (Faithfulness, Answer Relevancy,
      Context Precision)
    """

    ares: Optional[dict[str, Any]] = None
    adaptive_retrieval: Optional[dict[str, Any]] = None
    ragas: Optional[dict[str, Any]] = None
    extras: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def pending(cls) -> "AutomatedScores":
        return cls(
            ares={
                "status": "pending",
                "source": "saadfalcon2024ares",
                "context_relevance": None,
                "answer_faithfulness": None,
                "answer_relevance": None,
            },
            adaptive_retrieval={
                "status": "pending",
                "source": ["asai2024selfrag", "jeong2024adaptive"],
                "policy": None,
                "self_rag_retrieve": None,
            },
            ragas={
                "status": "pending",
                "source": "es2024ragas",
                "faithfulness": None,
                "answer_relevancy": None,
                "context_precision": None,
            },
        )


@dataclass
class UserFacingTrial:
    """Una tarjeta de respuesta para mostrar al usuario (evaluación ciega)."""

    technique_id: str
    order: int
    user_message: str
    history: list[ChatTurn]
    compressed_context: str
    answer: str
    user_rating: Optional[float] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: int = 0
    automated_scores: AutomatedScores = field(default_factory=AutomatedScores.pending)
    extras: dict[str, Any] = field(default_factory=dict)

    def with_user_rating(self, rating: float) -> "UserFacingTrial":
        return replace(self, user_rating=float(rating))


@dataclass
class UserFacingResponse:
    """Estructura completa para la UI de evaluación comparativa."""

    conversation_id: Optional[int]
    user_id: Optional[int]
    trials: list[UserFacingTrial] = field(default_factory=list)

    def by_technique(self) -> dict[str, UserFacingTrial]:
        return {item.technique_id: item for item in self.trials}

    def apply_user_rating(self, technique_id: str, rating: float) -> "UserFacingResponse":
        trials = [
            trial.with_user_rating(rating) if trial.technique_id == technique_id else trial
            for trial in self.trials
        ]
        return replace(self, trials=trials)
