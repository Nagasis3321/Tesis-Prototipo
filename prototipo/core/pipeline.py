"""Pipeline S1–S6. Emite eventos; no conoce técnicas concretas."""

from __future__ import annotations

from typing import Optional

from prototipo.core.context import (
    CandidateSet,
    IncomingUserPayload,
    LlmResult,
    PackedPrompt,
    PipelineContext,
    ReducedContext,
    RetrievalRoute,
    RunRecord,
    TurnS4Result,
    UserMessage,
    coerce_inbound,
)
from prototipo.core.events import EventBus, PipelineEvent
from prototipo.core.exceptions import GateDeniedError, RequiresQueryError, UnsupportedRepresentationError
from prototipo.core.identity import (
    AllowAllGate,
    ApproxTokenCounter,
    EchoLlmClient,
    IdentityConversationSource,
    IdentityPromptBuilder,
    IdentityQuerySource,
    IdentityReducer,
    IdentityRetriever,
    IdentityRouter,
)
from prototipo.core.ports import (
    ContextReducer,
    ConversationSource,
    Gate,
    LlmClient,
    PromptBuilder,
    QuerySource,
    RetrievalRouter,
    Retriever,
    TokenCounter,
)


DEFAULT_TEMPLATE = (
    "Sos un asistente. Respondé solo con el contexto de documentos si hay hechos."
)


class Pipeline:
    def __init__(
        self,
        *,
        method_id: str = "identity",
        gate: Optional[Gate] = None,
        query_source: Optional[QuerySource] = None,
        conversation_source: Optional[ConversationSource] = None,
        token_counter: Optional[TokenCounter] = None,
        router: Optional[RetrievalRouter] = None,
        retriever: Optional[Retriever] = None,
        reducer: Optional[ContextReducer] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        llm: Optional[LlmClient] = None,
        template: str = DEFAULT_TEMPLATE,
        retrieve_k: int = 7,
        budget: Optional[int] = None,
        bus: Optional[EventBus] = None,
        params: Optional[dict] = None,
    ):
        self.method_id = method_id
        self.gate = gate or AllowAllGate()
        self.query_source = query_source or IdentityQuerySource()
        self.conversation_source = conversation_source or IdentityConversationSource()
        self.token_counter = token_counter or ApproxTokenCounter()
        self.router = router or IdentityRouter()
        self.retriever = retriever or IdentityRetriever()
        self.reducer = reducer or IdentityReducer()
        self.prompt_builder = prompt_builder or IdentityPromptBuilder()
        self.llm = llm or EchoLlmClient()
        self.template = template
        self.retrieve_k = retrieve_k
        self.budget = budget
        self.bus = bus or EventBus()
        self.params = params or {}

    def subscribe(self, observer) -> None:
        self.bus.subscribe(observer)

    def _payload(
        self,
        inbound: IncomingUserPayload | str | dict,
        *,
        user_id: Optional[int] = None,
        conversation_id: Optional[int] = None,
        extras: Optional[dict] = None,
        history: Optional[list] = None,
    ) -> IncomingUserPayload:
        return coerce_inbound(
            inbound,
            user_id=user_id,
            conversation_id=conversation_id,
            extras=extras,
            history=history,
        )

    def _new_context(self, payload: IncomingUserPayload) -> PipelineContext:
        return PipelineContext(
            method_id=self.method_id,
            params=dict(self.params),
            inbound=payload,
            raw_question=payload.text,
            user_id=payload.user_id,
            conversation_id=payload.conversation_id,
            extras=dict(payload.extras),
        )

    def _load_query(self, payload: IncomingUserPayload, ctx: PipelineContext) -> UserMessage:
        query: UserMessage = self.query_source.load(payload)
        conversation = self.conversation_source.load(payload)
        if conversation:
            query.history = list(conversation)
        query.token_estimate = self.token_counter.count(query.text)
        ctx.query = query
        ctx.conversation_id = query.conversation_id or ctx.conversation_id
        self.bus.emit(PipelineEvent.QUERY_NORMALIZED, ctx)
        self.bus.emit(PipelineEvent.CONVERSATION_LOADED, ctx)
        return query

    def _retrieve(self, query: UserMessage, ctx: PipelineContext) -> CandidateSet:
        route = self.router.route(query)
        ctx.extras["retrieval_route"] = route.value
        if route == RetrievalRoute.NONE:
            candidates = CandidateSet(chunks=[], route=route)
        else:
            candidates = self.retriever.retrieve(query, self.retrieve_k)
            candidates.route = route
            if route == RetrievalRoute.ITERATIVE:
                extra = self.retriever.retrieve(query, self.retrieve_k)
                seen = {c.id for c in candidates.chunks}
                for chunk in extra.chunks:
                    if chunk.id not in seen:
                        candidates.chunks.append(chunk)
                        seen.add(chunk.id)
        ctx.candidates = candidates
        self.bus.emit(PipelineEvent.DOCUMENTS_RETRIEVED, ctx)
        return candidates

    def run_until_s4(
        self,
        inbound: IncomingUserPayload | str | dict,
        *,
        user_id: Optional[int] = None,
        conversation_id: Optional[int] = None,
        extras: Optional[dict] = None,
        history: Optional[list] = None,
    ) -> TurnS4Result:
        """S1–S4: mensaje, conversación y documentos. No llama reducer ni LLM."""
        payload = self._payload(
            inbound,
            user_id=user_id,
            conversation_id=conversation_id,
            extras=extras,
            history=history,
        )
        ctx = self._new_context(payload)
        self.gate.check(ctx)
        query = self._load_query(payload, ctx)
        candidates = self._retrieve(query, ctx)
        fingerprint = None
        fingerprint_fn = getattr(self.retriever, "kb_fingerprint", None)
        if callable(fingerprint_fn):
            fingerprint = fingerprint_fn()
        return TurnS4Result(
            user_message=query,
            conversation=list(query.history),
            candidates=candidates,
            kb_fingerprint=fingerprint,
            extras=dict(ctx.extras),
        )

    def run(
        self,
        inbound: IncomingUserPayload | str | dict,
        *,
        user_id: Optional[int] = None,
        conversation_id: Optional[int] = None,
        extras: Optional[dict] = None,
        history: Optional[list] = None,
    ) -> RunRecord:
        payload = coerce_inbound(
            inbound,
            user_id=user_id,
            conversation_id=conversation_id,
            extras=extras,
            history=history,
        )
        ctx = PipelineContext(
            method_id=self.method_id,
            params=dict(self.params),
            inbound=payload,
            raw_question=payload.text,
            user_id=payload.user_id,
            conversation_id=payload.conversation_id,
            extras=dict(payload.extras),
        )
        try:
            self.gate.check(ctx)
        except GateDeniedError as exc:
            ctx.extras["gate_code"] = exc.code
            ctx.llm_result = LlmResult(
                text=exc.reason,
                provider="gate",
                extras={"code": exc.code},
            )
            self.bus.emit(PipelineEvent.GATE_DENIED, ctx)
            self.bus.emit(PipelineEvent.RUN_FINISHED, ctx)
            return ctx.to_run_record()

        query = self._load_query(payload, ctx)
        candidates = self._retrieve(query, ctx)

        if getattr(self.reducer, "requires_query", False) and query is None:
            raise RequiresQueryError(self.reducer.method_id)
        reduced: ReducedContext = self.reducer.reduce(
            candidates, query, self.budget, self.token_counter
        )
        ctx.reduced = reduced
        ctx.t_comp_ms = reduced.latency_ms
        self.bus.emit(PipelineEvent.CONTEXT_REDUCED, ctx)

        if reduced.kind.value == "EMBEDDINGS" and not getattr(
            self.llm, "accepts_embeddings", False
        ):
            raise UnsupportedRepresentationError(
                reduced.kind.value, getattr(self.llm, "name", "llm")
            )

        prompt: PackedPrompt = self.prompt_builder.build(
            query, reduced, self.template, self.method_id, self.token_counter
        )
        ctx.prompt = prompt
        self.bus.emit(PipelineEvent.PROMPT_PACKED, ctx)

        result = self.llm.complete(prompt)
        ctx.llm_result = result
        ctx.t_inf_ms = result.latency_ms
        self.bus.emit(PipelineEvent.LLM_COMPLETED, ctx)

        self.bus.emit(PipelineEvent.RUN_FINISHED, ctx)
        return ctx.to_run_record()
