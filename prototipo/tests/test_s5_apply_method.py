"""apply_method / decorator: extras de S5 llegan a ReducedContext. Sin stub."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.offline.text import count_tokens
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.core.exceptions import RequiresQueryError
from prototipo.generation import generate_labeled_contexts
from prototipo.http.catalog import apply_method


pytest.importorskip("yaml")

CANDIDATES = [
    {
        "id": "tax",
        "text": (
            "El impuesto inmobiliario municipal se paga en rentas. "
            "La tasa se vence el día 10 de cada mes. "
        )
        * 8,
    },
    {
        "id": "dni",
        "text": (
            "Inscripción de DNI en RENAPER. "
            "El horario de atención es de lunes a viernes de 8 a 14. "
            "La sede de Posadas queda en calle Sarmiento 123. "
        )
        * 8,
    },
]
QUESTION = "¿cuándo inscribo el DNI y cuál es el horario de RENAPER?"
ORIGIN = "\n\n".join(item["text"] for item in CANDIDATES)


def test_apply_method_identity_reports_equal_tokens():
    reduced = apply_method("identity", QUESTION, CANDIDATES)
    assert reduced.tokens_in == reduced.tokens_out == count_tokens(ORIGIN)
    assert reduced.ratio == 1.0
    assert reduced.text == ORIGIN
    assert not reduced.warnings


def test_apply_method_truncate_reports_smaller_token_count():
    reduced = apply_method("truncate_chars", QUESTION, CANDIDATES)
    assert reduced.tokens_in == count_tokens(ORIGIN)
    assert reduced.tokens_out < reduced.tokens_in
    assert len(reduced.text or "") <= 1200
    assert reduced.ratio < 1.0


@pytest.mark.parametrize("method_id", MethodCatalog.from_file().known())
def test_every_catalog_method_via_apply_method(method_id):
    reduced = apply_method(method_id, QUESTION, CANDIDATES)
    assert reduced.method_id == method_id
    assert reduced.chunks
    assert reduced.tokens_in > 0
    assert reduced.tokens_out <= reduced.tokens_in
    assert not any("stub" in w.lower() for w in reduced.warnings)
    meta = reduced.chunks[0].metadata
    assert meta.get("s5_family")
    assert meta.get("s5_unit")
    assert "s5_extractive" in meta


def test_sequence_keeps_original_tokens_in():
    reduced = run_compression_sequence(
        "rerank_then_truncate",
        user_message=QUESTION,
        candidates=CANDIDATES,
    )
    assert reduced.tokens_in == count_tokens(ORIGIN)
    assert reduced.tokens_out < reduced.tokens_in
    assert reduced.method_id == "rerank_then_truncate"


def test_decorator_copies_extras_into_state():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("pruning")
    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name="pruning",
    )
    state = TechniqueDecorator(
        identity_chain,
        technique,
        {"keep_ratio": 0.4, "scorer": "overlap", "backend": "offline"},
    )(state)
    assert state.extras["tokens_in"] == count_tokens(ORIGIN)
    assert state.extras["tokens_out"] < state.extras["tokens_in"]
    assert state.extras["pruning"]["scorer"] == "overlap_lexical"
    assert state.extras["ratio"] < 1.0


def test_compare_bundle_identity_has_tokens():
    bundle = generate_labeled_contexts(QUESTION, ["identity", "truncate_chars"], candidates=CANDIDATES)
    by_id = bundle.by_technique()
    assert by_id["identity"].reduced.tokens_in == by_id["identity"].reduced.tokens_out
    assert by_id["truncate_chars"].reduced.tokens_out < by_id["truncate_chars"].reduced.tokens_in


def test_query_aware_apply_method_requires_user_text():
    with pytest.raises(RequiresQueryError):
        apply_method("pruning", "   ", CANDIDATES)
