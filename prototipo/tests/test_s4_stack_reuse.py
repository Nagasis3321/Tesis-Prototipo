"""S4 en caliente no vuelve a hashear la KB (T_retrieve no debe pagar I/O de PDFs)."""

from pathlib import Path

from prototipo.adapters.elmisio import retrieval_stack as rs
from prototipo.http.s4_runtime import peek_kb_fingerprint
from prototipo.http.warmup import reset_warmup_for_tests, warm_retrieval_stack_now


def test_load_retrieval_stack_skips_rehash_when_warm(monkeypatch):
    previous = rs._STACK
    fake = rs.ElMisioRetrievalStack(
        kb_root=Path("."),
        index_directory=Path("."),
        category_names=[],
        all_documents=[],
        bm25=None,
        idx2doc={},
        indices_por_categoria={},
        global_faiss=None,
        fingerprint="cached-fp",
    )
    rs._STACK = fake

    def boom(*_args, **_kwargs):
        raise AssertionError("no debe rehashear la KB en caliente")

    monkeypatch.setattr(rs, "compute_kb_fingerprint", boom)
    monkeypatch.setattr(rs, "require_knowledge_base", boom)
    try:
        assert rs.load_retrieval_stack() is fake
        assert rs.cached_kb_fingerprint() == "cached-fp"
        assert peek_kb_fingerprint(None) == "cached-fp"
    finally:
        rs._STACK = previous


def test_warm_retrieval_stack_now_skips_inside_pytest():
    reset_warmup_for_tests()
    assert warm_retrieval_stack_now() is False
