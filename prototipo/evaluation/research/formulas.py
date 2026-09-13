"""Fórmulas de las preguntas de investigación P1 / P2 / P3.

Nombres de campo en inglés; comentarios en castellano.
No dependen de scipy: Spearman se calcula a mano (ranking promedio).
"""

from __future__ import annotations

from typing import Optional, Sequence

from prototipo.evaluation.cost_model import PROVIDERS

# Precios default del compare de tesis / producto (USD por 1M tokens).
CLAUDE = PROVIDERS["claude_sonnet"]
GROQ = PROVIDERS["groq_llama70"]
DEFAULT_USD_PER_M_IN = float(CLAUDE["usd_per_m_input"])
DEFAULT_USD_PER_M_OUT = float(CLAUDE["usd_per_m_output"])
GROQ_USD_PER_M_IN = float(GROQ["usd_per_m_input"])
GROQ_USD_PER_M_OUT = float(GROQ["usd_per_m_output"])


def compression_rate_pct(tokens_base, tokens_comp) -> Optional[float]:
    """%CR = (1 - Tks_in_comp / Tks_in_base) * 100. None si base<=0."""
    try:
        base = float(tokens_base)
        comp = float(tokens_comp)
    except (TypeError, ValueError):
        return None
    if base <= 0:
        return None
    return (1.0 - (comp / base)) * 100.0


def remaining_ratio(tokens_base, tokens_comp) -> Optional[float]:
    """Fracción que queda = Tks_in_comp / Tks_in_base (homónimo compression_ratio actual)."""
    try:
        base = float(tokens_base)
        comp = float(tokens_comp)
    except (TypeError, ValueError):
        return None
    if base <= 0:
        return None
    return comp / base


def overhead_pct(t_comp_ms, t_total_ms) -> Optional[float]:
    """%OH = T_comp / T_total * 100. None si total<=0."""
    try:
        comp = float(t_comp_ms)
        total = float(t_total_ms)
    except (TypeError, ValueError):
        return None
    if total <= 0:
        return None
    return (comp / total) * 100.0


def t_total_ms(t_comp_ms, t_inf_ms) -> int:
    """T_total = T_comp + T_inf (enteros no negativos)."""
    try:
        comp = int(t_comp_ms or 0)
    except (TypeError, ValueError):
        comp = 0
    try:
        inf = int(t_inf_ms or 0)
    except (TypeError, ValueError):
        inf = 0
    return max(0, comp) + max(0, inf)


def semantic_retention_index(faithfulness_comp, faithfulness_identity) -> Optional[float]:
    """IRS = Faithfulness_comp / Faithfulness_identity. None si identity es None o 0."""
    try:
        identity = float(faithfulness_identity)
    except (TypeError, ValueError):
        return None
    if identity == 0:
        return None
    try:
        comp = float(faithfulness_comp)
    except (TypeError, ValueError):
        return None
    return comp / identity


def delta_t_neto_ms(t_total_identity_ms, t_total_pipeline_ms) -> Optional[int]:
    """ΔT_neto = T_total_identity - T_total_pipeline. Positivo = ahorro de tiempo."""
    try:
        identity = int(t_total_identity_ms)
        pipeline = int(t_total_pipeline_ms)
    except (TypeError, ValueError):
        return None
    return identity - pipeline


def delta_cost_usd(
    *,
    tokens_base,
    tokens_comp,
    tokens_out,
    usd_per_m_in,
    usd_per_m_out,
    cost_aux_usd: float = 0.0,
) -> Optional[float]:
    """ΔC = (Tks_base*Pin + Tks_out*Pout) - (Tks_comp*Pin + Tks_out*Pout + C_aux)."""
    try:
        base = max(0, int(tokens_base))
        comp = max(0, int(tokens_comp))
        out = max(0, int(tokens_out or 0))
        pin = float(usd_per_m_in)
        pout = float(usd_per_m_out)
        aux = float(cost_aux_usd or 0.0)
    except (TypeError, ValueError):
        return None
    identity = (base * pin + out * pout) / 1_000_000.0
    pipeline = (comp * pin + out * pout) / 1_000_000.0 + aux
    return identity - pipeline


def weighted_ragas(
    faithfulness,
    answer_relevancy,
    context_precision,
    weights: Sequence[float] = (0.4, 0.3, 0.3),
) -> Optional[float]:
    """Media ponderada 0–1. None si faltan las tres métricas."""
    if faithfulness is None or answer_relevancy is None or context_precision is None:
        return None
    try:
        values = (
            float(faithfulness),
            float(answer_relevancy),
            float(context_precision),
        )
        w0, w1, w2 = (float(weights[0]), float(weights[1]), float(weights[2]))
    except (TypeError, ValueError, IndexError):
        return None
    total_w = w0 + w1 + w2
    if total_w <= 0:
        return None
    return (w0 * values[0] + w1 * values[1] + w2 * values[2]) / total_w


def _average_ranks(values: Sequence[float]) -> list[float]:
    """Ranking promedio (midrank) ante empates. Rango 1..n, valor más chico = rango 1."""
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and values[order[j]] == values[order[i]]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[order[k]] = avg
        i = j
    return ranks


def spearman_rho(ranks_a: Sequence[float], ranks_b: Sequence[float]) -> Optional[float]:
    """ρ de Spearman. Fórmula del documento: 1 - 6Σd² / n(n²-1).

    Empates: ranking promedio. n<2 → None. No usa scipy.
    """
    if ranks_a is None or ranks_b is None:
        return None
    try:
        a = [float(x) for x in ranks_a]
        b = [float(x) for x in ranks_b]
    except (TypeError, ValueError):
        return None
    n = len(a)
    if n < 2 or n != len(b):
        return None
    ra = _average_ranks(a)
    rb = _average_ranks(b)
    d2 = sum((x - y) ** 2 for x, y in zip(ra, rb))
    denom = n * (n * n - 1)
    if denom == 0:
        return None
    return 1.0 - (6.0 * d2) / denom
