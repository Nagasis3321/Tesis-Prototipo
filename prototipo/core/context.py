"""Tipos estables del PipelineContext. Único acoplamiento permitido entre etapas."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class RepresentationKind(str, Enum):
    TEXT = "TEXT"
    CHUNKS = "CHUNKS"
    EMBEDDINGS = "EMBEDDINGS"


class RetrievalRoute(str, Enum):
    NONE = "none"
    ONCE = "once"
    ITERATIVE = "iterative"


@dataclass
class ChatTurn:
    role: str
    content: str


def _optional_int(value: Any) -> Optional[int]:
    """Convierte ids de JSON (`"12"`) a int. Vacío / 'None' → None."""
    if value is None or value == "":
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    text = str(value).strip()
    if text.lower() in {"none", "null"}:
        return None
    return int(text)


def _as_chat_turns(raw: Any) -> list[ChatTurn]:
    """Normaliza historial desde frontend, tests o store (ChatTurn / dict / par)."""
    turns: list[ChatTurn] = []
    for item in raw or []:
        if isinstance(item, ChatTurn):
            turns.append(item)
        elif isinstance(item, dict):
            content = item.get("content") or item.get("text") or item.get("message") or ""
            turns.append(
                ChatTurn(role=str(item.get("role") or "user"), content=str(content))
            )
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            turns.append(ChatTurn(role=str(item[0]), content=str(item[1])))
        elif isinstance(item, str) and item.strip():
            turns.append(ChatTurn(role="user", content=item.strip()))
    return turns


@dataclass
class IncomingUserPayload:
    """Entrada genérica de S1. Cualquier frontend se mapea a este DTO.

    `history` es opcional: Identity lo usa si viene; un adapter de producto
    (ElMisio) puede resolverlo desde su store cuando viene vacío.
    `user_id` / `conversation_id` son claves de sesión, no parte del mensaje.
    """

    text: str
    history: list[ChatTurn] = field(default_factory=list)
    conversation_id: Optional[int] = None
    user_id: Optional[int] = None
    extras: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, data: dict[str, Any]) -> "IncomingUserPayload":
        """Acepta el shape ElMisio (`question`) y el genérico (`text` / `message`)."""
        extras = dict(data.get("extras") or {})
        nested = data.get("payload") if isinstance(data.get("payload"), dict) else {}
        text = (
            data.get("text")
            or data.get("question")
            or data.get("message")
            or nested.get("text")
            or nested.get("question")
            or nested.get("message")
            or ""
        )
        raw_history = data.get("history")
        if raw_history is None:
            raw_history = extras.get("history")
        conv = data.get("conversation_id")
        if conv is None:
            conv = nested.get("conversation_id")
        uid = data.get("user_id")
        if uid is None:
            uid = nested.get("user_id")
        return cls(
            text=str(text).strip() if text is not None else "",
            history=_as_chat_turns(raw_history),
            conversation_id=_optional_int(conv),
            user_id=_optional_int(uid),
            extras=extras,
        )


def coerce_inbound(
    inbound: "IncomingUserPayload | str | dict[str, Any]",
    *,
    user_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
    extras: Optional[dict[str, Any]] = None,
    history: Optional[list] = None,
) -> IncomingUserPayload:
    """Normaliza str / dict / DTO al contrato de entrada de S1."""
    if isinstance(inbound, IncomingUserPayload):
        payload = IncomingUserPayload(
            text=inbound.text,
            history=list(inbound.history),
            conversation_id=inbound.conversation_id,
            user_id=inbound.user_id,
            extras=dict(inbound.extras),
        )
    elif isinstance(inbound, str):
        payload = IncomingUserPayload(text=inbound.strip())
    elif isinstance(inbound, dict):
        payload = IncomingUserPayload.from_mapping(inbound)
    else:
        raise TypeError(
            "S1 espera IncomingUserPayload, str o dict; "
            f"recibió {type(inbound).__name__}"
        )

    extra_map = dict(payload.extras)
    if extras:
        extra_map.update(extras)
        extra_history = extras.get("history")
        if extra_history and not payload.history:
            payload.history = _as_chat_turns(extra_history)
    payload.extras = extra_map
    if history and not payload.history:
        payload.history = _as_chat_turns(history)
    if user_id is not None:
        payload.user_id = _optional_int(user_id)
    if conversation_id is not None:
        payload.conversation_id = _optional_int(conversation_id)
    payload.text = (payload.text or "").strip()
    return payload


@dataclass
class UserMessage:
    """Salida estable de S1: mensaje actual + historial.

    Caja negra hacia S4/S5/S6: se concatena con cualquier ReducedContext
    sin conocer el frontend, el store ni la técnica de compresión.
    """

    text: str
    history: list[ChatTurn] = field(default_factory=list)
    conversation_id: Optional[int] = None
    user_id: Optional[int] = None
    token_estimate: Optional[int] = None
    extras: dict[str, Any] = field(default_factory=dict)

    def history_pairs(self) -> list[tuple[str, str]]:
        """Pares (user, assistant) en orden cronológico."""
        pairs: list[tuple[str, str]] = []
        pending_user: Optional[str] = None
        for turn in self.history:
            if turn.role == "user":
                pending_user = turn.content
            elif turn.role == "assistant" and pending_user is not None:
                pairs.append((pending_user, turn.content))
                pending_user = None
        return pairs

    def current_turn(self) -> ChatTurn:
        return ChatTurn(role="user", content=self.text)

    def conversational_turns(self) -> list[ChatTurn]:
        """Historial + turno actual. El PromptBuilder inserta el contexto reducido en el medio."""
        return list(self.history) + [self.current_turn()]


Query = UserMessage


@dataclass
class Chunk:
    id: str
    text: str
    score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CandidateSet:
    chunks: list[Chunk] = field(default_factory=list)
    route: RetrievalRoute = RetrievalRoute.ONCE

    def texts(self) -> list[str]:
        return [c.text for c in self.chunks]


@dataclass
class TurnS4Result:
    """Salida del candado S1–S4: mensaje, historial y documentos. Sin S5/S6."""

    user_message: UserMessage
    conversation: list[ChatTurn] = field(default_factory=list)
    candidates: CandidateSet = field(default_factory=CandidateSet)
    kb_fingerprint: Optional[str] = None
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.user_message.text,
            "conversation_id": self.user_message.conversation_id,
            "user_id": self.user_message.user_id,
            "history": [
                {"role": turn.role, "content": turn.content}
                for turn in self.conversation
            ],
            "chunks": [
                {
                    "id": chunk.id,
                    "text": chunk.text,
                    "score": chunk.score,
                    "metadata": dict(chunk.metadata),
                }
                for chunk in self.candidates.chunks
            ],
            "kb_fingerprint": self.kb_fingerprint,
            "extras": dict(self.extras),
        }


@dataclass
class ReducedContext:
    kind: RepresentationKind
    text: Optional[str] = None
    chunks: Optional[list[Chunk]] = None
    embeddings: Any = None
    method_id: str = "identity"
    params: dict[str, Any] = field(default_factory=dict)
    tokens_in: int = 0
    tokens_out: int = 0
    ratio: float = 1.0
    latency_ms: int = 0
    warnings: list[str] = field(default_factory=list)

    def as_text(self, client_name: str = "prompt_builder") -> str:
        from prototipo.core.exceptions import UnsupportedRepresentationError

        if self.kind == RepresentationKind.TEXT:
            return self.text or ""
        if self.kind == RepresentationKind.CHUNKS:
            return "\n\n".join(c.text for c in (self.chunks or []) if c.text)
        raise UnsupportedRepresentationError(self.kind.value, client_name)


@dataclass
class PackedPrompt:
    messages: list[ChatTurn]
    method_id: str
    token_estimate: int = 0
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class LlmResult:
    text: str
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: int = 0
    model: str = ""
    provider: str = ""
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunMetrics:
    tokens_prompt: Optional[int] = None
    tokens_completion: Optional[int] = None
    tokens_pre_reduce: Optional[int] = None
    tokens_post_reduce: Optional[int] = None
    compression_ratio: Optional[float] = None
    t_comp_ms: int = 0
    t_inf_ms: int = 0
    t_total_ms: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "tokens_prompt": self.tokens_prompt,
            "tokens_completion": self.tokens_completion,
            "tokens_pre_reduce": self.tokens_pre_reduce,
            "tokens_post_reduce": self.tokens_post_reduce,
            "compression_ratio": self.compression_ratio,
            "t_comp_ms": self.t_comp_ms,
            "t_inf_ms": self.t_inf_ms,
            "t_total_ms": self.t_total_ms,
        }


@dataclass
class RunRecord:
    answer: str
    method_id: str
    metrics: RunMetrics
    conversation_id: Optional[int] = None
    extras: dict[str, Any] = field(default_factory=dict)

    def to_http(self) -> dict[str, Any]:
        return {
            "answer": self.answer,
            "method_id": self.method_id,
            "metrics": self.metrics.as_dict(),
            "conversation_id": self.conversation_id,
        }

    def to_data_answer(self) -> dict[str, Any]:
        """Mapper opcional al contrato ElMisio DataAnswer (sin method_id)."""
        return {
            "conversation_id": self.conversation_id or 0,
            "message_id": int(self.extras.get("message_id") or 0),
            "answer": self.answer,
            "category": self.extras.get("category"),
            "tokens_in": self.metrics.tokens_prompt,
            "tokens_out": self.metrics.tokens_completion,
            "latency_ms": self.metrics.t_total_ms or None,
        }


@dataclass
class ExperimentRunRequest:
    question: str
    method_id: str = "elmisio_identity"
    conversation_id: Optional[int] = None
    user_id: Optional[int] = None
    method_ids: Optional[list[str]] = None
    history: Optional[list] = None

    def to_inbound(self) -> IncomingUserPayload:
        return coerce_inbound(
            self.question,
            user_id=self.user_id,
            conversation_id=self.conversation_id,
            history=self.history,
        )


@dataclass
class PipelineContext:
    method_id: str = "identity"
    params: dict[str, Any] = field(default_factory=dict)
    inbound: Optional[IncomingUserPayload] = None
    raw_question: str = ""
    user_id: Optional[int] = None
    conversation_id: Optional[int] = None
    query: Optional[UserMessage] = None
    candidates: Optional[CandidateSet] = None
    reduced: Optional[ReducedContext] = None
    prompt: Optional[PackedPrompt] = None
    llm_result: Optional[LlmResult] = None
    extras: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    t_comp_ms: int = 0
    t_inf_ms: int = 0

    @property
    def user_message(self) -> Optional[UserMessage]:
        """Alias semántico de `query`: salida de S1."""
        return self.query

    @user_message.setter
    def user_message(self, value: Optional[UserMessage]) -> None:
        self.query = value

    def to_run_record(self) -> RunRecord:
        reduced = self.reduced
        llm = self.llm_result
        t_comp = (reduced.latency_ms if reduced else 0) + self.t_comp_ms
        t_inf = (llm.latency_ms if llm else 0) + self.t_inf_ms
        ratio = reduced.ratio if reduced else None
        return RunRecord(
            answer=(llm.text if llm else ""),
            method_id=self.method_id,
            conversation_id=self.conversation_id
            or (self.query.conversation_id if self.query else None),
            metrics=RunMetrics(
                tokens_prompt=llm.tokens_in if llm else None,
                tokens_completion=llm.tokens_out if llm else None,
                tokens_pre_reduce=reduced.tokens_in if reduced else None,
                tokens_post_reduce=reduced.tokens_out if reduced else None,
                compression_ratio=ratio,
                t_comp_ms=t_comp,
                t_inf_ms=t_inf,
                t_total_ms=t_comp + t_inf,
            ),
            extras=dict(self.extras),
        )
