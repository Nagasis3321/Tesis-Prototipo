"""Filtro de entrada tipo admin: orden lógico antes de gastar CPU/LLM.

Pipeline canónico:
  1) answer_cache  → si ya se conoce la respuesta, devolver
  2) s4_cache      → retrieve conocido
  3) s5_cache      → reduce conocido
  4) admit S4/S5   → COMPARE_BUSY si cola llena (K8s-like admission)
  5) process       → retrieve / compress (local o worker) / LLM

No cambia técnicas ni auth; solo orden y backpressure.
"""

from __future__ import annotations

import logging
import os
from typing import Any

_LOG = logging.getLogger(__name__)


def ingress_order() -> list[str]:
    return [
        "answer_cache",
        "s4_cache",
        "s5_cache",
        "admit_s4",
        "admit_s5",
        "process_retrieve",
        "process_reduce",
        "admit_llm",
        "process_llm",
    ]


def caches_enabled() -> dict[str, bool]:
    def _on(name: str, default: str = "1") -> bool:
        raw = (os.environ.get(name) or default).strip().lower()
        return raw not in {"0", "false", "no", "off"}

    return {
        "answer_cache": _on("TESIS_ANSWER_CACHE", "1"),
        "s4_cache": _on("TESIS_S4_CACHE", "1"),
        "s5_cache": _on("TESIS_S5_CACHE", "1"),
        "freq_cache": _on("TESIS_FREQ_CACHE", "1"),
    }


def admin_mode_enabled() -> bool:
    raw = (os.environ.get("TESIS_ADMIN_TOPOLOGY") or "").strip().lower()
    return raw in {"1", "true", "yes", "admin", "on"}


def ingress_status() -> dict[str, Any]:
    from prototipo.workers.llmlingua_queue import (
        queue_status as ll_queue_status,
        remote_llmlingua_enabled,
    )
    from prototipo.workers.summarization_queue import (
        queue_depth as summ_depth,
        remote_summarization_enabled,
    )

    status: dict[str, Any] = {
        "order": ingress_order(),
        "caches": caches_enabled(),
        "admin_topology": admin_mode_enabled(),
        "llmlingua_remote": remote_llmlingua_enabled(),
        "llmlingua_queue": ll_queue_status(),
        "summarization_remote": remote_summarization_enabled(),
        "summarization_queue_depth": None,
        "api_keeps": ["identity", "truncate_chars", "pruning", "rerank"],
        "workers": ["llmlingua2", "summarization"],
    }
    try:
        status["summarization_queue_depth"] = summ_depth()
    except Exception:
        pass
    try:
        from prototipo.data.agent import DataManagerAgent

        status["cache_backend"] = DataManagerAgent().cache_status()
    except Exception as exc:
        status["cache_backend_error"] = f"{type(exc).__name__}: {exc}"[:160]
    return status


def prefer_known_answer(
    question: str,
    *,
    technique_id: str,
    kb_fingerprint: str | None = None,
) -> dict[str, Any] | None:
    """Si hay hit de answer-cache, devolver payload; si no, None (seguir pipeline)."""
    if not caches_enabled().get("answer_cache"):
        return None
    q = (question or "").strip()
    tid = (technique_id or "").strip()
    if not q or not tid:
        return None
    try:
        from prototipo.data.agent import DataManagerAgent

        hit = DataManagerAgent().recall_answer(q, tid, kb_fingerprint)
        if hit:
            _LOG.debug("ingress: answer_cache hit technique=%s", tid)
            return {"source": "answer_cache", "payload": hit}
    except Exception:
        _LOG.debug("ingress: answer_cache lookup failed", exc_info=True)
    return None
