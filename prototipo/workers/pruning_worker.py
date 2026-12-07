"""Worker pruning/rerank fuera del API: consume tesis:w:pruning:jobs.

  TESIS_PRUNING_REMOTE=0
  python -m prototipo.workers.pruning_worker
"""

from __future__ import annotations

import logging
import os
import signal
import threading
import time
from pathlib import Path
from typing import Any

from prototipo.workers import pruning_queue as q

_LOG = logging.getLogger(__name__)
_STOP = False
_READY_FLAG = Path(
    os.environ.get("TESIS_WORKER_READY_FILE") or "/tmp/tesis_worker_pruning_ready"
)


def _handle_stop(*_args: object) -> None:
    global _STOP
    _STOP = True


def _consumer_count() -> int:
    for key in ("TESIS_S5_SLOTS_PRUNING", "TESIS_WORKER_PRUNE_SLOTS"):
        raw = (os.environ.get(key) or "").strip()
        if not raw:
            continue
        try:
            return max(1, min(8, int(raw)))
        except ValueError:
            continue
    return 2


def _mark_ready() -> None:
    try:
        _READY_FLAG.parent.mkdir(parents=True, exist_ok=True)
        _READY_FLAG.write_text("ok", encoding="utf-8")
    except Exception as exc:
        _LOG.warning("pruning ready flag: %s", exc)


def _warm() -> None:
    try:
        from sentence_transformers import SentenceTransformer

        SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    except Exception as exc:
        _LOG.warning("pruning warm MiniLM: %s", exc)
    try:
        # Respetar RERANK_ALLOW_DOWNLOAD (lab default=1) para poblar HF cache.
        if not (os.environ.get("RERANK_ALLOW_DOWNLOAD") or "").strip():
            os.environ["RERANK_ALLOW_DOWNLOAD"] = "1"
        from prototipo.compression.modules.rerank.library import (
            DEFAULT_CROSS_ENCODER_MODEL,
            score_pairs_cross_encoder,
        )

        scores, warn = score_pairs_cross_encoder(
            "warmup",
            ["warmup passage for CrossEncoder cache"],
            model_name=DEFAULT_CROSS_ENCODER_MODEL,
        )
        if scores is None:
            raise RuntimeError(warn or "CrossEncoder warm failed")
        _LOG.info("pruning warm CrossEncoder ok (%s)", DEFAULT_CROSS_ENCODER_MODEL)
    except Exception as exc:
        _LOG.warning("pruning warm CrossEncoder: %s", exc)
    _mark_ready()
    _LOG.info("pruning worker warm ok")


def _chunks_from_job(job: dict[str, Any]):
    from prototipo.core.context import Chunk

    rows = job.get("chunks") or job.get("candidates") or []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        out.append(
            Chunk(
                id=str(row.get("id") or ""),
                text=str(row.get("text") or ""),
                score=float(row.get("score") or 0.0),
                metadata=dict(row.get("metadata") or {}),
            )
        )
    return out


def _run_job(job: dict[str, Any]) -> dict[str, Any]:
    from prototipo.compression.offline.engines import prune_sentences, rerank_chunks
    from prototipo.core.context import UserMessage

    technique = str(job.get("technique_id") or job.get("op") or "pruning").strip().lower()
    params = dict(job.get("params") or {})
    query_text = str(job.get("query") or job.get("text") or "")
    query = UserMessage(text=query_text)
    chunks = _chunks_from_job(job)
    t0 = time.perf_counter()
    if "rerank" in technique:
        kept, warnings = rerank_chunks(chunks, params, query)
    else:
        kept, warnings = prune_sentences(chunks, params, query)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    serialized = [
        {
            "id": c.id,
            "text": c.text,
            "score": c.score,
            "metadata": dict(c.metadata or {}),
        }
        for c in kept
    ]
    text = "\n".join(c.text for c in kept if (c.text or "").strip())
    return {
        "ok": True,
        "chunks": serialized,
        "text": text,
        "warnings": list(warnings or []),
        "latency_ms": latency_ms,
        "technique_id": technique,
        "worker": os.environ.get("HOSTNAME") or "pruning-worker",
    }


def _consumer_loop(idx: int) -> None:
    client = q._CLIENT._r()
    _LOG.info("pruning consumer %s started", idx)
    while not _STOP:
        try:
            job = q.pop_job(client, timeout_s=5)
        except Exception as exc:
            _LOG.warning("pruning pop: %s", exc)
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
                result = _run_job(job)
                dur = int((time.perf_counter() - t0) * 1000)
                from prototipo.core.json_logging import log_event

                log_event(
                    _LOG,
                    "pruning job done",
                    job_id=job_id,
                    family="pruning",
                    phase="S5",
                    method=str(job.get("method") or "pruning"),
                    duration_ms=dur if result.get("latency_ms") is None else int(result.get("latency_ms") or dur),
                    technique=str(job.get("technique") or "") or None,
                )
            except Exception as exc:
                dur = int((time.perf_counter() - t0) * 1000)
                from prototipo.core.json_logging import log_event

                log_event(
                    _LOG,
                    f"pruning job failed: {type(exc).__name__}",
                    level=logging.ERROR,
                    job_id=job_id,
                    family="pruning",
                    phase="S5",
                    duration_ms=dur,
                )
                result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:400]}
            try:
                q.publish_result(client, job_id, result)
            except Exception as exc:
                _LOG.warning("pruning publish: %s", exc)


def main() -> None:
    try:
        from prototipo.core.json_logging import configure_json_logging, inject_corr_filter

        configure_json_logging(service="worker-pruning")
        inject_corr_filter()
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s [pruning-worker] %(message)s",
        )
    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)
    os.environ["TESIS_PRUNING_REMOTE"] = "0"
    _warm()
    threads = [
        threading.Thread(target=_consumer_loop, args=(i,), daemon=True, name=f"prune-{i}")
        for i in range(_consumer_count())
    ]
    for t in threads:
        t.start()
    _LOG.info("pruning worker ready consumers=%s", len(threads))
    while not _STOP:
        time.sleep(0.5)


if __name__ == "__main__":
    main()
