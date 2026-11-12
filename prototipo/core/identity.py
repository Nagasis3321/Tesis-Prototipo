"""Null Object / Identity: el grafo S1–S7 no cambia cuando una técnica no aplica."""

from __future__ import annotations

from typing import Optional

from prototipo.core.message_filter import MODE_SIMPLE, filter_message
from prototipo.core.context import (
    CandidateSet,
    ChatTurn,
    Chunk,
    IncomingUserPayload,
    LlmResult,
    PackedPrompt,
    PipelineContext,
    ReducedContext,
    RepresentationKind,
    RetrievalRoute,
    UserMessage,
)
from prototipo.core.exceptions import RequiresQueryError
from prototipo.core.ports import TokenCounter


def approx_tokens(text: str) -> int:
    """Aproximación documentada (~4 chars/token). Sustituible por tokenizer real."""
    if not text:
        return 0
    return max(1, len(text) // 4)


class ApproxTokenCounter:
    def count(self, text: str) -> int:
        return approx_tokens(text)

    def count_messages(self, messages: list) -> int:
        total = 0
        for msg in messages:
            content = msg.content if hasattr(msg, "content") else str(msg)
            total += self.count(content)
        return total


class AllowAllGate:
    def check(self, ctx: PipelineContext) -> None:
        return None


class IdentityQuerySource:
    """S1 Identity: el payload ya trae texto e historial; no hay store."""

    def load(self, inbound: IncomingUserPayload) -> UserMessage:
        return UserMessage(
            text=(inbound.text or "").strip(),
            history=list(inbound.history),
            conversation_id=inbound.conversation_id,
            user_id=inbound.user_id,
            extras=dict(inbound.extras),
        )


class IdentityConversationSource:
    """S1 Identity: el historial viaja en el payload; no hay Postgres."""

    def load(self, inbound: IncomingUserPayload) -> list[ChatTurn]:
        return list(inbound.history)


class IdentityChunker:
    def chunk(self, text: str, metadata: Optional[dict] = None) -> list[Chunk]:
        parts = [p.strip() for p in (text or "").split("\n\n") if p.strip()]
        meta = dict(metadata or {})
        return [
            Chunk(id=str(meta.get("id", i)), text=p, metadata=dict(meta))
            for i, p in enumerate(parts)
        ]


class IdentityEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] for _ in texts]


class IdentityIndexWriter:
    def write(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        return None


class IdentityRouter:
    def route(self, query: UserMessage) -> RetrievalRoute:
        return RetrievalRoute.ONCE


class IdentityRetriever:
    def retrieve(self, query: UserMessage, k: int) -> CandidateSet:
        return CandidateSet(chunks=[], route=RetrievalRoute.ONCE)


class IdentityReranker:
    def rerank(
        self, query: UserMessage, candidates: CandidateSet, top_n: int
    ) -> CandidateSet:
        return CandidateSet(chunks=list(candidates.chunks[:top_n]), route=candidates.route)


class IdentityReducer:
    method_id = "identity"
    requires_query = False

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[UserMessage],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        chunks = list(candidates.chunks)
        joined = "\n\n".join(c.text for c in chunks)
        tokens = token_counter.count(joined)
        return ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=chunks,
            text=joined,
            method_id=self.method_id,
            tokens_in=tokens,
            tokens_out=tokens,
            ratio=1.0,
            params={"budget": budget},
        )


class IdentityPromptBuilder:
    def build(
        self,
        query: UserMessage,
        reduced: ReducedContext,
        template: str,
        method_id: str,
        token_counter: TokenCounter,
        context_header: str | None = None,
    ) -> PackedPrompt:
        context_text = reduced.as_text("identity_prompt_builder")
        header = context_header if context_header is not None else "Contexto de documentos:\n"
        messages: list[ChatTurn] = []
        if template:
            messages.append(ChatTurn(role="system", content=template))
        messages.extend(query.history)
        if context_text:
            messages.append(
                ChatTurn(
                    role="system",
                    content=header + context_text,
                )
            )
        messages.append(query.current_turn())
        return PackedPrompt(
            messages=messages,
            method_id=method_id,
            token_estimate=token_counter.count_messages(messages),
        )


def text_stream_chunks(text: str, *, size: int = 28) -> list[str]:
    """Parte un texto en chunks para SSE/tests (al menos 2 si hay ≥2 chars)."""
    payload = text or ""
    if not payload:
        return [""]
    if len(payload) == 1:
        return [payload]
    step = max(1, min(int(size), max(1, len(payload) // 2)))
    return [payload[i : i + step] for i in range(0, len(payload), step)]


class EchoLlmClient:
    name = "echo"
    accepts_embeddings = False

    def __init__(self) -> None:
        self.last_stream_result: LlmResult | None = None

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        last_user = ""
        for turn in reversed(prompt.messages):
            if turn.role == "user":
                last_user = turn.content
                break
        return LlmResult(
            text=f"[echo:{prompt.method_id}] {last_user}",
            tokens_in=0,
            tokens_out=0,
            latency_ms=0,
            model="echo",
            provider="identity",
        )

    def stream(self, prompt: PackedPrompt):
        result = self.complete(prompt)
        self.last_stream_result = result
        for chunk in text_stream_chunks(result.text):
            yield chunk


class ExtractiveLlmClient:
    """Respuesta desde el contexto ya comprimido. No llama a un modelo externo."""

    name = "extractive"
    accepts_embeddings = False

    def __init__(self) -> None:
        self.last_stream_result: LlmResult | None = None

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        last_user = ""
        blocks: list[str] = []
        for turn in prompt.messages:
            if turn.role == "user":
                last_user = turn.content
            text = _document_block(turn.content or "")
            if text:
                blocks.append(text)
        history = [
            turn
            for turn in prompt.messages
            if turn.role in {"user", "assistant"} and turn.content != last_user
        ]
        decision = filter_message(last_user, history)
        if decision.mode == MODE_SIMPLE:
            answer = decision.reply
            return LlmResult(
                text=answer,
                tokens_in=0,
                tokens_out=max(1, len(answer) // 4),
                latency_ms=0,
                model="extractive",
                provider="identity",
            )
        from prototipo.generation.answer_format import sanitize_citizen_answer
        from prototipo.generation.tramite_focus import extractive_citizen_answer

        joined = "\n\n".join(blocks).strip()
        answer = extractive_citizen_answer(last_user, joined, history)
        answer = sanitize_citizen_answer(answer)
        return LlmResult(
            text=answer,
            tokens_in=0,
            tokens_out=max(1, len(answer) // 4),
            latency_ms=0,
            model="extractive",
            provider="identity",
        )

    def stream(self, prompt: PackedPrompt):
        result = self.complete(prompt)
        self.last_stream_result = result
        for chunk in text_stream_chunks(result.text):
            yield chunk


def _document_block(content: str) -> str:
    text = content or ""
    if text.startswith("Contexto de documentos"):
        _, _, rest = text.partition("\n")
        return rest.strip()
    markers = (
        "Contexto de documentos:\n",
        "Contexto de documentos (no citar literalmente, usar para fundamentar):\n",
    )
    for marker in markers:
        if marker in text:
            return text.split(marker, 1)[1].strip()
    return ""


class RequiresQueryReducer:
    """Útil en tests: falla si el constructor no pasa UserMessage."""

    method_id = "requires_query_dummy"
    requires_query = True

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[UserMessage],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        if query is None:
            raise RequiresQueryError("requires_query_dummy necesita mensaje_usuario")
        return IdentityReducer().reduce(candidates, query, budget, token_counter)
