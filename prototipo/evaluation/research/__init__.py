"""Capa de datos y fórmulas para las 3 preguntas de investigación (P1/P2/P3)."""

from __future__ import annotations

from prototipo.evaluation.research.formulas import (
    CLAUDE,
    DEFAULT_USD_PER_M_IN,
    DEFAULT_USD_PER_M_OUT,
    GROQ,
    GROQ_USD_PER_M_IN,
    GROQ_USD_PER_M_OUT,
    compression_rate_pct,
    delta_cost_usd,
    delta_t_neto_ms,
    overhead_pct,
    remaining_ratio,
    semantic_retention_index,
    spearman_rho,
    t_total_ms,
    weighted_ragas,
)
from prototipo.evaluation.research.instance import (
    derive_instance_metrics,
    lookup_gold_answer,
    retrieved_texts,
)
from prototipo.evaluation.research.dashboard import (
    dashboard,
    inspect_instance,
    side_by_side,
)
from prototipo.evaluation.research.queries import (
    audit_card,
    list_instances,
    p1_faithfulness_vs_compression,
    p2_latency_cost_table,
    p3_human_vs_ragas,
)

__all__ = [
    "CLAUDE",
    "DEFAULT_USD_PER_M_IN",
    "DEFAULT_USD_PER_M_OUT",
    "GROQ",
    "GROQ_USD_PER_M_IN",
    "GROQ_USD_PER_M_OUT",
    "audit_card",
    "dashboard",
    "compression_rate_pct",
    "delta_cost_usd",
    "delta_t_neto_ms",
    "derive_instance_metrics",
    "inspect_instance",
    "list_instances",
    "lookup_gold_answer",
    "overhead_pct",
    "p1_faithfulness_vs_compression",
    "p2_latency_cost_table",
    "p3_human_vs_ragas",
    "remaining_ratio",
    "retrieved_texts",
    "side_by_side",
    "semantic_retention_index",
    "spearman_rho",
    "t_total_ms",
    "weighted_ragas",
]
