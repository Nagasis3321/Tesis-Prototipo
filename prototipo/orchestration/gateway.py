"""TechniqueGateway: enruta S4/S5 a workers Redis o ejecución local.

Familias:
  s4 | pruning | llmlingua | summarization | local (identity/truncate)
"""

from __future__ import annotations

import logging
import os
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Callable, Optional

_LOG = logging.getLogger(__name__)

FAMILY_S4 = "s4"
FAMILY_PRUNING = "pruning"
FAMILY_LLMLINGUA = "llmlingua"
FAMILY_SUMMARIZATION = "summarization"
FAMILY_LOCAL = "local"


def technique_family(technique_id: str) -> str:
    tid = str(technique_id or "").strip().lower()
    if not tid or tid in {"identity", "truncate"}:
        return FAMILY_LOCAL
    if "llmlingua" in tid:
        return FAMILY_LLMLINGUA
    if "summar" in tid:
        return FAMILY_SUMMARIZATION
    if "prun" in tid or "rerank" in tid:
        return FAMILY_PRUNING
    return FAMILY_LOCAL


def remote_enabled_for(family: str) -> bool:
    if family == FAMILY_S4:
        from prototipo.workers.s4_queue import remote_s4_enabled

        return remote_s4_enabled()
    if family == FAMILY_PRUNING:
        from prototipo.workers.pruning_queue import remote_pruning_enabled

        return remote_pruning_enabled()
    if family == FAMILY_LLMLINGUA:
        from prototipo.workers.llmlingua_queue import remote_llmlingua_enabled

        return remote_llmlingua_enabled()
    if family == FAMILY_SUMMARIZATION:
        from prototipo.workers.summarization_queue import remote_summarization_enabled

        return remote_summarization_enabled()
    return False


class TechniqueGateway:
    """Abstracción submit(job) → Future[result] por familia."""

    def __init__(self, *, max_workers: int | None = None) -> None:
        n = max_workers
        if n is None:
            raw = (os.environ.get("TESIS_GATEWAY_THREADS") or "8").strip()
            try:
                n = max(2, min(32, int(raw)))
            except ValueError:
                n = 8
        self._pool = ThreadPoolExecutor(max_workers=n, thread_name_prefix="tech-gw")

    def submit(
        self,
        family: str,
        payload: dict[str, Any],
        *,
        local_fn: Callable[[], dict[str, Any]] | None = None,
    ) -> Future[dict[str, Any]]:
        fam = str(family or FAMILY_LOCAL).strip().lower()

        def _run() -> dict[str, Any]:
            if fam == FAMILY_S4 and remote_enabled_for(FAMILY_S4):
                from prototipo.workers.s4_queue import retrieve_via_queue

                return retrieve_via_queue(payload)
            if fam == FAMILY_PRUNING and remote_enabled_for(FAMILY_PRUNING):
                from prototipo.workers.pruning_queue import compress_via_queue

                return compress_via_queue(payload)
            if fam == FAMILY_LLMLINGUA and remote_enabled_for(FAMILY_LLMLINGUA):
                from prototipo.workers.llmlingua_queue import compress_via_queue

                return compress_via_queue(**payload)  # type: ignore[arg-type]
            if fam == FAMILY_SUMMARIZATION and remote_enabled_for(FAMILY_SUMMARIZATION):
                from prototipo.workers.summarization_queue import summarize_via_queue

                text = summarize_via_queue(**payload)  # type: ignore[arg-type]
                return {"ok": True, "text": text}
            if local_fn is not None:
                return local_fn()
            raise RuntimeError(f"gateway_no_handler family={fam}")

        return self._pool.submit(_run)

    def run(
        self,
        family: str,
        payload: dict[str, Any],
        *,
        local_fn: Callable[[], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return self.submit(family, payload, local_fn=local_fn).result()


_GATEWAY: TechniqueGateway | None = None


def get_gateway() -> TechniqueGateway:
    global _GATEWAY
    if _GATEWAY is None:
        _GATEWAY = TechniqueGateway()
    return _GATEWAY


def recall_arm_server(
    *,
    question: str,
    technique_id: str,
    kb_fingerprint: str | None = None,
    s4_params: dict[str, Any] | None = None,
    s5_params: dict[str, Any] | None = None,
) -> Optional[dict[str, Any]]:
    """HIT: solo tiempos/artefactos de servidor. Likert nunca aquí."""
    from prototipo.data.agent import data_agent
    from prototipo.data.arm_compute import (
        bump_hit_count,
        compute_arm_key,
        hydrate_server_timings,
    )

    arm_key = compute_arm_key(
        question=question,
        technique_id=technique_id,
        kb_fingerprint=kb_fingerprint,
        s4_params=s4_params,
        s5_params=s5_params,
    )
    record = data_agent().recall_arm_compute(arm_key)
    if not isinstance(record, dict):
        return None
    hydrated = hydrate_server_timings(record)
    if not hydrated:
        return None
    try:
        bumped = bump_hit_count(record)
        data_agent().remember_arm_compute(arm_key, bumped)
    except Exception:
        pass
    return hydrated


def persist_arm_server(
    *,
    question: str,
    technique_id: str,
    kb_fingerprint: str | None = None,
    s4_params: dict[str, Any] | None = None,
    s5_params: dict[str, Any] | None = None,
    retrieve_ms: int = 0,
    reduce_ms: int = 0,
    reduce_ms_orig: int | None = None,
    heavy_wait_ms: int = 0,
    retrieved_context: list[dict[str, Any]] | None = None,
    compressed_context: str | None = None,
    compressed_chunks: list[dict[str, Any]] | None = None,
    tokens_in: int = 0,
    tokens_out: int = 0,
    compression_ratio: float | None = None,
    warnings: list[str] | None = None,
    s4_from_cache: bool = False,
    s5_from_cache: bool = False,
) -> dict[str, Any]:
    from prototipo.data.agent import data_agent
    from prototipo.data.arm_compute import build_record_from_s4_s5

    record = build_record_from_s4_s5(
        question=question,
        technique_id=technique_id,
        kb_fingerprint=kb_fingerprint,
        s4_params=s4_params,
        s5_params=s5_params,
        retrieve_ms=retrieve_ms,
        reduce_ms=reduce_ms,
        reduce_ms_orig=reduce_ms_orig,
        heavy_wait_ms=heavy_wait_ms,
        retrieved_context=retrieved_context,
        compressed_context=compressed_context,
        compressed_chunks=compressed_chunks,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        compression_ratio=compression_ratio,
        warnings=warnings,
        s4_from_cache=s4_from_cache,
        s5_from_cache=s5_from_cache,
    )
    arm_key = str((record.get("identity") or {}).get("arm_key") or "")
    if arm_key:
        data_agent().remember_arm_compute(arm_key, record)
    return record
