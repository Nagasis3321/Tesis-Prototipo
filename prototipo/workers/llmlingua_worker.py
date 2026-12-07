"""Caja LLMLingua fuera del API: N consumidores en paralelo sobre cola Redis.

Uso:
  TESIS_LLMLINGUA_REMOTE=0  (el worker carga modelos localmente)
  TESIS_LLMLINGUA2_POOL_SIZE / TESIS_S5_SLOTS_LLMLINGUA = N hilos+réplicas
  python -m prototipo.workers.llmlingua_worker
"""

from __future__ import annotations

import logging
import os
import signal
import threading
import time
from typing import Any

_LOG = logging.getLogger(__name__)
_STOP = False


def _handle_stop(*_args: object) -> None:
    global _STOP
    _STOP = True


def _consumer_count() -> int:
    for key in ("TESIS_LLMLINGUA2_POOL_SIZE", "TESIS_S5_SLOTS_LLMLINGUA", "TESIS_WORKER_LL_POOL"):
        raw = (os.environ.get(key) or "").strip()
        if not raw:
            continue
        try:
            return max(1, min(16, int(raw)))
        except ValueError:
            continue
    return 4


def _run_compress(job: dict[str, Any]) -> dict[str, Any]:
    from prototipo.adapters.llmlingua.reducer import (
        DEFAULT_LLMLINGUA2_MODEL,
        borrow_prompt_compressor,
    )

    context = list(job.get("context") or [])
    kwargs: dict[str, Any] = {
        "context": context,
        "instruction": "",
        "question": "",
        "force_context_ids": list(job.get("force_context_ids") or []),
        "use_context_level_filter": bool(job.get("use_context_level_filter")),
        "use_token_level_filter": True,
        "force_tokens": list(job.get("force_tokens") or ["\n", ".", "?", "!"]),
        "force_reserve_digit": bool(job.get("force_reserve_digit", True)),
    }
    if job.get("rate") is not None:
        kwargs["rate"] = float(job["rate"])
    else:
        target = job.get("target_token")
        kwargs["target_token"] = int(target) if target is not None else 400

    model_name = (job.get("model_name") or "").strip() or DEFAULT_LLMLINGUA2_MODEL
    t0 = time.perf_counter()
    with borrow_prompt_compressor(model_name, "cpu") as compressor:
        out = compressor.compress_prompt(**kwargs)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    compressed = out.get("compressed_prompt") or out.get("compressed_prompt_list") or ""
    if isinstance(compressed, list):
        compressed = "\n".join(str(x) for x in compressed)
    return {
        "ok": True,
        "compressed_prompt": str(compressed),
        "compressed_tokens": out.get("compressed_tokens"),
        "origin_tokens": out.get("origin_tokens"),
        "latency_ms": latency_ms,
        "worker": os.environ.get("HOSTNAME") or "llmlingua-worker",
    }


def _consumer_loop(idx: int) -> None:
    from prototipo.workers.llmlingua_queue import _client, pop_job, publish_result, queue_depth

    r = _client()
    _LOG.info("consumer[%s] listening", idx)
    while not _STOP:
        try:
            job = pop_job(r, timeout_s=5)
        except Exception as exc:
            _LOG.warning("consumer[%s] brpop failed: %s", idx, exc)
            time.sleep(1.0)
            continue
        if not job:
            continue
        job_id = str(job.get("job_id") or "")
        if not job_id:
            continue
        from prototipo.core.corr_id import bind_corr_id

        with bind_corr_id(str(job.get("corr_id") or "")):
            from prototipo.core.json_logging import log_event

            try:
                result = _run_compress(job)
                publish_result(r, job_id, result)
                log_event(
                    _LOG,
                    "llmlingua job done",
                    job_id=job_id,
                    family="llmlingua",
                    phase="S5",
                    method="llmlingua",
                    duration_ms=int(result.get("latency_ms") or 0) or None,
                    technique=str(job.get("technique") or "") or None,
                )
            except Exception as exc:
                log_event(
                    _LOG,
                    f"llmlingua job failed: {type(exc).__name__}",
                    level=logging.ERROR,
                    job_id=job_id,
                    family="llmlingua",
                    phase="S5",
                    method="llmlingua",
                )
                publish_result(
                    r,
                    job_id,
                    {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:400]},
                )


def main() -> int:
    try:
        from prototipo.core.json_logging import configure_json_logging, inject_corr_filter

        configure_json_logging(service="worker-llmlingua")
        inject_corr_filter()
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [llmlingua-worker] %(message)s",
        )
    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    # Worker siempre local; no reencolar a sí mismo.
    os.environ["TESIS_LLMLINGUA_REMOTE"] = "0"

    from prototipo.adapters.llmlingua.reducer import warm_prompt_compressor_pool
    from prototipo.runtime_threads import apply_inference_thread_limits

    apply_inference_thread_limits()
    n = _consumer_count()
    # Alinea pool de réplicas al # de consumidores.
    os.environ["TESIS_LLMLINGUA2_POOL_SIZE"] = str(n)
    os.environ["TESIS_S5_SLOTS_LLMLINGUA"] = str(n)
    warmed = warm_prompt_compressor_pool()
    _LOG.info("pool_ready replicas=%s consumers=%s", warmed, n)

    threads = [
        threading.Thread(target=_consumer_loop, args=(i,), name=f"ll-consumer-{i}", daemon=True)
        for i in range(n)
    ]
    for t in threads:
        t.start()
    global _STOP
    try:
        while not _STOP:
            time.sleep(0.5)
    finally:
        _STOP = True
        for t in threads:
            t.join(timeout=15.0)
    _LOG.info("shutdown")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
