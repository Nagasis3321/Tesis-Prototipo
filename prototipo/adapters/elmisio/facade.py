"""Facade C6: process_chain expresado como Gate → pipeline S1–S6.

No se engancha a POST /answer/. El router ElMisio sigue llamando process_chain.
Cuando toque C6, el cambio en chatbot.py es una línea: process_chain_via_pipeline(...).
"""

from __future__ import annotations

from typing import Optional

from prototipo.adapters.elmisio.backend import load_system_template
from prototipo.core.pipeline import Pipeline
from prototipo.core.registry import get_default_registry, load_config
from prototipo.core.context import IncomingUserPayload, RunRecord


ELMISIO_BASELINE = {
    "method_id": "elmisio_baseline",
    "gate": "elmisio",
    "query_source": "elmisio",
    "conversation_source": "elmisio",
    "token_counter": "approx",
    "router": "identity",
    "retriever": "elmisio_hybrid",
    "reducer": "truncate_chars",
    "reducer_params": {"max_chars": 1200},
    "prompt_builder": "elmisio",
    "llm": "groq_llama70b",
    "retrieve_k": 7,
    "observers": ["metrics", "elmisio_persist"],
}

ELMISIO_IDENTITY = {
    **ELMISIO_BASELINE,
    "method_id": "elmisio_identity",
    "reducer": "identity",
    "reducer_params": {},
}


def build_elmisio_pipeline(method_id: str = "elmisio_baseline") -> Pipeline:
    from prototipo.adapters.elmisio.register import register_elmisio

    registry = get_default_registry()
    register_elmisio(registry)
    config = dict(ELMISIO_IDENTITY if method_id == "elmisio_identity" else ELMISIO_BASELINE)
    config["method_id"] = method_id
    pipeline = registry.build_pipeline(config)
    pipeline.template = load_system_template()
    return pipeline


def process_chain_via_pipeline(
    question: str,
    user_id: int,
    conversation_id: Optional[int] = None,
    method_id: str = "elmisio_baseline",
) -> dict:
    """Misma firma efectiva que process_chain; devuelve dict compatible con DataAnswer."""
    pipeline = build_elmisio_pipeline(method_id)
    inbound = IncomingUserPayload(
        text=question,
        user_id=user_id,
        conversation_id=conversation_id,
    )
    record: RunRecord = pipeline.run(inbound)
    payload = record.to_data_answer()
    payload["method_id"] = record.method_id
    payload["metrics"] = record.metrics.as_dict()
    return payload


def pipeline_from_yaml(path: str) -> Pipeline:
    from prototipo.adapters.elmisio.register import register_elmisio

    registry = get_default_registry()
    register_elmisio(registry)
    return registry.build_pipeline(load_config(path))
