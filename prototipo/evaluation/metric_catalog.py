"""Claves que el glosario `METRICAS.md` debe definir de forma explícita.

No duplica la prosa: solo el inventario para que un campo nuevo no se
publique sin concepto canónico. Definiciones: prototipo/evaluation/METRICAS.md
"""

from __future__ import annotations

from dataclasses import fields

from prototipo.evaluation.technique_eval import StageTimings, TechniqueEval

GLOSSARY_PATH = "prototipo/evaluation/METRICAS.md"

# Ficha tesis.technique_eval.v1 (campos planos + timings).
TECHNIQUE_EVAL_KEYS: tuple[str, ...] = tuple(
    f.name for f in fields(TechniqueEval) if f.name not in {"schema", "timings"}
)
TIMING_KEYS: tuple[str, ...] = tuple(f.name for f in fields(StageTimings))

# Homónimos y alias que aparecen en JSON/CSV y se confunden al escribir.
SURFACE_ALIAS_KEYS: tuple[str, ...] = (
    "tokens_in",
    "tokens_out",
    "latency_ms",
    "wall_ms",
    "ratio",
    "retrieved",
    "llm_ms_source",
    "preview",
    "conclusions",
    "worth_compressing",
    "worth_compressing_share",
    "score",
    "query_coverage",
    "win_rate",
    "likert_overall",
)

CAMPAIGN_MEAN_KEYS: tuple[str, ...] = (
    "mean_validity",
    "mean_reduction",
    "mean_fact_recall",
    "mean_digit_recall",
    "mean_query_coverage",
    "mean_tokens_out",
    "mean_tokens_received",
    "mean_tokens_cut",
    "mean_reduce_ms",
    "mean_retrieve_ms",
    "mean_reduce_done_from_t0_ms",
    "mean_llm_send_from_t0_ms",
    "mean_llm_ms",
    "mean_answer_from_t0_ms",
    "mean_processing_speed_tok_s",
    "mean_cost_claude_usd",
    "mean_cost_groq_usd",
    "mean_cost_saved_vs_identity_usd",
)

# Análisis no humano (RAGAS) — lab stats / JSONL / UI.
NON_HUMAN_RAGAS_KEYS: tuple[str, ...] = (
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "ragas_mean_faithfulness",
    "ragas_mean_answer_relevancy",
    "ragas_mean_context_precision",
    "ragas_n_ready",
    "ragas_n_pending",
    "ragas_n_skipped",
)

# Preguntas de investigación P1/P2/P3 (fórmulas + instancia persistida).
RESEARCH_KEYS: tuple[str, ...] = (
    "cr_pct",
    "oh_pct",
    "irs",
    "t_total_ms",
    "delta_t_neto_ms",
    "delta_cost_usd",
    "cost_aux_usd",
    "spearman_rho",
    "retrieved_context",
    "gold_answer",
    "weighted_ragas",
)


def keys_required_in_glossary() -> tuple[str, ...]:
    seen: list[str] = []
    for key in (
        TECHNIQUE_EVAL_KEYS
        + TIMING_KEYS
        + SURFACE_ALIAS_KEYS
        + CAMPAIGN_MEAN_KEYS
        + NON_HUMAN_RAGAS_KEYS
        + RESEARCH_KEYS
    ):
        if key not in seen:
            seen.append(key)
    return tuple(seen)
