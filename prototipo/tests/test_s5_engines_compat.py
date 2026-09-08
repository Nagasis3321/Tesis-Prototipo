"""Wrappers `(chunks, params, query)` de `offline.engines` siguen vivos."""

from prototipo.compression.offline import engines
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.core.context import Chunk, UserMessage


CHUNKS = [
    Chunk(id="tax", text="El impuesto municipal se paga en rentas. La tasa vence el día 10."),
    Chunk(
        id="dni",
        text="Inscripción de DNI en RENAPER. El horario de atención es de lunes a viernes de 8 a 14.",
    ),
    Chunk(id="faq", text="Preguntas frecuentes del portal. Cómo crear un usuario."),
]
QUESTION = UserMessage(text="¿cuál es el horario de inscripción de DNI en RENAPER?")


def test_truncate_wrapper_applies_char_budget():
    out, warnings = engines.truncate_by_chars(CHUNKS, {"max_chars": 40})
    assert len(joined_text(out)) <= 40
    assert warnings


def test_rerank_wrapper_puts_dni_first():
    out, warnings = engines.rerank_chunks(CHUNKS, {"top_n": 1}, QUESTION)
    assert [chunk.id for chunk in out] == ["dni"]
    assert any("offline" in w for w in warnings)


def test_prune_and_cpc_wrappers_shorten():
    origin = count_tokens(joined_text(CHUNKS))
    pruned, _ = engines.prune_sentences(CHUNKS, {"keep_ratio": 0.4}, QUESTION)
    cpc, _ = engines.cpc_score_sentences(CHUNKS, {"keep_ratio": 0.4}, QUESTION)
    assert count_tokens(joined_text(pruned)) < origin
    assert count_tokens(joined_text(cpc)) < origin


def test_extractive_summary_wrapper_uses_method_id():
    out, warnings = engines.extractive_summary(
        CHUNKS, {"max_tokens": 40}, QUESTION, method_id="summarization"
    )
    assert out
    assert any("summarization" in w for w in warnings)
    assert "DNI" in joined_text(out) or "RENAPER" in joined_text(out)


def test_prompt_and_long_wrappers_hit_token_budget():
    prompt, warnings = engines.prompt_compress(
        CHUNKS, {"target_tokens": 20, "backend": "offline"}, QUESTION
    )
    long, _ = engines.long_prompt_compress(
        CHUNKS, {"target_tokens": 20, "coarse_top_n": 1, "backend": "offline"}, QUESTION
    )
    assert count_tokens(joined_text(prompt)) <= 24
    assert count_tokens(joined_text(long)) <= 24
    assert any("offline" in w for w in warnings)


def test_compact_and_exit_wrappers_reduce():
    origin = count_tokens(joined_text(CHUNKS))
    compact, compact_w = engines.compact_iterative(CHUNKS, {"max_tokens": 20}, QUESTION)
    exit_out, _ = engines.exit_keep_drop(CHUNKS, {"keep_ratio": 0.4}, QUESTION)
    assert count_tokens(joined_text(compact)) < origin
    assert count_tokens(joined_text(exit_out)) < origin
    assert any("no se cargó" in w for w in compact_w)


def test_package_lazy_exports_wrappers():
    from prototipo.compression import offline

    assert callable(offline.truncate_by_chars)
    assert callable(offline.drop_tokens_to_budget)
