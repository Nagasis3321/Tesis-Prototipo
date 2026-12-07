"""Precarga MiniLM/FAISS (S4), modelos S5 y preguntas gold en cache.

No llama al LLM: la calidad de freeze_six no cambia. Stack S4 + pesos S5 se
cargan antes de aceptar compare (paquete B): el tester no paga frío de
PromptCompressor / MiniLM de pruning.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

from prototipo.secrets import in_pytest

_LOG = logging.getLogger(__name__)
_DUMMY = (
    "Bedelía atiende de lunes a viernes de 8 a 14. El certificado de alumno "
    "regular se pide en la facultad. RENAPER emite DNI con turno previo."
)
# ~7 chunks cortos: tamaño realista de contexto S4 para calentar LLMLingua.
_DUMMY_CONTEXT = [_DUMMY] * 7
_STATUS: dict[str, Any] = {
    "enabled": False,
    "stack": "idle",
    "models": "idle",
    "questions": "idle",
    "stack_ms": 0,
    "models_ms": 0,
    "questions_ms": 0,
    "models_ok": [],
    "models_skip": [],
    "questions_s4": 0,
    "questions_s5": 0,
    "error": None,
}
_STARTED = False
_LOCK = threading.Lock()
_STACK_WARM_LOCK = threading.Lock()
_MODELS_WARM_LOCK = threading.Lock()


def warmup_enabled() -> bool:
    if in_pytest():
        return False
    raw = os.environ.get("TESIS_S5_WARMUP", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def _env_on(name: str) -> bool:
    raw = (os.environ.get(name) or "").strip().lower()
    return raw in {"1", "true", "yes", "si", "sí", "on"}


def orchestrator_only() -> bool:
    """API fino: S4/pruning/LL/summ van a workers (no FAISS/torch local)."""
    if _env_on("TESIS_ORCHESTRATOR_ONLY"):
        return True
    # Admin modular: si los remotos pesados están ON, no calentar stack local.
    return _env_on("TESIS_S4_REMOTE") and _env_on("TESIS_PRUNING_REMOTE")


def warmup_status() -> dict[str, Any]:
    return dict(_STATUS)


def models_ready() -> bool:
    """True si S5 ya calentó (o warmup deshabilitado / skipped)."""
    if not warmup_enabled():
        return True
    state = _STATUS.get("models")
    if state in {"ready", "skipped"}:
        return True
    # Si el warmup nunca arrancó, no bloquear compare/stream hasta 180s.
    if state == "idle" and not _STARTED:
        return True
    return False


def wait_models_ready(timeout_s: float = 180.0) -> bool:
    """Bloquea hasta models=ready. Usado por compare antes del primer S5."""
    if models_ready():
        return True
    # Cap corto: el SSE debe emitir algo pronto; el warmup sigue en background.
    deadline = time.perf_counter() + max(1.0, min(float(timeout_s), 15.0))
    while time.perf_counter() < deadline:
        if models_ready():
            return True
        time.sleep(0.25)
    return models_ready()


def start_warmup() -> None:
    """Arranca el precalentamiento en un hilo daemon. Idempotente.

    Si stack/models ya están ready (lifespan sync), solo corre preguntas gold.
    """
    global _STARTED
    if not warmup_enabled():
        _STATUS["enabled"] = False
        _STATUS["stack"] = "skipped"
        _STATUS["models"] = "skipped"
        _STATUS["questions"] = "skipped"
        return
    with _LOCK:
        if _STARTED:
            return
        _STARTED = True
        _STATUS["enabled"] = True
        if _STATUS["stack"] == "idle":
            _STATUS["stack"] = "pending"
        if _STATUS["models"] == "idle":
            _STATUS["models"] = "pending"
        if _STATUS["questions"] == "idle":
            _STATUS["questions"] = "pending"
        thread = threading.Thread(target=_run_warmup, name="tesis-s5-warmup", daemon=True)
        thread.start()


def warm_retrieval_stack_now() -> bool:
    """Carga MiniLM+FAISS+BM25 en este hilo. Idempotente. No-op en pytest."""
    if not warmup_enabled():
        _STATUS["stack"] = "skipped"
        return False
    with _STACK_WARM_LOCK:
        if _STATUS.get("stack") == "ready":
            return True
        _STATUS["enabled"] = True
        _STATUS["stack"] = "running"
        t0 = time.perf_counter()
        try:
            from prototipo.adapters.elmisio.retrieval_stack import load_retrieval_stack

            load_retrieval_stack()
            _STATUS["stack_ms"] = int((time.perf_counter() - t0) * 1000)
            _STATUS["stack"] = "ready"
            _LOG.info("warmup: stack S4 listo en %s ms", _STATUS["stack_ms"])
            return True
        except Exception as exc:
            _LOG.exception("warmup: stack S4")
            _STATUS["stack"] = "error"
            _STATUS["error"] = f"{type(exc).__name__}: {exc}"
            _STATUS["stack_ms"] = int((time.perf_counter() - t0) * 1000)
            return False


def warm_models_now() -> bool:
    """Carga pesos S5 en este hilo (LLMLingua, pruning, etc.). Idempotente."""
    if not warmup_enabled():
        _STATUS["models"] = "skipped"
        return False
    with _MODELS_WARM_LOCK:
        if _STATUS.get("models") == "ready":
            return True
        _STATUS["enabled"] = True
        _STATUS["models"] = "running"
        t0 = time.perf_counter()
        try:
            ok, skip = _warm_models()
            _STATUS["models_ok"] = ok
            _STATUS["models_skip"] = skip
            _STATUS["models_ms"] = int((time.perf_counter() - t0) * 1000)
            _STATUS["models"] = "ready"
            _LOG.info(
                "warmup: modelos S5 listos en %s ms ok=%s skip=%s",
                _STATUS["models_ms"],
                ok,
                skip,
            )
            return True
        except Exception as exc:
            _LOG.exception("warmup: modelos")
            _STATUS["models"] = "error"
            _STATUS["error"] = f"{type(exc).__name__}: {exc}"
            _STATUS["models_ms"] = int((time.perf_counter() - t0) * 1000)
            return False


def _run_warmup() -> None:
    warm_retrieval_stack_now()
    warm_models_now()

    # API orquestador: no precalentar gold en el proceso HTTP (evita saturar cupos).
    if orchestrator_only() or _env_on("TESIS_S4_REMOTE"):
        _STATUS["questions"] = "skipped"
        _STATUS["questions_ms"] = 0
        _LOG.info("warmup: preguntas gold skipped (orchestrator / S4 remote)")
        return

    t1 = time.perf_counter()
    try:
        _STATUS["questions"] = "running"
        n_s4, n_s5 = _warm_questions()
        _STATUS["questions_s4"] = n_s4
        _STATUS["questions_s5"] = n_s5
        _STATUS["questions_ms"] = int((time.perf_counter() - t1) * 1000)
        _STATUS["questions"] = "ready"
    except Exception as exc:
        _LOG.exception("warmup: preguntas gold")
        _STATUS["questions"] = "error"
        _STATUS["error"] = f"{type(exc).__name__}: {exc}"
        _STATUS["questions_ms"] = int((time.perf_counter() - t1) * 1000)


def _warm_models() -> tuple[list[str], list[str]]:
    ok: list[str] = []
    skip: list[str] = []

    try:
        from prototipo.generation import warm_generation_catalog
        from prototipo.lab.seed import CANONICAL_COMPARE

        warm_generation_catalog(method_ids=list(CANONICAL_COMPARE))
        ok.append("catalog")
    except Exception as exc:
        _LOG.warning("warmup catalog: %s", exc)
        skip.append(f"catalog:{type(exc).__name__}")

    try:
        from prototipo.compression.modules.pruning.semantic import encode_texts

        # Batch realista: query + varias oraciones (no un solo string).
        encode_texts(
            [
                "horario de atención de bedelía",
                _DUMMY,
                "RENAPER DNI turno requisitos",
                "EMSA alta de servicio luz",
            ]
        )
        ok.append("pruning")
    except Exception as exc:
        _LOG.warning("warmup pruning: %s", exc)
        skip.append(f"pruning:{type(exc).__name__}")

    try:
        from prototipo.compression.modules.rerank.library import score_pairs_cross_encoder

        scores, warn = score_pairs_cross_encoder("horario", [_DUMMY, _DUMMY[:80]])
        if scores:
            ok.append("rerank")
        else:
            skip.append(f"rerank:{warn or 'offline'}")
    except Exception as exc:
        _LOG.warning("warmup rerank: %s", exc)
        skip.append(f"rerank:{type(exc).__name__}")

    try:
        from prototipo.workers.summarization_queue import remote_summarization_enabled

        if remote_summarization_enabled():
            ok.append("summarization:remote")
        else:
            from prototipo.compression.modules.summarization.engine import warm_seq2seq

            warm_seq2seq()
            ok.append("summarization")
    except Exception as exc:
        _LOG.warning("warmup summarization: %s", exc)
        skip.append(f"summarization:{type(exc).__name__}")

    try:
        from prototipo.workers.llmlingua_queue import remote_llmlingua_enabled

        if remote_llmlingua_enabled():
            # API flaco: pesos viven en worker-llmlingua.
            ok.append("llmlingua2:remote")
        else:
            from prototipo.adapters.llmlingua.reducer import (
                borrow_prompt_compressor,
                warm_prompt_compressor_pool,
            )

            n = warm_prompt_compressor_pool()
            with borrow_prompt_compressor() as compressor:
                compressor.compress_prompt(
                    context=list(_DUMMY_CONTEXT),
                    instruction="",
                    question="",
                    target_token=400,
                    use_token_level_filter=True,
                    use_context_level_filter=False,
                )
            ok.append(f"llmlingua2:pool={n}")
    except Exception as exc:
        _LOG.warning("warmup llmlingua2: %s", exc)
        skip.append(f"llmlingua2:{type(exc).__name__}")

    return ok, skip


def _warm_questions() -> tuple[int, int]:
    from prototipo.core.context import IncomingUserPayload
    from prototipo.generation import generate_labeled_contexts
    from prototipo.http.chat import _identity_config, _s4_config
    from prototipo.http.s4_runtime import run_s4_cached
    from prototipo.lab.seed import CANONICAL_COMPARE, GOLD
    from prototipo.core.registry import get_default_registry

    registry = get_default_registry()
    n_s4 = 0
    n_s5 = 0
    for item in GOLD:
        prompt = str(item.get("prompt") or "").strip()
        if not prompt:
            continue
        inbound = IncomingUserPayload(text=prompt, history=[])
        try:
            result = run_s4_cached(
                inbound,
                build_pipeline=lambda: registry.build_pipeline(_s4_config()),
                build_fallback=lambda: registry.build_pipeline(_identity_config()),
            )
            n_s4 += 1
        except Exception:
            _LOG.exception("warmup S4 %s", item.get("id"))
            continue
        chunks = [
            {
                "id": chunk.id,
                "text": chunk.text,
                "score": chunk.score,
                "metadata": dict(chunk.metadata or {}),
            }
            for chunk in (result.candidates.chunks or [])
        ]
        if not chunks:
            continue
        from prototipo.orchestration.orchestrator import (
            heavy_s5_lock,
            is_heavy_s5_technique,
        )

        for technique_id in CANONICAL_COMPARE:
            try:
                if is_heavy_s5_technique(technique_id):
                    from prototipo.runtime_threads import heavy_s5_thread_boost

                    with heavy_s5_lock():
                        with heavy_s5_thread_boost():
                            generate_labeled_contexts(
                                prompt, [technique_id], candidates=chunks
                            )
                else:
                    generate_labeled_contexts(
                        prompt, [technique_id], candidates=chunks
                    )
                n_s5 += 1
            except Exception:
                _LOG.exception("warmup S5 %s %s", item.get("id"), technique_id)
    return n_s4, n_s5


def reset_warmup_for_tests() -> None:
    """Solo tests."""
    global _STARTED
    _STARTED = False
    _STATUS.update(
        {
            "enabled": False,
            "stack": "idle",
            "models": "idle",
            "questions": "idle",
            "stack_ms": 0,
            "models_ms": 0,
            "questions_ms": 0,
            "models_ok": [],
            "models_skip": [],
            "questions_s4": 0,
            "questions_s5": 0,
            "error": None,
        }
    )
