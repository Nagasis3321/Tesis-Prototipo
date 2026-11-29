"""Orquestador: S1 → una tubería por técnica (comprimir + API) en paralelo."""

from __future__ import annotations

import time
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Optional, Protocol, Union

from prototipo.core.context import (
    CandidateSet,
    IncomingUserPayload,
    UserMessage,
    coerce_inbound,
)
from prototipo.core.identity import (
    ApproxTokenCounter,
    EchoLlmClient,
    IdentityPromptBuilder,
    IdentityQuerySource,
)
from prototipo.core.pipeline import DEFAULT_TEMPLATE
from prototipo.core.ports import LlmClient, PromptBuilder, QuerySource, TokenCounter
from prototipo.core.trials import (
    MAX_PARALLEL_TECHNIQUES,
    LabeledApiBundle,
    LabeledApiResult,
    LabeledContext,
    LabeledContextBundle,
    TechniqueRequest,
    normalize_technique_requests,
)

Inbound = Union[IncomingUserPayload, str, dict]
TechniqueSpec = Union[str, dict, TechniqueRequest]

# S5 torch-heavy: no comprimir dos a la vez (paquete C / contención CPU).
# Incluye summarization (DistilBART): sin esto puede solaparse con LLMLingua
# y saturar núcleos bajo compare concurrente.
_HEAVY_S5_MARKERS = ("llmlingua", "pruning", "summarization")
_HEAVY_S5_LOCK = threading.Lock()


def heavy_s5_lock() -> threading.Lock:
    """Lock global para stream y sync (misma contención CPU)."""
    return _HEAVY_S5_LOCK

CONTROL_TECHNIQUE_ID = "identity"


class ContextGenerator(Protocol):
    """Generador de contextos etiquetados (inyectable; default: generation)."""

    def __call__(
        self,
        user_message: UserMessage,
        techniques: list[TechniqueSpec],
        candidates: Optional[CandidateSet] = None,
        **kwargs: Any,
    ) -> LabeledContextBundle: ...


GenerateFn = Callable[..., LabeledContextBundle]


def is_control_technique(technique_id: str) -> bool:
    """C0: contexto S4 sin comprimir. No se recorta en S5 ni en el foco de trámite."""
    return (technique_id or "").strip().lower() == CONTROL_TECHNIQUE_ID


def is_heavy_s5_technique(technique_id: str) -> bool:
    """True si la técnica (o secuencia) usa LLMLingua / pruning / summarization en CPU."""
    tid = (technique_id or "").strip().lower()
    return any(marker in tid for marker in _HEAVY_S5_MARKERS)


def _default_generate_fn(
    user_message: UserMessage,
    techniques: list[TechniqueSpec],
    candidates: Optional[CandidateSet] = None,
    **kwargs: Any,
) -> LabeledContextBundle:
    from prototipo.generation import generate_labeled_contexts

    return generate_labeled_contexts(
        user_message, techniques, candidates=candidates, **kwargs
    )


def _call_labeled_api(
    labeled: LabeledContext,
    *,
    user_message: UserMessage,
    prompt_builder: PromptBuilder,
    llm: LlmClient,
    token_counter: TokenCounter,
    template: str,
) -> LabeledApiResult:
    reduced = labeled.reduced
    from prototipo.core.pipeline import DEFAULT_TEMPLATE as _DEFAULT

    if template != _DEFAULT and not is_control_technique(labeled.technique_id):
        from prototipo.generation.tramite_focus import focus_reduced_context

        reduced = focus_reduced_context(labeled.reduced, user_message)
    prompt = prompt_builder.build(
        user_message,
        reduced,
        template,
        labeled.technique_id,
        token_counter,
    )
    llm_result = llm.complete(prompt)
    return LabeledApiResult(
        technique_id=labeled.technique_id,
        order=labeled.order,
        user_message=user_message,
        compressed_context=reduced,
        prompt=prompt,
        llm=llm_result,
    )


def run_labeled_api_calls(
    inbound: Inbound,
    techniques: list[TechniqueSpec],
    candidates: Optional[CandidateSet] = None,
    *,
    query_source: Optional[QuerySource] = None,
    prompt_builder: Optional[PromptBuilder] = None,
    llm: Optional[LlmClient] = None,
    token_counter: Optional[TokenCounter] = None,
    template: Optional[str] = None,
    generate_fn: Optional[GenerateFn] = None,
    max_workers: int = 3,
    started_at: Optional[float] = None,
    retrieve_ms: int = 0,
) -> LabeledApiBundle:
    """Una tubería por técnica en paralelo: comprimir y llamar al LLM a la vez.

    El control `identity` se encola primero (contexto S4 sin recortar) para que
    su `llm.complete` vuele mientras las otras técnicas comprimen. Cada brazo
    sigue midiendo su propio `reduce_ms`, `llm_ms`, `tokens_in` / `tokens_out`.
    El `order` de presentación A/B/C no cambia.

    `started_at` es `time.perf_counter()` de cuando llegó el mensaje del
    usuario. `wall_ms` de cada resultado cuenta hasta que esa técnica responde.
    `retrieve_ms` es el S4 compartido (desde t=0 hasta chunks listos).
    """
    origin = started_at if started_at is not None else time.perf_counter()
    retrieve_ms = max(0, int(retrieve_ms))
    payload = coerce_inbound(inbound)
    query_source = query_source or IdentityQuerySource()
    prompt_builder = prompt_builder or IdentityPromptBuilder()
    llm = llm or EchoLlmClient()
    token_counter = token_counter or ApproxTokenCounter()
    packed_template = DEFAULT_TEMPLATE if template is None else template
    generate = generate_fn or _default_generate_fn

    reqs = normalize_technique_requests(techniques)
    specs = list(techniques)
    user_message = query_source.load(payload)
    if not reqs:
        return LabeledApiBundle(user_message=user_message, results=[])

    pairs = list(zip(reqs, specs))
    control_pairs = [pair for pair in pairs if is_control_technique(pair[0].technique_id)]
    other_pairs = [pair for pair in pairs if not is_control_technique(pair[0].technique_id)]
    workers = max(1, min(int(max_workers), MAX_PARALLEL_TECHNIQUES, len(reqs)))
    if generate_fn is None:
        from prototipo.generation import warm_generation_catalog

        warm_generation_catalog(method_ids=[pair[0].technique_id for pair in pairs])

    def _pipeline(pair: tuple[TechniqueRequest, TechniqueSpec]) -> LabeledApiResult:
        req, spec = pair
        heavy_wait_ms = 0
        if is_heavy_s5_technique(req.technique_id):
            # Solo serializa S5: Haiku de identity/truncate sigue en paralelo.
            t_wait = time.perf_counter()
            _HEAVY_S5_LOCK.acquire()
            heavy_wait_ms = max(0, int((time.perf_counter() - t_wait) * 1000))
            try:
                from prototipo.runtime_threads import heavy_s5_thread_boost

                t_reduce = time.perf_counter()
                with heavy_s5_thread_boost():
                    bundle = generate(user_message, [spec], candidates)
                reduce_ms = max(0, int((time.perf_counter() - t_reduce) * 1000))
            finally:
                _HEAVY_S5_LOCK.release()
            try:
                from prototipo.runtime_memory import reclaim_inference_memory

                reclaim_inference_memory()
            except Exception:
                pass
        else:
            t_reduce = time.perf_counter()
            bundle = generate(user_message, [spec], candidates)
            reduce_ms = max(0, int((time.perf_counter() - t_reduce) * 1000))
        labeled_list = bundle.ordered()
        if not labeled_list:
            raise RuntimeError(f"La técnica {req.technique_id} no produjo contexto.")
        labeled = labeled_list[0]
        labeled.order = req.order
        labeled.technique_id = req.technique_id
        params = getattr(labeled.reduced, "params", None) or {}
        if labeled.reduced.latency_ms <= 0:
            labeled.reduced.latency_ms = reduce_ms
        reduce_ms_orig = int(params.get("s5_reduce_ms_orig") or reduce_ms)
        s5_from_cache = bool(params.get("s5_from_cache"))
        reduce_done = max(0, int((time.perf_counter() - origin) * 1000))
        llm_send = max(0, int((time.perf_counter() - origin) * 1000))
        t_llm = time.perf_counter()
        result = _call_labeled_api(
            labeled,
            user_message=user_message,
            prompt_builder=prompt_builder,
            llm=llm,
            token_counter=token_counter,
            template=packed_template,
        )
        llm_ms = max(
            0,
            int((time.perf_counter() - t_llm) * 1000),
            int(result.llm.latency_ms or 0),
        )
        result.wall_ms = max(0, int((time.perf_counter() - origin) * 1000))
        result.retrieve_ms = int(retrieve_ms)
        result.reduce_ms = reduce_ms
        result.reduce_done_from_t0_ms = reduce_done
        result.llm_send_from_t0_ms = llm_send
        result.llm_ms = llm_ms
        result.heavy_wait_ms = heavy_wait_ms
        result.s5_from_cache = s5_from_cache
        result.reduce_ms_orig = reduce_ms_orig
        return result

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_pipeline, pair) for pair in control_pairs]
        futures.extend(pool.submit(_pipeline, pair) for pair in other_pairs)
        results = [future.result() for future in futures]

    results.sort(key=lambda item: item.order)
    return LabeledApiBundle(user_message=user_message, results=results)
