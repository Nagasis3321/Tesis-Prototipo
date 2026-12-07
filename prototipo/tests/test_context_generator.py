"""Generador de contextos: técnicas en paralelo, etiquetadas, máx. 3."""

import pytest

from prototipo.core.exceptions import EmptyTechniquesError, TooManyTechniquesError
from prototipo.core.trials import TechniqueRequest
from prototipo.generation import generate_labeled_contexts


pytest.importorskip("yaml")


CHUNKS = [
    {"id": "a", "text": "Horarios del registro civil."},
    {"id": "b", "text": "Requisitos para el DNI."},
]


def test_three_catalog_methods_in_parallel():
    question = "¿cuál es el horario de inscripción?"
    bundle = generate_labeled_contexts(
        question,
        ["identity", "truncate_chars", "pruning"],
        candidates=CHUNKS,
    )
    keys = {item.technique_id for item in bundle.contexts}
    assert keys == {"identity", "truncate_chars", "pruning"}
    assert len(bundle.contexts) == 3
    assert [item.order for item in bundle.contexts] == [0, 1, 2]
    assert bundle.user_message.text == question
    for item in bundle.contexts:
        assert item.user_message.text == question
        assert item.reduced.method_id == item.technique_id
    original = [
        "Horarios del registro civil.",
        "Requisitos para el DNI.",
    ]
    by_id = bundle.by_technique()
    assert set(by_id) == keys
    assert [c.text for c in by_id["identity"].reduced.chunks] == original
    assert [c.text for c in by_id["truncate_chars"].reduced.chunks] == original
    pruning_text = by_id["pruning"].reduced.text or ""
    assert len(pruning_text) <= len("\n\n".join(original))


def test_four_techniques_rejected():
    with pytest.raises(TooManyTechniquesError):
        generate_labeled_contexts(
            "hola",
            ["identity", "truncate_chars", "pruning", "rerank"],
        )


def test_empty_techniques_rejected():
    with pytest.raises(EmptyTechniquesError):
        generate_labeled_contexts("hola", [])


def test_named_sequence_as_one_technique():
    bundle = generate_labeled_contexts(
        "¿horario?",
        ["identity", "rerank_then_truncate"],
        candidates=CHUNKS,
    )
    assert {item.technique_id for item in bundle.contexts} == {
        "identity",
        "rerank_then_truncate",
    }
    seq = bundle.by_technique()["rerank_then_truncate"]
    assert seq.reduced.method_id == "rerank_then_truncate"
    assert seq.technique_id == "rerank_then_truncate"
    assert seq.reduced.params["steps"][0]["rerank"]["top_n"] == 5
    assert seq.reduced.params["steps"][1]["truncate_chars"]["max_chars"] == 800
    identity = bundle.by_technique()["identity"]
    assert identity.reduced.method_id == "identity"
    assert identity.user_message.text == seq.user_message.text == "¿horario?"


def test_warm_catalog_only_imports_requested_methods():
    from prototipo.compression.catalog import MethodCatalog
    from prototipo.generation import generator as gen

    gen._WARMED_METHODS.clear()
    catalog = MethodCatalog.from_file()
    built: list[str] = []
    original = catalog.build

    def spy(method_id):
        built.append(method_id)
        return original(method_id)

    catalog.build = spy  # type: ignore[method-assign]
    gen.warm_generation_catalog(catalog, method_ids=["identity", "truncate_chars"])
    assert built == ["identity", "truncate_chars"]
    assert "summarization" not in built
    assert "llmlingua2" not in built
    assert "compact" not in built

    gen._WARMED_METHODS.clear()
    built.clear()
    gen.warm_generation_catalog(catalog, method_ids=["rerank_then_truncate"])
    assert "rerank" in built
    assert "truncate_chars" in built
    assert "summarization" not in built
    assert "pruning" not in built


def test_frontend_dict_as_user_message():
    inbound = {
        "question": "¿horario de inscripción?",
        "history": [
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "En qué puedo ayudar"},
        ],
    }
    bundle = generate_labeled_contexts(
        inbound,
        [TechniqueRequest(technique_id="identity", order=0)],
        candidates=CHUNKS,
    )
    assert bundle.user_message.text == "¿horario de inscripción?"
    assert [turn.content for turn in bundle.user_message.history] == [
        "Hola",
        "En qué puedo ayudar",
    ]
    labeled = bundle.contexts[0]
    assert labeled.user_message.text == bundle.user_message.text
    assert labeled.reduced.method_id == labeled.technique_id == "identity"


def test_s5_reduced_cache_reuses_same_compression(monkeypatch):
    from prototipo.data.agent import reset_data_agent
    from prototipo.data.cache.memory import MemoryCache

    monkeypatch.setenv("TESIS_S5_CACHE", "1")
    reset_data_agent(MemoryCache())
    first = generate_labeled_contexts(
        "¿Cuál es el horario de inscripción?",
        ["identity"],
        candidates=CHUNKS,
    )
    second = generate_labeled_contexts(
        "¿Cuál es el horario de inscripción?",
        ["identity"],
        candidates=CHUNKS,
    )
    assert first.contexts[0].reduced.as_text() == second.contexts[0].reduced.as_text()
    assert not first.contexts[0].reduced.params.get("s5_from_cache")
    assert second.contexts[0].reduced.params.get("s5_from_cache") is True
    assert second.contexts[0].reduced.params.get("s5_reduce_ms_orig") is not None


def test_same_candidates_share_tokens_in_across_techniques():
    """Todas las técnicas del compare miden el mismo contexto de entrada."""
    from prototipo.compression.offline.text import count_tokens, joined_text
    from prototipo.core.context import Chunk

    chunks = [Chunk(id=row["id"], text=row["text"]) for row in CHUNKS]
    expected = count_tokens(joined_text(chunks))
    bundle = generate_labeled_contexts(
        "¿horario de vacunación?",
        ["identity", "truncate_chars", "pruning"],
        candidates=CHUNKS,
    )
    by_id = bundle.by_technique()
    assert by_id["identity"].reduced.tokens_in == expected
    assert by_id["truncate_chars"].reduced.tokens_in == expected
    assert by_id["pruning"].reduced.tokens_in == expected


def test_remote_pruning_uses_approx_tokens_not_word_count(monkeypatch):
    """Regresión: poda remota no debe reportar tokens_in por .split() (palabras)."""
    from prototipo.compression.offline.text import count_tokens, joined_text
    from prototipo.core.context import CandidateSet, Chunk, UserMessage
    from prototipo.core.trials import TechniqueRequest
    from prototipo.generation import generator as gen

    long_text = ("Vacunas gratuitas en Misiones. " * 80).strip()
    chunks = [
        Chunk(id="c1", text=long_text),
        Chunk(id="c2", text=("Calendario nacional obligatorio. " * 60).strip()),
    ]
    candidates = CandidateSet(chunks=chunks)
    origin = joined_text(chunks)
    expected_in = count_tokens(origin)
    word_count = sum(max(1, len((c.text or "").split())) for c in chunks)
    assert word_count != expected_in  # el bug viejo divergía

    kept = [Chunk(id="c1", text=long_text[:200])]

    def fake_queue(payload):
        return {
            "ok": True,
            "chunks": [
                {
                    "id": c.id,
                    "text": c.text,
                    "score": 1.0,
                    "metadata": {},
                }
                for c in kept
            ],
            "text": "\n".join(c.text for c in kept),
            "warnings": [],
            "latency_ms": 12,
        }

    monkeypatch.setenv("TESIS_PRUNING_REMOTE", "1")
    monkeypatch.setattr(
        "prototipo.workers.pruning_queue.remote_pruning_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "prototipo.workers.pruning_queue.compress_via_queue",
        fake_queue,
    )

    reduced = gen._try_remote_pruning(
        TechniqueRequest(technique_id="pruning", order=0),
        UserMessage(text="¿qué vacunas hay?"),
        candidates,
    )
    assert reduced is not None
    assert reduced.tokens_in == expected_in
    assert reduced.tokens_in != word_count
    assert reduced.tokens_out == count_tokens(joined_text(kept))
