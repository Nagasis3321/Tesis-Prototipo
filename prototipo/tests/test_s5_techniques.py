"""Motores S5 reales (offline, sin Docker ni pesos)."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.core.context import Chunk
from prototipo.generation import generate_labeled_contexts


pytest.importorskip("yaml")


DNI = (
    "Inscripción de DNI en RENAPER. "
    "El horario de atención es de lunes a viernes de 8 a 14. "
    "La sede de Posadas queda en calle Sarmiento 123. "
    "Debe llevar DNI anterior, partida de nacimiento y foto 4x4. "
) * 6

TAX = (
    "El impuesto inmobiliario municipal se paga en rentas. "
    "La tasa se vence el día 10 de cada mes. "
    "No corresponde al registro nacional de las personas. "
) * 6

FAQ = (
    "Preguntas frecuentes del portal ciudadano. "
    "Cómo crear un usuario y recuperar la contraseña. "
    "Términos y condiciones del sitio web institucional. "
) * 6

CANDIDATES = [
    {"id": "tax", "text": TAX},
    {"id": "dni", "text": DNI},
    {"id": "faq", "text": FAQ},
]

QUESTION = "¿cuándo inscribo el DNI y cuál es el horario de RENAPER?"


def _run(method_id: str, **params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build(method_id)
    from prototipo.compression.decorator import TechniqueDecorator, identity_chain
    from prototipo.compression.state import CompressionState, as_candidates, as_user_message

    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name=method_id,
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def test_identity_keeps_all_text():
    state = _run("identity")
    assert joined_text(state.candidates.chunks) == joined_text(
        [Chunk(id=c["id"], text=c["text"]) for c in CANDIDATES]
    )
    assert not any("stub" in w.lower() for w in state.warnings)


def test_truncate_applies_global_char_budget():
    state = _run("truncate_chars", max_chars=80)
    text = joined_text(state.candidates.chunks)
    assert len(text) <= 80
    assert len(text) < len(DNI)
    assert any("truncate_chars" in w for w in state.warnings)


def test_rerank_puts_relevant_chunk_first_and_drops_tail():
    state = _run("rerank", top_n=1)
    ids = [c.id for c in state.candidates.chunks]
    assert ids == ["dni"]
    assert "RENAPER" in state.candidates.chunks[0].text


def test_pruning_is_shorter_and_extractive():
    state = _run("pruning", keep_ratio=0.4, scorer="overlap", backend="offline")
    out = joined_text(state.candidates.chunks)
    origin = "\n\n".join(c["text"] for c in CANDIDATES)
    assert len(out) < len(origin)
    assert "DNI" in out or "RENAPER" in out


def test_summarization_respects_max_tokens():
    state = _run("summarization", max_tokens=40, backend="offline")
    assert count_tokens(joined_text(state.candidates.chunks)) <= 48
    assert "DNI" in joined_text(state.candidates.chunks) or "horario" in joined_text(
        state.candidates.chunks
    ).lower()


def test_summarization_is_decoupled_from_recomp():
    recomp = _run("recomp", max_tokens=40)
    summary = _run("summarization", max_tokens=40, backend="offline")
    # Mismos fixtures pueden solaparse en texto, pero la forma de salida difiere.
    assert [c.id for c in summary.candidates.chunks] == ["summary"]
    assert "summary" not in [c.id for c in recomp.candidates.chunks]


def test_llmlingua2_offline_hits_token_budget():
    state = _run("llmlingua2", target_tokens=30, backend="offline")
    out = joined_text(state.candidates.chunks)
    assert count_tokens(out) <= 36
    assert count_tokens(out) < count_tokens("\n\n".join(c["text"] for c in CANDIDATES))
    assert any("offline" in w for w in state.warnings)


def test_longllmlingua_is_shorter_than_identity():
    state = _run("longllmlingua", target_tokens=40, coarse_top_n=2)
    origin = "\n\n".join(c["text"] for c in CANDIDATES)
    assert count_tokens(joined_text(state.candidates.chunks)) < count_tokens(origin)


def test_compact_exit_and_cpc_reduce():
    origin_tokens = count_tokens("\n\n".join(c["text"] for c in CANDIDATES))
    compact = _run("compact", max_tokens=50)
    exit_state = _run("exit", keep_ratio=0.4)
    cpc = _run("cpc", keep_ratio=0.4)
    assert count_tokens(joined_text(compact.candidates.chunks)) < origin_tokens
    assert count_tokens(joined_text(exit_state.candidates.chunks)) < origin_tokens
    assert count_tokens(joined_text(cpc.candidates.chunks)) < origin_tokens


def test_compare_identity_truncate_and_pruning_are_distinct_on_long_text():
    bundle = generate_labeled_contexts(
        QUESTION,
        [
            "identity",
            "truncate_chars",
            {"id": "pruning", "params": {"scorer": "overlap", "backend": "offline"}},
        ],
        candidates=CANDIDATES,
    )
    by_id = bundle.by_technique()
    identity = by_id["identity"].reduced.text or ""
    truncate = by_id["truncate_chars"].reduced.text or ""
    pruning = by_id["pruning"].reduced.text or ""
    assert identity == "\n\n".join(c["text"] for c in CANDIDATES)
    assert len(truncate) <= 1200
    assert len(truncate) < len(identity)
    assert len(pruning) < len(identity)
