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


# --- C-RL: rerank_then_llmlingua2 -------------------------------------------


def test_crl_yaml_step_order_and_params():
    """Checklist teórico: rerank top_n=4 library → llmlingua2 target=550."""
    spec = load_sequence("rerank_then_llmlingua2")
    assert [s.method for s in spec.steps] == ["rerank", "llmlingua2"]
    assert spec.steps[0].params.get("top_n") == 4
    assert spec.steps[0].params.get("backend") == "library"
    assert spec.steps[1].params.get("target_tokens") == 550
    # auto = library si llmlingua instalado; offline en CI (paper-faithful condicional).
    assert spec.steps[1].params.get("backend") == "auto"


def test_crl_sequence_runs_offline_end_to_end():
    """Secuencia completa sin Docker: library/auto caen a offline si no hay libs."""
    reduced = run_compression_sequence(
        "rerank_then_llmlingua2",
        user_message="¿horario de inscripción del DNI en RENAPER?",
        candidates=CANDIDATES,
    )
    assert reduced.method_id == "rerank_then_llmlingua2"
    out = reduced.text or joined_text(reduced.chunks or [])
    assert out
    assert reduced.tokens_out <= reduced.tokens_in
    # Primer paso: library pedido; sin CE el warning de fallback es aceptable.
    step0 = reduced.params["steps"][0]["rerank"]
    assert step0["top_n"] == 4
    assert step0["backend"] == "library"
    assert reduced.params["steps"][1]["llmlingua2"]["target_tokens"] == 550
    assert reduced.params["steps"][1]["llmlingua2"]["backend"] == "auto"
    # Salida extractiva: no inventa sede que no estaba en candidatos.
    assert "Sarmiento" in out or "RENAPER" in out or "DNI" in out


def test_crl_rerank_preserves_chunk_text_before_llmlingua2():
    """Integridad post-rerank: el motor solo reordena/recorta cantidad."""
    from prototipo.compression.contract import TechniqueInput
    from prototipo.compression.modules.rerank.engine import RerankEngine
    from prototipo.core.context import Chunk, UserMessage

    chunks = [Chunk(id=c["id"], text=c["text"]) for c in CANDIDATES]
    originals = {c.id: c.text for c in chunks}
    out = RerankEngine().apply(
        TechniqueInput.from_call(
            "rerank",
            chunks,
            {"top_n": 7, "backend": "library"},
            UserMessage(text="¿horario DNI RENAPER?"),
        )
    )
    assert len(out.chunks) == 2
    for chunk in out.chunks:
        assert chunk.text == originals[chunk.id]
