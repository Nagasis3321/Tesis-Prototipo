"""Puertos S1–S7 (+ Gate de producto). Un Protocol por etapa del diagrama."""

from __future__ import annotations

from typing import Optional, Protocol, runtime_checkable

from prototipo.core.context import (
    CandidateSet,
    ChatTurn,
    Chunk,
    IncomingUserPayload,
    LlmResult,
    PackedPrompt,
    PipelineContext,
    ReducedContext,
    RetrievalRoute,
    UserMessage,
)
from prototipo.core.events import PipelineEvent


@runtime_checkable
class Gate(Protocol):
    """Puerto extra de producto (JWT/cupo/suspensión). Delante de S1."""

    def check(self, ctx: PipelineContext) -> None:
        """Permite seguir o lanza GateDeniedError."""
        ...


@runtime_checkable
class QuerySource(Protocol):
    """S1 — caja negra: IncomingUserPayload → UserMessage (texto + historial).

    No recibe PipelineContext ni conoce reducers/LLM. El mensaje de salida
    se concatena después con distintos ReducedContext en S6.
    """

    def load(self, inbound: IncomingUserPayload) -> UserMessage:
        ...


@runtime_checkable
class ConversationSource(Protocol):
    """S1 — historial de la conversación, separado del texto del turno actual.

    Identity usa `inbound.history`. ElMisio lee Postgres solo si el payload
    no trae historial. Las técnicas S5 no ven este puerto: ven `query.text`.
    """

    def load(self, inbound: IncomingUserPayload) -> list[ChatTurn]:
        ...


@runtime_checkable
class TokenCounter(Protocol):
    """S2 — tokenizer del LLM target (o aproximación documentada)."""

    def count(self, text: str) -> int:
        ...

    def count_messages(self, messages: list) -> int:
        ...


@runtime_checkable
class Chunker(Protocol):
    """S3 — PDF/texto → chunks. Offline."""

    def chunk(self, text: str, metadata: Optional[dict] = None) -> list[Chunk]:
        ...


@runtime_checkable
class Embedder(Protocol):
    """S3 — texto → vector. Offline."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


@runtime_checkable
class IndexWriter(Protocol):
    """S3 — persiste vectores/chunks. Offline."""

    def write(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        ...


@runtime_checkable
class RetrievalRouter(Protocol):
    """S4 — Adaptive-RAG / Self-RAG / Identity. none | once | iterative."""

    def route(self, query: UserMessage) -> RetrievalRoute:
        ...


@runtime_checkable
class Retriever(Protocol):
    """S4 — UserMessage + k → CandidateSet."""

    def retrieve(self, query: UserMessage, k: int) -> CandidateSet:
        ...


@runtime_checkable
class Reranker(Protocol):
    """Decorator de retriever (nodo RR de S5). Sigue siendo CandidateSet."""

    def rerank(
        self, query: UserMessage, candidates: CandidateSet, top_n: int
    ) -> CandidateSet:
        ...


@runtime_checkable
class ContextReducer(Protocol):
    """S5 — candidatos + UserMessage? + budget → ReducedContext."""

    method_id: str
    requires_query: bool

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[UserMessage],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        ...


@runtime_checkable
class PromptBuilder(Protocol):
    """S6 — UserMessage + ReducedContext + plantilla → PackedPrompt."""

    def build(
        self,
        query: UserMessage,
        reduced: ReducedContext,
        template: str,
        method_id: str,
        token_counter: TokenCounter,
    ) -> PackedPrompt:
        ...


@runtime_checkable
class LlmClient(Protocol):
    """S6 — PackedPrompt → LlmResult. Declara si acepta embeddings."""

    name: str
    accepts_embeddings: bool

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        ...


@runtime_checkable
class Observer(Protocol):
    """S7 — efectos laterales: métricas, RAGAS, persistencia."""

    def on_event(self, event: PipelineEvent, ctx: PipelineContext) -> None:
        ...
