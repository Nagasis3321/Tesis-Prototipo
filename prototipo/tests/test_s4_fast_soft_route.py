"""S4 rápido: soft-route sin 2º hybrid; helpers de filtro/boost sobre PRE."""

from __future__ import annotations

from types import SimpleNamespace

from prototipo.adapters.elmisio.backend import ensure_backend_on_path


def _doc(cid: str, catn: str):
    return SimpleNamespace(
        page_content=f"texto {cid}",
        metadata={"chunk_id": cid, "category_norm": catn, "category": catn},
    )


def test_fast_restrict_and_boost_from_pre():
    ensure_backend_on_path()
    from App.services.retrieval import (
        _fast_boost_from_pre,
        _fast_restrict_from_pre,
    )

    d_a1 = _doc("a1", "organismo_a")
    d_a2 = _doc("a2", "organismo_a")
    d_b1 = _doc("b1", "organismo_b")
    pre = [d_a1, d_a2, d_b1]
    details = [
        {"chunk_id": "a1", "catn": "organismo_a", "rrf_score": 0.9, "doc": d_a1},
        {"chunk_id": "b1", "catn": "organismo_b", "rrf_score": 0.8, "doc": d_b1},
        {"chunk_id": "a2", "catn": "organismo_a", "rrf_score": 0.7, "doc": d_a2},
    ]
    dbg = {"details": details, "cat_weights": {"organismo_a": 1.6, "organismo_b": 0.8}}

    focused, dbg_r = _fast_restrict_from_pre(
        pre, dbg, catn="organismo_a", final_k=2
    )
    assert focused is not None
    assert [d.metadata["chunk_id"] for d in focused] == ["a1", "a2"]
    assert (dbg_r or {}).get("fast_soft_route") == "restrict"

    boosted, dbg_b = _fast_boost_from_pre(
        pre, dbg, catn="organismo_b", final_k=2, boost_factor=2.0
    )
    # b1 0.8*2=1.6 > a1 0.9 → b1 primero
    assert [d.metadata["chunk_id"] for d in boosted][0] == "b1"
    assert (dbg_b or {}).get("fast_soft_route") == "boost"


def test_fast_restrict_falls_back_when_too_few():
    ensure_backend_on_path()
    from App.services.retrieval import _fast_restrict_from_pre

    d_b1 = _doc("b1", "organismo_b")
    pre = [d_b1]
    dbg = {
        "details": [
            {"chunk_id": "b1", "catn": "organismo_b", "rrf_score": 0.5, "doc": d_b1},
        ]
    }
    focused, _dbg = _fast_restrict_from_pre(
        pre, dbg, catn="organismo_a", final_k=4
    )
    assert focused is None
