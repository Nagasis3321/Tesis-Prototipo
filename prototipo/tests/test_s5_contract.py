"""El lenguaje compartido S5 se escribe en metadata `s5_*`."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import META_EXTRACTIVE, META_FAMILY, META_UNIT
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.state import CompressionState, as_candidates, as_user_message


pytest.importorskip("yaml")


CATALOG_METHODS = [
    "compact",
    "cpc",
    "exit",
    "identity",
    "llmlingua2",
    "longllmlingua",
    "pruning",
    "recomp",
    "rerank",
    "summarization",
    "truncate_chars",
]


def test_catalog_has_exactly_the_eleven_s5_methods():
    catalog = MethodCatalog.from_file()
    assert catalog.known() == CATALOG_METHODS


def test_every_catalog_method_stamps_shared_metadata():
    catalog = MethodCatalog.from_file()
    chunks = [
        {"id": "a", "text": "Horario de DNI en RENAPER de 8 a 14. Sede Posadas."},
        {"id": "b", "text": "Impuesto municipal. La tasa vence el día 10."},
    ]
    for method_id in catalog.known():
        technique = catalog.build(method_id)
        state = CompressionState(
            user_message=as_user_message("¿horario de DNI?"),
            candidates=as_candidates(chunks),
            sequence_name=method_id,
        )
        state = TechniqueDecorator(identity_chain, technique, {})(state)
        assert state.candidates.chunks, method_id
        meta = state.candidates.chunks[0].metadata
        assert meta.get(META_FAMILY), method_id
        assert meta.get(META_UNIT), method_id
        assert META_EXTRACTIVE in meta, method_id
