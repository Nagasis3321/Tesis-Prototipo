"""Worker S4 retrieve fuera del API: consume tesis:w:s4:jobs.

  TESIS_S4_REMOTE=0
  python -m prototipo.workers.s4_worker
"""

from __future__ import annotations

import logging
import os
import signal
import threading
import time
from pathlib import Path
from typing import Any

from prototipo.workers import s4_queue as q

_LOG = logging.getLogger(__name__)
_STOP = False
_READY_FLAG = Path(os.environ.get("TESIS_WORKER_READY_FILE") or "/tmp/tesis_worker_s4_ready")


def _handle_stop(*_args: object) -> None:
    global _STOP
    _STOP = True


def _consumer_count() -> int:
    raw = (os.environ.get("TESIS_S4_WORKER_CONSUMERS") or "1").strip()
    try:
        return max(1, min(8, int(raw)))
    except ValueError:
        return 1


def _mark_ready() -> None:
    try:
        _READY_FLAG.parent.mkdir(parents=True, exist_ok=True)
        _READY_FLAG.write_text("ok", encoding="utf-8")
    except Exception as exc:
        _LOG.warning("s4 ready flag: %s", exc)


def _warm() -> None:
    from prototipo.adapters.elmisio.retrieval_stack import load_retrieval_stack

    load_retrieval_stack()
    _mark_ready()
    _LOG.info("s4 worker warm ok")


def _run_retrieve(job: dict[str, Any]) -> dict[str, Any]:
    from prototipo.core.context import IncomingUserPayload
    from prototipo.core.registry import get_default_registry
    from prototipo.http.catalog import candidates_as_dicts
    from prototipo.http.chat import _identity_config, _s4_config
    from prototipo.http.s4_runtime import peek_kb_fingerprint

    inbound = IncomingUserPayload.from_mapping(
        {
            "text": str(job.get("text") or ""),
            "history": job.get("history") or [],
            "conversation_id": job.get("conversation_id"),
            "user_id": job.get("user_id"),
            "extras": dict(job.get("extras") or {}),
        }
    )
    registry = get_default_registry()
    t0 = time.perf_counter()
    pipeline = registry.build_pipeline(_s4_config())
    try:
        result = pipeline.run_until_s4(inbound)
    except Exception:
        result = registry.build_pipeline(_identity_config()).run_until_s4(inbound)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    kb_fp = peek_kb_fingerprint(pipeline) or getattr(result, "kb_fingerprint", None)
    candidates = candidates_as_dicts(result.candidates)
    return {
        "ok": True,
        "candidates": candidates,
        "kb_fingerprint": kb_fp,
        "extras": dict(getattr(result, "extras", None) or {}),
        "latency_ms": latency_ms,
        "worker": os.environ.get("HOSTNAME") or "s4-worker",
    }


def _consumer_loop(idx: int) -> None:
    client = q._CLIENT._r()
    _LOG.info("s4 consumer %s started", idx)
    while not _STOP:
        try:
            job = q.pop_job(client, timeout_s=5)
        except Exception as exc:
            _LOG.warning("s4 pop: %s", exc)
            time.sleep(0.5)
            continue
        if not job:
            continue
        job_id = str(job.get("job_id") or "")
        if not job_id:
            continue
        from prototipo.core.corr_id import bind_corr_id

        with bind_corr_id(str(job.get("corr_id") or "")):
            t0 = time.perf_counter()
            try:
                result = _run_retrieve(job)
                dur = int((time.perf_counter() - t0) * 1000)
                from prototipo.core.json_logging import log_event

                log_event(
                    _LOG,
                    "s4 job done",
                    job_id=job_id,
                    family="s4",
                    phase="S4",
                    method=str(job.get("method") or "retrieve"),
                    duration_ms=dur,
                    compare_id=str(job.get("compare_id") or "") or None,
                    participant_id=str(job.get("participant_id") or "") or None,
                )
            except Exception as exc:
                dur = int((time.perf_counter() - t0) * 1000)
                from prototipo.core.json_logging import log_event

                log_event(
                    _LOG,
                    f"s4 job failed: {type(exc).__name__}",
                    level=logging.ERROR,
                    job_id=job_id,
                    family="s4",
                    phase="S4",
                    duration_ms=dur,
                )
                result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:400]}
            try:
                q.publish_result(client, job_id, result)
            except Exception as exc:
                _LOG.warning("s4 publish: %s", exc)


def main() -> None:
    try:
        from prototipo.core.json_logging import configure_json_logging, inject_corr_filter

        configure_json_logging(service="worker-s4")
        inject_corr_filter()
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [s4-worker] %(message)s",
        )
    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)
    os.environ["TESIS_S4_REMOTE"] = "0"
    _warm()
    threads = [
        threading.Thread(target=_consumer_loop, args=(i,), daemon=True, name=f"s4-{i}")
        for i in range(_consumer_count())
    ]
    for t in threads:
        t.start()
    _LOG.info("s4 worker ready consumers=%s", len(threads))
    while not _STOP:
        time.sleep(0.5)


if __name__ == "__main__":
    main()
