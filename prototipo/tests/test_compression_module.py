"""Catálogo externo + secuencia nombrada + cadena de TechniqueDecorator."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import load_sequence
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.compression.technique import StubTechnique
from prototipo.core.exceptions import RequiresQueryError, UnknownMethodError, UnknownSequenceError


pytest.importorskip("yaml")


def test_catalog_lists_methods_from_yaml():
    catalog = MethodCatalog.from_file()
    known = catalog.known()
    assert "rerank" in known
    assert "truncate_chars" in known
    assert "recomp" in known
    assert "exit" in known
    assert "cpc" in known
    spec = catalog.spec("rerank")
    assert spec.requires_query is True
    assert spec.default_params["top_n"] == 7


def test_named_sequence_file_matches_its_content():
    spec = load_sequence("rerank_then_truncate")
    assert spec.name == "rerank_then_truncate"
    assert [step.method for step in spec.steps] == ["rerank", "truncate_chars"]
    assert spec.steps[0].params["top_n"] == 5
    assert spec.steps[1].params["max_chars"] == 800


def test_run_sequence_applies_params_on_short_chunks():
    chunks = [
        {"id": "a", "text": "chunk uno"},
        {"id": "b", "text": "chunk dos"},
    ]
    reduced = run_compression_sequence(
        "rerank_then_truncate",
        user_message="¿horario de inscripción?",
        candidates=chunks,
    )
    assert reduced.method_id == "rerank_then_truncate"
    assert [c.text for c in reduced.chunks] == ["chunk uno", "chunk dos"]
    rerank_params = reduced.params["steps"][0]["rerank"]
    truncate_params = reduced.params["steps"][1]["truncate_chars"]
    assert rerank_params["top_n"] == 5
    assert truncate_params["max_chars"] == 800
    assert not any("stub" in w.lower() for w in reduced.warnings)


def test_unknown_sequence_and_method():
    with pytest.raises(UnknownSequenceError):
        load_sequence("secuencia_que_no_existe")
    catalog = MethodCatalog.from_file()
    with pytest.raises(UnknownMethodError):
        catalog.build("metodo_inventado")


def test_decorator_injects_query_only_when_required():
    seen_queries: list[str | None] = []
    seen_params: list[dict] = []

    class Probe(StubTechnique):
        method_id = "probe"
        requires_query = True
        default_params = {"k": 1}

        def compress(self, chunks, params, query=None):
            seen_queries.append(query.text if query else None)
            seen_params.append(dict(params))
            return super().compress(chunks, params, query)

    class NoQuery(StubTechnique):
        method_id = "no_query"
        requires_query = False

        def compress(self, chunks, params, query=None):
            seen_queries.append(query.text if query else None)
            return super().compress(chunks, params, query)

    state = CompressionState(
        user_message=as_user_message("pregunta"),
        candidates=as_candidates(["texto"]),
    )
    chain = TechniqueDecorator(
        TechniqueDecorator(identity_chain, Probe(), {"k": 3}),
        NoQuery(),
        {},
    )
    chain(state)
    assert seen_queries == ["pregunta", None]
    assert seen_params == [{"k": 3}]


def test_prepare_variables_hides_state_from_technique():
    from prototipo.compression.decorator import prepare_variables

    class Probe(StubTechnique):
        method_id = "probe"
        requires_query = True
        default_params = {"top_n": 7}

    state = CompressionState(
        user_message=as_user_message("horario"),
        candidates=as_candidates(["a", "b"]),
    )
    variables = prepare_variables(Probe(), state, {"top_n": 5})
    assert set(variables) == {"chunks", "params", "query"}
    assert [c.text for c in variables["chunks"]] == ["a", "b"]
    assert variables["params"] == {"top_n": 5}
    assert variables["query"].text == "horario"


def test_query_aware_technique_requires_user_text():
    class NeedsQuery(StubTechnique):
        method_id = "needs_query"
        requires_query = True

    state = CompressionState(
        user_message=as_user_message("   "),
        candidates=as_candidates(["x"]),
    )
    deco = TechniqueDecorator(identity_chain, NeedsQuery(), {})
    with pytest.raises(RequiresQueryError):
        deco(state)
