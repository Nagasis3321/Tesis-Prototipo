"""Contrato HTTP público v1.

Única superficie entre el frontend (Angular) y el backend (fases).
Ninguno importa tipos del otro: JSON estable.

- El frontend envía ChatRequest (mensaje + historial).
- El backend responde ChatResponse (reply + salidas de S1–S4).
- Por defecto no se arma el prompt (S6). generate=true es opt-in.
- Un filtro local (sin LLM) clasifica cada turno en dos modos:
  `simple` (charla trivial, una respuesta, sin A/B/C ni puntuación) o
  `context` (consulta que usa KB + técnicas de compresión).
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ChatTurnIn(BaseModel):
    role: Literal["user", "assistant", "system"] = "user"
    content: str = ""


class ChatRequest(BaseModel):
    """Entrada de la caja negra backend. El backend no conoce componentes Angular."""

    message: str = ""
    question: str = ""
    history: list[ChatTurnIn] = Field(default_factory=list)
    conversation_id: Optional[int] = None
    user_id: Optional[int] = 1
    generate: bool = Field(
        default=False,
        description="Si true, arma prompt y llama al LLM (S5–S6). S1–S4 siempre corren antes.",
    )
    method_id: str = Field(
        default="identity",
        description="Técnica del catálogo o secuencia YAML a aplicar en S5.",
    )
    participant_id: Optional[str] = Field(
        default=None,
        description="Id del tester del laboratorio. Sin consentimiento no se loguea.",
    )

    @model_validator(mode="after")
    def require_text(self) -> "ChatRequest":
        if not self.text:
            raise ValueError("Hace falta message o question no vacío")
        return self

    @property
    def text(self) -> str:
        return (self.message or self.question or "").strip()

    def to_inbound_mapping(self) -> dict[str, Any]:
        return {
            "question": self.text,
            "history": [turn.model_dump() for turn in self.history],
            "conversation_id": self.conversation_id,
            "user_id": self.user_id,
        }


class SourceHit(BaseModel):
    """Fragmento recuperado expuesto a la UI. No incluye el índice ni embeddings."""

    id: str
    score: float = 0.0
    excerpt: str = ""
    category: Optional[str] = None


class PhaseS1Out(BaseModel):
    status: Literal["ok"] = "ok"
    text: str
    history_turns: int
    conversation_id: Optional[int] = None
    user_id: Optional[int] = None


class PhaseS2Out(BaseModel):
    status: Literal["ok"] = "ok"
    query_tokens: int
    tokenizer: str = "approx_chars"


class PhaseS3Out(BaseModel):
    status: Literal["ok", "unavailable"] = "ok"
    index: str
    kb_fingerprint: Optional[str] = None
    reused_existing_index: bool = True
    note: str = "S3 es offline: el chat reutiliza FAISS/BM25 embebidos en la imagen API."


class PhaseS4Out(BaseModel):
    status: Literal["ok", "fallback"] = "ok"
    retrieved: int
    route: str = "once"
    sources: list[SourceHit] = Field(default_factory=list)
    fallback_reason: Optional[str] = None


class PhaseTrace(BaseModel):
    """Salidas de caja negra S1–S4. Sin PackedPrompt ni llamada al LLM."""

    S1: PhaseS1Out
    S2: PhaseS2Out
    S3: PhaseS3Out
    S4: PhaseS4Out


class ChatResponse(BaseModel):
    """Salida de la caja negra backend. El frontend no conoce FAISS ni el Pipeline."""

    conversation_id: Optional[int] = None
    reply: str
    prompt_built: bool = False
    generate: bool = False
    phases: PhaseTrace
    libraries: str = "/v1/libraries"
    method_id: str = "identity"
    method_kind: Literal["technique", "sequence"] = "technique"
    mode: Literal["simple", "context"] = "context"
    intent: str = ""
    needs_rating: bool = True


class RatingRequest(BaseModel):
    conversation_id: Optional[int] = None
    rating: float = Field(ge=1, le=5)
    comment: str = ""


class RatingResponse(BaseModel):
    ok: bool = True
    count: int


class HealthResponse(BaseModel):
    ok: bool = True
    service: str = "prototipo-tesis"
    api_version: str = "v1"
    release: str = "1.2"
    prompt_default: Literal["off"] = "off"
    llm: str = "echo"
    db: str = "unknown"
    db_ok: bool = True
    redis_ok: bool = False
    cache_backend: str = "memory"
    cache_ok: bool = True
    cache_hits: int = 0
    cache_misses: int = 0
    cache_hit_rate: Optional[float] = None
    ragas_engine: str = "auto"
    warmup: Optional[dict[str, Any]] = None
    ragas_sweep: Optional[dict[str, Any]] = None


class PhaseCatalogItem(BaseModel):
    id: str
    name: str
    in_container: bool
    summary: str


class CompareRequest(BaseModel):
    """Misma pregunta, 1 a 3 técnicas. El retrieve S4 se hace una sola vez."""

    message: str = ""
    question: str = ""
    history: list[ChatTurnIn] = Field(default_factory=list)
    conversation_id: Optional[int] = None
    user_id: Optional[int] = 1
    participant_id: Optional[str] = None
    techniques: list[str] = Field(min_length=1, max_length=3)
    # RTT estimado cliente→API (ms), medido en el navegador si está disponible.
    client_rtt_ms: Optional[int] = Field(default=None, ge=0, le=600_000)

    @model_validator(mode="after")
    def require_text(self) -> "CompareRequest":
        if not (self.message or self.question or "").strip():
            raise ValueError("Hace falta message o question no vacío")
        cleaned = [item.strip() for item in self.techniques if item and item.strip()]
        if not cleaned:
            raise ValueError("Hace falta 1 a 3 techniques")
        if len(cleaned) > 3:
            raise ValueError("Como máximo 3 techniques")
        self.techniques = cleaned
        return self

    @property
    def text(self) -> str:
        return (self.message or self.question or "").strip()

    def to_inbound_mapping(self) -> dict[str, Any]:
        return {
            "question": self.text,
            "history": [turn.model_dump() for turn in self.history],
            "conversation_id": self.conversation_id,
            "user_id": self.user_id,
        }


class CompareAnswerOut(BaseModel):
    """Respuesta pública ciega: sin tokens, latencia, RAGAS ni technique_id."""

    label: Literal["A", "B", "C"]
    order: int
    answer: str


class CompareArmStatsOut(BaseModel):
    """Métricas de un brazo A/B/C; solo se revelan tras la elección."""

    label: Literal["A", "B", "C"]
    technique_id: Optional[str] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: Optional[int] = None
    retrieve_ms: Optional[int] = None
    reduce_ms: Optional[int] = None
    reduce_done_from_t0_ms: Optional[int] = None
    llm_send_from_t0_ms: Optional[int] = None
    llm_ms: Optional[int] = None
    answer_from_t0_ms: Optional[int] = None
    tokens_received: Optional[int] = None
    tokens_reduced_to: Optional[int] = None
    tokens_cut: Optional[int] = None
    processing_speed_tok_s: Optional[float] = None
    compression_ratio: Optional[float] = None
    cost_claude_usd: Optional[float] = None
    cost_groq_usd: Optional[float] = None
    s5_from_cache: Optional[bool] = None
    heavy_wait_ms: Optional[int] = None
    queue_wait_ms: Optional[int] = None
    ragas: Optional[dict[str, Any]] = None
    # Tres capas literales (post-elección / revisión).
    retrieved_context: Optional[list[str]] = None
    compressed_context_raw: Optional[str] = None
    compressed_context: Optional[str] = None
    focus_warnings: Optional[list[str]] = None


class CompareResponse(BaseModel):
    """Dos formas: `simple` (una reply, answers vacío) o `context` (A/B/C)."""

    conversation_id: Optional[int] = None
    question: str
    mode: Literal["simple", "context"] = "context"
    intent: str = "tramite"
    reply: str = ""
    answers: list[CompareAnswerOut] = Field(default_factory=list)
    technique_count: int = 0
    needs_rating: bool = True


class CompareChoiceRequest(BaseModel):
    conversation_id: Optional[int] = None
    choice: Literal["A", "B", "C"]
    participant_id: Optional[str] = None
    # Tiempo mirando A/B/C antes de confirmar (ms) y RTT de red del envío.
    dwell_ms: Optional[int] = Field(default=None, ge=0, le=3_600_000)
    client_rtt_ms: Optional[int] = Field(default=None, ge=0, le=600_000)
    abandoned: Optional[bool] = None


class CompareChoiceResponse(BaseModel):
    ok: bool = True
    choice: Literal["A", "B", "C"]
    technique_id: Optional[str] = None
    reveal: dict[str, str] = Field(default_factory=dict)
    arms: list[CompareArmStatsOut] = Field(default_factory=list)


class ComparePendingResponse(BaseModel):
    """Reabre A/B/C ya calculados (sin recalcular) si el tester cerró el modal."""

    conversation_id: Optional[int] = None
    question: str = ""
    answers: list[CompareAnswerOut] = Field(default_factory=list)
    participant_id: Optional[str] = None


class CompareRagasArmOut(BaseModel):
    """Puntaje RAGAS de un brazo, para el radar del paso 4 (ya no es ciego)."""

    label: Optional[Literal["A", "B", "C"]] = None
    technique_id: Optional[str] = None
    question: str = ""
    ragas: Optional[dict[str, Any]] = None


class CompareRagasRequest(BaseModel):
    """Forzar cálculo RAGAS de una conversación (botón del paso 4)."""

    conversation_id: Optional[int] = None
    force: bool = True


class CompareRagasResponse(BaseModel):
    conversation_id: Optional[int] = None
    arms: list[CompareRagasArmOut] = Field(default_factory=list)
    forced: bool = False
