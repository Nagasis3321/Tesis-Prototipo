"""Orquestador: S1 → una tubería por técnica (comprimir + API) en paralelo."""

from __future__ import annotations

import os
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from typing import Any, Callable, Iterator, Optional, Protocol, Union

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

# Familias S5 heavy (torch). Light = identity / truncate / rerank-only.
S5_FAMILY_LIGHT = "light"
S5_FAMILY_LLMLINGUA = "llmlingua"
S5_FAMILY_PRUNING = "pruning"
S5_FAMILY_SUMMARIZATION = "summarization"
_HEAVY_S5_MARKERS = ("llmlingua", "pruning", "summarization")

_FAMILY_ENV = {
    S5_FAMILY_LLMLINGUA: "TESIS_S5_SLOTS_LLMLINGUA",
    S5_FAMILY_PRUNING: "TESIS_S5_SLOTS_PRUNING",
    S5_FAMILY_SUMMARIZATION: "TESIS_S5_SLOTS_SUMMARIZATION",
}

_GLOBAL_SEM: threading.BoundedSemaphore | None = None
_GLOBAL_SEM_N: int | None = None
_FAMILY_SEM: dict[str, threading.BoundedSemaphore] = {}
_FAMILY_SEM_N: dict[str, int] = {}
_SEM_GUARD = threading.Lock()

# Compat tests / callers viejos
_HEAVY_S5_SEM: threading.BoundedSemaphore | None = None
_HEAVY_S5_SEM_N: int | None = None
_HEAVY_S5_SEM_GUARD = _SEM_GUARD

CONTROL_TECHNIQUE_ID = "identity"


def _env_int(name: str, default: int, *, lo: int = 1, hi: int = 16) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default


def s5_global_max() -> int:
    """Máx heavies concurrentes (todas las familias). Default 1; KVM8 sobre-suscribe."""
    if (os.environ.get("TESIS_S5_GLOBAL_MAX") or "").strip():
        return _env_int("TESIS_S5_GLOBAL_MAX", 1, lo=1, hi=32)
    return heavy_s5_max()


def heavy_s5_max() -> int:
    """Alias histórico / fallback de GLOBAL_MAX (TESIS_HEAVY_S5_MAX)."""
    return _env_int("TESIS_HEAVY_S5_MAX", 1, lo=1, hi=32)


def s5_family_slots(family: str) -> int:
    if family == S5_FAMILY_LIGHT:
        return 0
    env_name = _FAMILY_ENV.get(family)
    if not env_name:
        return 1
    # Default 1 (serial por familia); KVM8 sube slots vía env (hasta 16).
    return _env_int(env_name, 1, lo=1, hi=16)


def s5_family(technique_id: str) -> str:
    """Clasifica técnica/secuencia en familia de recurso S5."""
    tid = (technique_id or "").strip().lower()
    # Orden: llmlingua antes que pruning si ambos (raro); marker más específico.
    if "llmlingua" in tid:
        return S5_FAMILY_LLMLINGUA
    if "summarization" in tid:
        return S5_FAMILY_SUMMARIZATION
    if "pruning" in tid:
        return S5_FAMILY_PRUNING
    return S5_FAMILY_LIGHT


def _global_semaphore() -> threading.BoundedSemaphore:
    global _GLOBAL_SEM, _GLOBAL_SEM_N, _HEAVY_S5_SEM, _HEAVY_S5_SEM_N
    n = s5_global_max()
    with _SEM_GUARD:
        if _GLOBAL_SEM is None or _GLOBAL_SEM_N != n:
            _GLOBAL_SEM = threading.BoundedSemaphore(n)
            _GLOBAL_SEM_N = n
            _HEAVY_S5_SEM = _GLOBAL_SEM
            _HEAVY_S5_SEM_N = n
        return _GLOBAL_SEM


def _family_semaphore(family: str) -> threading.BoundedSemaphore:
    n = s5_family_slots(family)
    with _SEM_GUARD:
        if family not in _FAMILY_SEM or _FAMILY_SEM_N.get(family) != n:
            _FAMILY_SEM[family] = threading.BoundedSemaphore(n)
            _FAMILY_SEM_N[family] = n
        return _FAMILY_SEM[family]


def heavy_s5_lock() -> threading.BoundedSemaphore:
    """Semáforo GLOBAL (compat). Preferir `acquire_s5_slot(technique_id)`."""
    return _global_semaphore()


def reset_s5_slot_semaphores() -> None:
    """Solo tests: fuerza recreación de semáforos."""
    global _GLOBAL_SEM, _GLOBAL_SEM_N, _HEAVY_S5_SEM, _HEAVY_S5_SEM_N
    with _SEM_GUARD:
        _GLOBAL_SEM = None
        _GLOBAL_SEM_N = None
        _HEAVY_S5_SEM = None
        _HEAVY_S5_SEM_N = None
        _FAMILY_SEM.clear()
        _FAMILY_SEM_N.clear()


@contextmanager
def acquire_s5_slot(technique_id: str) -> Iterator[dict[str, Any]]:
    """Adquiere cupo global + familia. Light no toma semáforos.

    Orden fijo (global → familia) para evitar deadlock.
    """
    family = s5_family(technique_id)
    meta: dict[str, Any] = {
        "s5_family": family,
        "heavy_wait_ms": 0,
        "global_wait_ms": 0,
        "family_wait_ms": 0,
    }
    if family == S5_FAMILY_LIGHT:
        yield meta
        return

    global_sem = _global_semaphore()
    family_sem = _family_semaphore(family)
    t0 = time.perf_counter()
    global_sem.acquire()
    meta["global_wait_ms"] = max(0, int((time.perf_counter() - t0) * 1000))
    try:
        t1 = time.perf_counter()
        family_sem.acquire()
        meta["family_wait_ms"] = max(0, int((time.perf_counter() - t1) * 1000))
        meta["heavy_wait_ms"] = int(meta["global_wait_ms"]) + int(meta["family_wait_ms"])
        try:
            yield meta
        finally:
            family_sem.release()
    finally:
        global_sem.release()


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
    return s5_family(technique_id) != S5_FAMILY_LIGHT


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
    from prototipo.generation.tramite_focus import prepare_context_for_llm

    if template != _DEFAULT:
        prepared = prepare_context_for_llm(
            labeled.reduced,
            user_message,
            technique_id=labeled.technique_id,
            skip_focus=is_control_technique(labeled.technique_id),
        )
        reduced = prepared.reduced
    prompt = prompt_builder.build(
        user_message,
        reduced,
        template,
        labeled.technique_id,
        token_counter,
    )
    from prototipo.generation.answer_guard import guarded_complete

    llm_result = guarded_complete(llm, prompt)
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
    on_s5_complete: Optional[Callable[[], None]] = None,
) -> LabeledApiBundle:
    """Una tubería por técnica en paralelo: comprimir y llamar al LLM a la vez.

    El control `identity` se encola primero para que su `llm.complete` vuele
    mientras otras técnicas comprimen. `on_s5_complete` se invoca cuando
    terminó el S5 de *todos* los brazos (libera cupo CPU; LLMs pueden seguir).
    """
    origin = started_at if started_at is not None else time.perf_counter()
    retrieve_ms = max(0, int(retrieve_ms))
    payload = coerce_inbound(inbound)
    from prototipo.compression.s5_share import clear_share, new_share_id

    # Misma terna BIBD: un tablero para prerreq compartidos (rerank 1×).
    share_id = ""
    extras = dict(getattr(payload, "extras", None) or {})
    share_id = str(extras.get("s5_share_id") or "").strip() or new_share_id(prefix="orch")
    extras["s5_share_id"] = share_id
    try:
        payload.extras = extras
    except Exception:
        pass
    query_source = query_source or IdentityQuerySource()
    prompt_builder = prompt_builder or IdentityPromptBuilder()
    llm = llm or EchoLlmClient()
    token_counter = token_counter or ApproxTokenCounter()
    packed_template = DEFAULT_TEMPLATE if template is None else template
    generate = generate_fn or _default_generate_fn

    reqs = normalize_technique_requests(techniques)
    specs = list(techniques)
    user_message = query_source.load(payload)
    user_message.extras = dict(user_message.extras or {})
    user_message.extras["s5_share_id"] = share_id
    if not reqs:
        clear_share(share_id)
        return LabeledApiBundle(user_message=user_message, results=[])

    pairs = list(zip(reqs, specs))
    control_pairs = [pair for pair in pairs if is_control_technique(pair[0].technique_id)]
    other_pairs = [pair for pair in pairs if not is_control_technique(pair[0].technique_id)]
    workers = max(1, min(int(max_workers), MAX_PARALLEL_TECHNIQUES, len(reqs)))
    if generate_fn is None:
        from prototipo.generation import warm_generation_catalog

        warm_generation_catalog(method_ids=[pair[0].technique_id for pair in pairs])

    pending_s5 = len(pairs)
    pending_guard = threading.Lock()
    s5_callback_done = False

    def _maybe_s5_complete() -> None:
        nonlocal pending_s5, s5_callback_done
        fire = False
        with pending_guard:
            pending_s5 -= 1
            if pending_s5 <= 0 and not s5_callback_done:
                s5_callback_done = True
                fire = True
        if fire and on_s5_complete is not None:
            try:
                on_s5_complete()
            except Exception:
                pass

    def _pipeline(pair: tuple[TechniqueRequest, TechniqueSpec]) -> LabeledApiResult:
        req, spec = pair
        family = s5_family(req.technique_id)
        with acquire_s5_slot(req.technique_id) as slot_meta:
            from prototipo.runtime_threads import (
                effective_torch_threads,
                heavy_s5_thread_boost,
            )

            t_reduce = time.perf_counter()
            with heavy_s5_thread_boost():
                bundle = generate(user_message, [spec], candidates)
            reduce_ms = max(0, int((time.perf_counter() - t_reduce) * 1000))
            torch_n = effective_torch_threads()
        if is_heavy_s5_technique(req.technique_id):
            try:
                from prototipo.runtime_memory import reclaim_inference_memory

                reclaim_inference_memory()
            except Exception:
                pass
        labeled_list = bundle.ordered()
        if not labeled_list:
            raise RuntimeError(f"La técnica {req.technique_id} no produjo contexto.")
        labeled = labeled_list[0]
        labeled.order = req.order
        labeled.technique_id = req.technique_id
        params = getattr(labeled.reduced, "params", None) or {}
        if labeled.reduced.latency_ms <= 0:
            labeled.reduced.latency_ms = reduce_ms
        reduce_done = max(0, int((time.perf_counter() - origin) * 1000))
        _maybe_s5_complete()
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
        result.heavy_wait_ms = int(slot_meta.get("heavy_wait_ms") or 0)
        result.s5_from_cache = bool(params.get("s5_from_cache"))
        result.reduce_ms_orig = int(params.get("s5_reduce_ms_orig") or reduce_ms)
        setattr(result, "s5_family", family)
        setattr(result, "torch_threads_effective", int(torch_n))
        return result

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_pipeline, pair) for pair in control_pairs]
            futures.extend(pool.submit(_pipeline, pair) for pair in other_pairs)
            results = [future.result() for future in futures]

        results.sort(key=lambda item: item.order)
        return LabeledApiBundle(user_message=user_message, results=results)
    finally:
        clear_share(share_id)
