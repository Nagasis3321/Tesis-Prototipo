"""Worker DistilBART / summarization: N consumidores en paralelo."""

from __future__ import annotations

import logging
import os
import signal
import threading
import time

_LOG = logging.getLogger(__name__)
_STOP = False


def _handle_stop(*_args: object) -> None:
    global _STOP
    _STOP = True


def _consumer_count() -> int:
    for key in ("TESIS_S5_SLOTS_SUMMARIZATION", "TESIS_WORKER_SUMM_SLOTS"):
        raw = (os.environ.get(key) or "").strip()
        if not raw:
            continue
        try:
            return max(1, min(8, int(raw)))
        except ValueError:
            continue
    return 2


def _consumer_loop(idx: int) -> None:
    from prototipo.compression.modules.summarization.engine import (
        _DEFAULT_MODEL,
        _abstractive_summarize,
    )
    from prototipo.workers.summarization_queue import (
        _client,
        pop_job,
        publish_result,
        queue_depth,
    )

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
            try:
                t0 = time.perf_counter()
                text = _abstractive_summarize(
                    origin=str(job.get("origin") or ""),
                    query=str(job.get("query") or ""),
                    max_tokens=int(job.get("max_tokens") or 128),
                    model_name=str(job.get("model_name") or _DEFAULT_MODEL),
                    local_files_only=bool(job.get("local_files_only", True)),
                )
                dur = int((time.perf_counter() - t0) * 1000)
                publish_result(
                    r,
                    job_id,
                    {
                        "ok": True,
                        "text": text,
                        "latency_ms": dur,
                        "consumer": idx,
                    },
                )
                from prototipo.core.json_logging import log_event

                log_event(
                    _LOG,
                    "summarization job done",
                    job_id=job_id,
                    family="summarization",
                    phase="S5",
                    method="summarization",
                    duration_ms=dur,
                    technique=str(job.get("technique") or "") or None,
                )
            except Exception as exc:
                from prototipo.core.json_logging import log_event

                log_event(
                    _LOG,
                    f"summarization job failed: {type(exc).__name__}",
                    level=logging.ERROR,
                    job_id=job_id,
                    family="summarization",
                    phase="S5",
                    method="summarization",
                )
                publish_result(
                    r,
                    job_id,
                    {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:400]},
                )


def main() -> int:
    try:
        from prototipo.core.json_logging import configure_json_logging, inject_corr_filter

        configure_json_logging(service="worker-summarization")
        inject_corr_filter()
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [summ-worker] %(message)s",
        )
    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)
    os.environ["TESIS_SUMMARIZATION_REMOTE"] = "0"

    from prototipo.compression.modules.summarization.engine import warm_seq2seq
    from prototipo.runtime_threads import apply_inference_thread_limits

    apply_inference_thread_limits()
    # Evita HF cache path None → AttributeError endswith en transformers.
    os.environ.setdefault("HF_HOME", "/app/.hf-cache")
    os.environ.setdefault("TRANSFORMERS_CACHE", "/app/.hf-cache/hub")
    try:
        warm_seq2seq(model_name="sshleifer/distilbart-cnn-12-6")
        _LOG.info("distilbart_ready")
    except Exception as exc:
        _LOG.warning("warmup summarization failed: %s", exc)

    n = _consumer_count()
    os.environ["TESIS_S5_SLOTS_SUMMARIZATION"] = str(n)
    _LOG.info("consumers=%s", n)

    threads = [
        threading.Thread(target=_consumer_loop, args=(i,), name=f"summ-consumer-{i}", daemon=True)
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
