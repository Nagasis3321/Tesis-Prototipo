"""ArmComputeRecord v1: snapshot congelado de cómputo de servidor (S4/S5).

HIT: se copian solo tiempos/artefactos de servidor (retrieve/reduce/tokens/contextos).
Likert / puntuación del usuario NUNCA forma parte del arm_key ni del record.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any, Optional

from prototipo.data.ledger import normalize_query, query_hash

_LOG = logging.getLogger(__name__)

# v2: tokens_in/out alineados a approx_tokens (chars//4), no conteo por palabras.
SCHEMA = "tesis.arm_compute.v2"
_ARM_TTL_S = 86400

# Campos de servidor que un HIT puede reutilizar (informe reproducible).
SERVER_TIMING_KEYS = (
    "retrieve_ms",
    "reduce_ms",
    "reduce_ms_orig",
    "heavy_wait_ms",
    "tokens_in",
    "tokens_out",
    "tokens_received",
    "tokens_reduced_to",
    "tokens_cut",
    "compression_ratio",
    "processing_speed_tok_s",
)

# Nunca hidratar desde ArmCompute (siempre del turno / usuario).
FORBIDDEN_HIT_KEYS = (
    "likert",
    "rating",
    "choice",
    "dwell_ms",
    "comment",
    "puntuacion",
    "score_user",
    "winner_id",
    "answer",  # LLM del turno; no congelar como verdad de hit de puntuación
)


def params_hash(params: dict[str, Any] | None) -> str:
    blob = json.dumps(params or {}, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def compute_arm_key(
    *,
    question: str,
    technique_id: str,
    kb_fingerprint: str | None = None,
    s4_params: dict[str, Any] | None = None,
    s5_params: dict[str, Any] | None = None,
) -> str:
    """Hash estable. No incluye Likert/rating ni answer."""
    qn = normalize_query(question or "")
    parts = [
        SCHEMA,
        kb_fingerprint or "-",
        query_hash(qn),
        str(technique_id or "").strip(),
        params_hash(s4_params),
        params_hash(s5_params),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]


def build_record_from_s4_s5(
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
    """Arma snapshot solo-servidor. Sin Likert/answer como fuente de hit."""
    arm_key = compute_arm_key(
        question=question,
        technique_id=technique_id,
        kb_fingerprint=kb_fingerprint,
        s4_params=s4_params,
        s5_params=s5_params,
    )
    reduce_orig = int(reduce_ms_orig if reduce_ms_orig is not None else reduce_ms)
    ratio = compression_ratio
    if ratio is None and tokens_in > 0:
        ratio = round(float(tokens_out) / float(tokens_in), 6)
    now = time.time()
    return {
        "schema": SCHEMA,
        "identity": {
            "arm_key": arm_key,
            "technique_id": str(technique_id or ""),
            "kb_fingerprint": kb_fingerprint or "-",
            "question_norm": normalize_query(question or ""),
            "s4_params_hash": params_hash(s4_params),
            "s5_params_hash": params_hash(s5_params),
        },
        "provenance": {
            "computed_at": now,
            "computed_at_iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "source": "miss",
        },
        "stages": {
            "s4": {
                "retrieve_ms": int(max(0, retrieve_ms)),
                "from_cache": bool(s4_from_cache),
            },
            "s5": {
                "reduce_ms": int(max(0, reduce_ms)),
                "reduce_ms_orig": int(max(0, reduce_orig)),
                "heavy_wait_ms": int(max(0, heavy_wait_ms)),
                "from_cache": bool(s5_from_cache),
                "tokens_in": int(tokens_in or 0),
                "tokens_out": int(tokens_out or 0),
                "compression_ratio": ratio,
                "warnings": list(warnings or []),
            },
        },
        "artifacts": {
            "retrieved_context": list(retrieved_context or []),
            "compressed_context": compressed_context,
            "compressed_chunks": list(compressed_chunks or []),
        },
        "report": {
            "retrieve_ms": int(max(0, retrieve_ms)),
            "reduce_ms": int(max(0, reduce_ms)),
            "reduce_ms_orig": int(max(0, reduce_orig)),
            "heavy_wait_ms": int(max(0, heavy_wait_ms)),
            "tokens_in": int(tokens_in or 0),
            "tokens_out": int(tokens_out or 0),
            "tokens_received": int(tokens_in or 0),
            "tokens_reduced_to": int(tokens_out or 0),
            "tokens_cut": max(0, int(tokens_in or 0) - int(tokens_out or 0)),
            "compression_ratio": ratio,
            "s4_from_cache": bool(s4_from_cache),
            "s5_from_cache": bool(s5_from_cache),
        },
        "serving": {
            "hit_count": 0,
            "last_hit_at": None,
        },
    }


def hydrate_server_timings(record: dict[str, Any]) -> dict[str, Any]:
    """Extrae solo métricas/artefactos de servidor para un HIT.

    Nunca incluye Likert/rating/choice/answer como verdad congelada.
    """
    if not isinstance(record, dict) or record.get("schema") != SCHEMA:
        return {}
    report = dict(record.get("report") or {})
    artifacts = dict(record.get("artifacts") or {})
    stages = dict(record.get("stages") or {})
    s4 = dict(stages.get("s4") or {})
    s5 = dict(stages.get("s5") or {})
    out: dict[str, Any] = {
        "arm_key": (record.get("identity") or {}).get("arm_key"),
        "retrieve_ms": int(report.get("retrieve_ms") or s4.get("retrieve_ms") or 0),
        "reduce_ms": int(report.get("reduce_ms") or s5.get("reduce_ms") or 0),
        "reduce_ms_orig": int(
            report.get("reduce_ms_orig")
            or s5.get("reduce_ms_orig")
            or report.get("reduce_ms")
            or 0
        ),
        "heavy_wait_ms": int(report.get("heavy_wait_ms") or s5.get("heavy_wait_ms") or 0),
        "tokens_in": int(report.get("tokens_in") or s5.get("tokens_in") or 0),
        "tokens_out": int(report.get("tokens_out") or s5.get("tokens_out") or 0),
        "tokens_received": int(report.get("tokens_received") or report.get("tokens_in") or 0),
        "tokens_reduced_to": int(
            report.get("tokens_reduced_to") or report.get("tokens_out") or 0
        ),
        "tokens_cut": int(report.get("tokens_cut") or 0),
        "compression_ratio": report.get("compression_ratio"),
        "retrieved_context": list(artifacts.get("retrieved_context") or []),
        "compressed_context": artifacts.get("compressed_context"),
        "compressed_chunks": list(artifacts.get("compressed_chunks") or []),
        "s4_from_cache": True,
        "s5_from_cache": True,
        "from_arm_compute": True,
    }
    # Defensa: strip forbidden keys if somehow present in report.
    for bad in FORBIDDEN_HIT_KEYS:
        out.pop(bad, None)
    return out


def strip_non_server_fields(record: dict[str, Any]) -> dict[str, Any]:
    """Asegura que el JSON persistido no cargue Likert/UX de rating."""
    if not isinstance(record, dict):
        return {}
    cleaned = json.loads(json.dumps(record, default=str))
    for bad in FORBIDDEN_HIT_KEYS:
        cleaned.pop(bad, None)
        if isinstance(cleaned.get("report"), dict):
            cleaned["report"].pop(bad, None)
        if isinstance(cleaned.get("artifacts"), dict):
            cleaned["artifacts"].pop(bad, None)
    return cleaned


def bump_hit_count(record: dict[str, Any]) -> dict[str, Any]:
    serving = dict(record.get("serving") or {})
    serving["hit_count"] = int(serving.get("hit_count") or 0) + 1
    serving["last_hit_at"] = time.time()
    out = dict(record)
    out["serving"] = serving
    return out


def persist_arm_compute_pg(record: dict[str, Any]) -> None:
    """UPSERT best-effort en lab_arm_compute (no bloquea el hot path)."""
    cleaned = strip_non_server_fields(record)
    identity = cleaned.get("identity") or {}
    arm_key = str(identity.get("arm_key") or "").strip()
    if not arm_key:
        return
    try:
        from prototipo.data.db.models import LabArmCompute
        from prototipo.lab.store import get_store

        store = get_store()
        with store._factory() as session:
            row = session.get(LabArmCompute, arm_key)
            if row is None:
                row = LabArmCompute(arm_key=arm_key)
                session.add(row)
            row.technique_id = str(identity.get("technique_id") or "")
            row.kb_fingerprint = str(identity.get("kb_fingerprint") or "-")
            row.question_norm = str(identity.get("question_norm") or "")
            row.computed_at = float(
                (cleaned.get("provenance") or {}).get("computed_at") or time.time()
            )
            row.record_json = cleaned
            session.commit()
    except Exception as exc:
        _LOG.debug("arm_compute pg upsert skipped: %s", exc)


def recall_arm_compute_pg(arm_key: str) -> Optional[dict[str, Any]]:
    key = str(arm_key or "").strip()
    if not key:
        return None
    try:
        from prototipo.data.db.models import LabArmCompute
        from prototipo.lab.store import get_store

        store = get_store()
        with store._factory() as session:
            row = session.get(LabArmCompute, key)
            if row is None or not isinstance(row.record_json, dict):
                return None
            return dict(row.record_json)
    except Exception as exc:
        _LOG.debug("arm_compute pg recall skipped: %s", exc)
        return None
