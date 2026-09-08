"""Costo, ficha de evaluación y tiempos por etapa. Sin Groq."""

from prototipo.evaluation.cost_model import cost_usd
from prototipo.evaluation.technique_eval import (
    build_eval,
    conclusions_from_aggregates,
    estimate_llm_ms,
    judge_worth,
)


def test_cost_usd_grows_with_prompt_tokens():
    cheap = cost_usd(400, 180, provider="claude_sonnet")
    expensive = cost_usd(2000, 180, provider="claude_sonnet")
    assert cheap["usd_total"] < expensive["usd_total"]
    assert cheap["usd_prompt"] > 0
    groq = cost_usd(2000, 180, provider="groq_llama70")
    assert groq["usd_total"] < expensive["usd_total"]


def test_build_eval_times_from_t0_and_worth_it():
    original = "DNI RENAPER horario 8 a 14. Arancel 3500. " * 40
    compressed = "DNI RENAPER horario 8 a 14 arancel 3500."
    row = build_eval(
        policy_id="llmlingua2",
        original=original,
        compressed=compressed,
        question="¿horario DNI RENAPER?",
        must_keep=["dni", "renaper", "8"],
        retrieve_ms=80,
        reduce_ms=12,
        llm_ms=400,
        llm_called=True,
        identity_tokens_prompt=2000,
    )
    assert row.tokens_received > row.tokens_reduced_to
    assert row.tokens_cut == row.tokens_received - row.tokens_reduced_to
    assert row.timings.reduce_done_from_t0_ms == 92
    assert row.timings.answer_from_t0_ms == 80 + 12 + 400
    assert row.timings.llm_timed is True
    assert row.processing_speed_tok_s is not None
    assert row.processing_speed_tok_s > 0
    assert row.cost_saved_vs_identity_usd is not None
    assert row.cost_saved_vs_identity_usd > 0
    assert "worth_compressing" in row.worth_it
    assert row.validity > 0


def test_truncate_style_eval_flags_lost_digits():
    original = "Horario 8 a 14. Teléfono 0800 3672. Arancel 3500."
    compressed = "Trámite de documentación en la sede central."
    row = build_eval(
        policy_id="truncate_chars",
        original=original,
        compressed=compressed,
        question="horario dni",
        must_keep=["8", "14"],
        retrieve_ms=10,
        reduce_ms=1,
        llm_ms=200,
        identity_tokens_prompt=100,
    )
    judged = judge_worth(row)
    assert judged["keeps_digits"] is False
    assert judged["worth_compressing"] is False


def test_estimate_llm_ms_scales_with_prompt():
    assert estimate_llm_ms(400) < estimate_llm_ms(4000)
    assert estimate_llm_ms(0) >= 250


def test_conclusions_mention_cost_time_and_worth():
    lines = conclusions_from_aggregates(
        [
            {
                "id": "identity",
                "mean_validity": 1.0,
                "mean_reduction": 0.0,
                "mean_digit_recall": 1.0,
                "mean_reduce_ms": 1,
                "mean_llm_ms": 900,
                "mean_answer_from_t0_ms": 1200,
                "mean_cost_claude_usd": 0.01,
                "worth_compressing_share": 0.0,
            },
            {
                "id": "truncate_chars",
                "mean_validity": 0.68,
                "mean_reduction": 0.86,
                "mean_digit_recall": 0.22,
                "mean_reduce_ms": 2,
                "mean_llm_ms": 400,
                "mean_answer_from_t0_ms": 500,
                "mean_cost_claude_usd": 0.002,
                "mean_cost_saved_vs_identity_usd": 0.008,
                "worth_compressing_share": 0.1,
            },
            {
                "id": "pruning",
                "mean_validity": 0.82,
                "mean_reduction": 0.5,
                "mean_digit_recall": 1.0,
                "mean_reduce_ms": 40,
                "mean_llm_ms": 500,
                "mean_answer_from_t0_ms": 600,
                "mean_cost_claude_usd": 0.004,
                "mean_cost_saved_vs_identity_usd": 0.006,
                "worth_compressing_share": 0.9,
            },
        ]
    )
    blob = " ".join(lines).lower()
    assert "identity" in blob
    assert "truncate" in blob
    assert "pruning" in blob
    assert "vale" in blob
