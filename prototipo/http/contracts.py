"""Contrato HTTP público v1.

Única superficie entre el frontend (Angular) y el backend (fases).
Ninguno importa tipos del otro: JSON estable.

- El frontend envía ChatRequest (mensaje + historial).
- El backend responde ChatResponse (reply + salidas de S1–S4).
- Por defecto no se arma el prompt (S6). generate=true es opt-in.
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
    prompt_default: Literal["off"] = "off"
    llm: str = "echo"
    db: str = "unknown"
    db_ok: bool = True
    redis_ok: bool = False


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
    label: Literal["A", "B", "C"]
    order: int
    answer: str
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: int = 0


class CompareResponse(BaseModel):
    conversation_id: Optional[int] = None
    question: str
    answers: list[CompareAnswerOut]
    technique_count: int = 0


class CompareChoiceRequest(BaseModel):
    conversation_id: Optional[int] = None
    choice: Literal["A", "B", "C"]
    participant_id: Optional[str] = None


class CompareChoiceResponse(BaseModel):
    ok: bool = True
    choice: Literal["A", "B", "C"]
    technique_id: Optional[str] = None
    reveal: dict[str, str] = Field(default_factory=dict)
