"""Persistencia append-only del análisis no humano (JSONL por corrida)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from prototipo.data.ids import durable_id
from prototipo.evaluation.non_human.contract import SCHEMA_VERSION, pending_ragas

DEFAULT_SNAPSHOT = "elmisio-lab"


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")


def default_runs_root() -> Path:
    override = os.environ.get("PROTOTIPO_NON_HUMAN_RUNS")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "data" / "runs"


@dataclass
class NonHumanRunStore:
    """Una línea JSONL = técnica × query × run (contrato datos-por-corrida)."""

    root: Path = field(default_factory=default_runs_root)
    dataset_snapshot: str = DEFAULT_SNAPSHOT

    def __post_init__(self) -> None:
        self.root = Path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, run_id: str) -> Path:
        folder = self.root / self.dataset_snapshot
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in run_id)[:120]
        return folder / f"{safe}.jsonl"

    def append(self, record: dict[str, Any]) -> Path:
        run_id = str(record.get("run_id") or "anon")
        path = self.path_for(run_id)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return path

    def append_many(self, records: list[dict[str, Any]]) -> Path:
        if not records:
            raise ValueError("records vacío")
        run_id = str(records[0].get("run_id") or "anon")
        path = self.path_for(run_id)
        with path.open("a", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return path

    def iter_records(
        self,
        *,
        run_id: Optional[str] = None,
        technique_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Iterator[dict[str, Any]]:
        paths: list[Path]
        if run_id:
            path = self.path_for(run_id)
            paths = [path] if path.is_file() else []
        else:
            folder = self.root / self.dataset_snapshot
            paths = sorted(folder.glob("*.jsonl")) if folder.is_dir() else []
        for path in paths:
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if technique_id and row.get("technique_id") != technique_id:
                        continue
                    ragas = row.get("ragas") or {}
                    if status and ragas.get("status") != status:
                        continue
                    yield row

    def list_by_technique(self, technique_id: str) -> list[dict[str, Any]]:
        return list(self.iter_records(technique_id=technique_id))

    def update_ragas(self, run_id: str, technique_id: str, ragas: dict[str, Any]) -> int:
        """Reescribe el JSONL del run sustituyendo la rama ragas de esa técnica."""
        path = self.path_for(run_id)
        if not path.is_file():
            return 0
        rows: list[dict[str, Any]] = []
        changed = 0
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("technique_id") == technique_id:
                    row["ragas"] = dict(ragas)
                    changed += 1
                rows.append(row)
        if changed:
            with path.open("w", encoding="utf-8") as handle:
                for row in rows:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return changed


def new_run_id(prefix: str = "NH") -> str:
    return durable_id(prefix, _utc_stamp())


def build_record(
    *,
    run_id: str,
    technique_id: str,
    order: int,
    question: str,
    answer: str,
    compressed_context: str,
    ragas: Optional[dict[str, Any]] = None,
    query_id: Optional[str] = None,
    tokens_in: Optional[int] = None,
    tokens_out: Optional[int] = None,
    t_comp_ms: Optional[int] = None,
    t_inf_ms: Optional[int] = None,
    tokens_pre: Optional[int] = None,
    tokens_post: Optional[int] = None,
    kb_hash: Optional[str] = None,
    params: Optional[dict[str, Any]] = None,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    gold_answer: Optional[str] = None,
    extras: Optional[dict[str, Any]] = None,
    retrieved_context: Optional[list[str]] = None,
    cost_aux_usd: Optional[float] = None,
) -> dict[str, Any]:
    pre = tokens_pre
    post = tokens_post
    ratio = None
    if isinstance(pre, (int, float)) and pre and isinstance(post, (int, float)):
        ratio = round(float(post) / float(pre), 4)
    record: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "query_id": query_id,
        "ts_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "dataset_snapshot": DEFAULT_SNAPSHOT,
        "kb_hash": kb_hash,
        "technique_id": technique_id,
        "order": int(order),
        "params": dict(params or {}),
        "model": model,
        "provider": provider,
        "question": question,
        "gold_answer": gold_answer,
        "answer": answer,
        "compressed_context": compressed_context,
        "tokens_pre": pre,
        "tokens_post": post,
        "ratio": ratio,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "t_comp_ms": t_comp_ms,
        "t_inf_ms": t_inf_ms,
        "retrieved_context": list(retrieved_context) if retrieved_context else None,
        "cost_aux_usd": cost_aux_usd,
        "ragas": dict(ragas) if ragas is not None else pending_ragas(),
        "ares": {"status": "pending"},
        "warnings": [],
        "flags": [],
    }
    if extras:
        record["extras"] = dict(extras)
    from prototipo.evaluation.research.instance import derive_instance_metrics

    return derive_instance_metrics(record)
