"""Contratos HTTP de tesis. No se montan en el FastAPI de ElMisio (POST /answer/ intacto)."""

from __future__ import annotations

from typing import Any, Optional

from prototipo.core.context import ExperimentRunRequest, RunRecord
from prototipo.core.exceptions import UnknownSequenceError
from prototipo.core.registry import Registry, get_default_registry


def config_for_method(method_id: str) -> dict[str, Any]:
    """Catálogo mínimo. C7 agrega YAML; aquí hay defaults del núcleo."""
    if method_id in ("elmisio_baseline", "elmisio_identity"):
        from prototipo.adapters.elmisio.facade import ELMISIO_BASELINE, ELMISIO_IDENTITY

        cfg = dict(ELMISIO_IDENTITY if method_id == "elmisio_identity" else ELMISIO_BASELINE)
        cfg["method_id"] = method_id
        return cfg
    if method_id == "truncate_chars":
        return {
            "method_id": "truncate_chars",
            "reducer": "truncate_chars",
            "reducer_params": {"max_chars": 80},
            "observers": ["metrics"],
        }
    if method_id == "identity":
        return {
            "method_id": "identity",
            "reducer": "identity",
            "observers": ["metrics"],
        }
    try:
        from prototipo.compression.sequence import load_sequence

        spec = load_sequence(method_id)
        return {
            "method_id": spec.name,
            "compression_sequence": spec.name,
            "observers": ["metrics"],
        }
    except (UnknownSequenceError, FileNotFoundError, RuntimeError):
        pass
    return {
        "method_id": method_id,
        "reducer": "identity" if method_id == "identity" else method_id,
        "observers": ["metrics"],
    }


def run_experiment(
    request: ExperimentRunRequest,
    registry: Optional[Registry] = None,
    extra_config: Optional[dict] = None,
) -> dict[str, Any]:
    registry = registry or get_default_registry()
    config = config_for_method(request.method_id)
    if extra_config:
        config.update(extra_config)
    pipeline = registry.build_pipeline(config)
    record: RunRecord = pipeline.run(request.to_inbound())
    return record.to_http()


def run_experiment_parallel(
    question: str,
    method_ids: list[str],
    *,
    user_id: Optional[int] = None,
    conversation_id: Optional[int] = None,
    registry: Optional[Registry] = None,
) -> dict[str, Any]:
    from concurrent.futures import ThreadPoolExecutor

    workers = max(1, min(3, len(method_ids)))

    def _one(mid: str) -> dict[str, Any]:
        return run_experiment(
            ExperimentRunRequest(
                question=question,
                method_id=mid,
                user_id=user_id,
                conversation_id=conversation_id,
            ),
            registry=registry,
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_one, method_ids))
    return {"results": results}


def run_compare(
    inbound: dict | str,
    techniques: list,
    candidates=None,
    *,
    reveal_technique: bool = False,
) -> dict[str, Any]:
    """Evaluación comparativa: S1 → contextos paralelos → API → ficha de UI."""
    from prototipo.response import (
        build_user_facing_response_from_orchestrator,
        to_display_dict,
    )

    response = build_user_facing_response_from_orchestrator(
        inbound, techniques, candidates=candidates
    )
    return to_display_dict(response, reveal_technique=reveal_technique)


def try_fastapi_router():
    """Router opcional para montar en un app de tesis, no en main.py de ElMisio."""
    try:
        from fastapi import APIRouter, Body
    except ImportError:
        return None

    router = APIRouter(prefix="/experiment", tags=["tesis"])

    @router.post("/run")
    def experiment_run(body: dict = Body(...)):
        req = ExperimentRunRequest(
            question=body.get("question") or body.get("text") or body.get("message") or "",
            method_id=body.get("method_id", "identity"),
            conversation_id=body.get("conversation_id"),
            user_id=body.get("user_id"),
            history=body.get("history"),
        )
        return run_experiment(req)

    @router.post("/run-parallel")
    def experiment_run_parallel(body: dict = Body(...)):
        return run_experiment_parallel(
            body["question"],
            body["method_ids"],
            user_id=body.get("user_id"),
            conversation_id=body.get("conversation_id"),
        )

    @router.post("/compare")
    def experiment_compare(body: dict = Body(...)):
        inbound = {
            "question": body.get("question") or body.get("text") or body.get("message") or "",
            "history": body.get("history"),
            "conversation_id": body.get("conversation_id"),
            "user_id": body.get("user_id"),
        }
        techniques = body.get("techniques") or body.get("method_ids") or []
        return run_compare(
            inbound,
            techniques,
            candidates=body.get("candidates"),
            reveal_technique=bool(body.get("reveal_technique")),
        )

    return router
