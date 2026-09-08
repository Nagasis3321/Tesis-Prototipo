"""Las 18 cadenas YAML cargan y comprimen sin Docker."""

import pytest

from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import list_named_sequences, load_sequence


pytest.importorskip("yaml")


EXPECTED_SEQUENCES = [
    "llmlingua2_then_truncate",
    "pruning_then_llmlingua2",
    "pruning_then_summarization",
    "pruning_then_truncate",
    "rerank3_llmlingua2_truncate",
    "rerank3_then_truncate",
    "rerank_exit_truncate",
    "rerank_llmlingua2_truncate",
    "rerank_pruning_truncate",
    "rerank_summarization_truncate",
    "rerank_then_exit",
    "rerank_then_llmlingua2",
    "rerank_then_llmlingua2_tight",
    "rerank_then_pruning",
    "rerank_then_pruning_mild",
    "rerank_then_summarization",
    "rerank_then_truncate",
    "summarization_then_truncate",
]

CANDIDATES = [
    {
        "id": "noise",
        "text": (
            "Trámite de rentas municipales. La tasa vence el día 10. "
            "Oficina de impuestos en el centro cívico. " * 20
        ),
    },
    {
        "id": "dni",
        "text": (
            "Inscripción de DNI. Horario de RENAPER de 8 a 14. "
            "Sede Posadas, Sarmiento 123. Llevar partida y foto. " * 20
        ),
    },
]


def test_all_named_sequences_are_present():
    assert list_named_sequences() == EXPECTED_SEQUENCES


@pytest.mark.parametrize("name", EXPECTED_SEQUENCES)
def test_sequence_file_name_matches_content(name):
    spec = load_sequence(name)
    assert spec.name == name
    assert spec.steps


@pytest.mark.parametrize("name", EXPECTED_SEQUENCES)
def test_sequence_compresses_long_candidates(name):
    origin = "\n\n".join(item["text"] for item in CANDIDATES)
    reduced = run_compression_sequence(
        name,
        user_message="¿horario de inscripción del DNI en RENAPER?",
        candidates=CANDIDATES,
    )
    assert reduced.method_id == name
    out = reduced.text or joined_text(reduced.chunks or [])
    assert out
    assert not any("stub" in w.lower() for w in reduced.warnings)
    assert count_tokens(out) <= count_tokens(origin)
    assert reduced.tokens_in > 0
    assert reduced.tokens_out <= reduced.tokens_in
    assert len(reduced.params["steps"]) == len(load_sequence(name).steps)
