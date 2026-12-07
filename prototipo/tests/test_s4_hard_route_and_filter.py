"""Soft-route duro + filtro rivales pre-S5 (C_ret compartido)."""

from __future__ import annotations

import os
from types import SimpleNamespace

from prototipo.adapters.elmisio.backend import ensure_backend_on_path
from prototipo.core.context import CandidateSet, Chunk, RetrievalRoute
from prototipo.generation.s4_context_filter import (
    filter_candidates_for_query,
    resolve_intent,
)


def _doc(cid: str, catn: str):
    return SimpleNamespace(
        page_content=f"texto {cid}",
        metadata={"chunk_id": cid, "category_norm": catn, "category": catn},
    )


def test_hard_restrict_never_pads_other_categories(monkeypatch):
    ensure_backend_on_path()
    from App.services.retrieval import _fast_restrict_from_pre

    monkeypatch.setenv("TESIS_S4_HARD_SOFT_ROUTE", "1")
    d_a1 = _doc("a1", "organismo_a")
    d_b1 = _doc("b1", "organismo_b")
    pre = [d_a1, d_b1]
    details = [
        {"chunk_id": "a1", "catn": "organismo_a", "rrf_score": 0.9, "doc": d_a1},
        {"chunk_id": "b1", "catn": "organismo_b", "rrf_score": 0.8, "doc": d_b1},
    ]
    dbg = {"details": details}
    focused, dbg_r = _fast_restrict_from_pre(
        pre, dbg, catn="organismo_a", final_k=4, hard=True
    )
    assert focused is not None
    assert [d.metadata["chunk_id"] for d in focused] == ["a1"]
    assert (dbg_r or {}).get("soft_route_mode") == "hard"
    assert all(d.metadata["chunk_id"] != "b1" for d in focused)


def test_rival_filter_emsa_drops_other_orgs():
    os.environ["TESIS_S4_RIVAL_FILTER"] = "1"
    chunks = [
        Chunk(
            id="0",
            text="Oficina Comercial EMSA Ayacucho 2035 horario 07:00 a 13:45",
            metadata={"category_norm": "energia de misiones sa", "soft_route_mode": "hard"},
        ),
        Chunk(
            id="1",
            text="Municipalidad de Posadas San Martin 1579 0800-888-2483",
            metadata={"category_norm": "municipalidad de posadas"},
        ),
        Chunk(
            id="2",
            text="RENAPER ANSES Posadas DNI pasaporte",
            metadata={"category_norm": "registro nacional de las personas"},
        ),
    ]
    cands = CandidateSet(chunks=chunks, route=RetrievalRoute.ONCE)
    out = filter_candidates_for_query(
        cands, "horario oficina EMSA Posadas", soft_route_mode="hard"
    )
    assert out.domain == "emsa"
    assert out.intent == "horario"
    assert len(out.candidates.chunks) == 1
    assert out.candidates.chunks[0].id == "0"
    assert "s4_rival_filter" in out.warnings


def test_intent_horario():
    assert resolve_intent("horario oficina EMSA Posadas") == "horario"
    assert resolve_intent("requisitos alta de servicio EMSA") == "requisitos"
    assert resolve_intent("¿Cuánto sale el arancel del DNI en RENAPER Posadas?") == "costo"


def test_filter_kept_original_when_empty():
    os.environ["TESIS_S4_RIVAL_FILTER"] = "1"
    chunks = [
        Chunk(
            id="x",
            text="Solo texto sin anclas de dominio conocido",
            metadata={"category_norm": "informacion general"},
        )
    ]
    cands = CandidateSet(chunks=chunks, route=RetrievalRoute.ONCE)
    out = filter_candidates_for_query(cands, "horario oficina EMSA Posadas")
    assert len(out.candidates.chunks) == 1
    assert "s4_rival_filter_kept_original" in out.warnings


def test_passage_focus_keeps_cost_not_only_centers():
    os.environ["TESIS_S4_RIVAL_FILTER"] = "1"
    os.environ["TESIS_S4_PASSAGE_FOCUS"] = "1"
    os.environ["TESIS_S4_MAX_CHARS_PRE_S5"] = "2800"
    os.environ["TESIS_S4_PASSAGE_WINDOW"] = "500"
    os.environ["TESIS_S4_MAX_PASSAGES"] = "3"
    centers = (
        "1. Centros de Documentación RENAPER en Misiones\n"
        "• RENAPER ANSES Posadas\n"
        "o Dirección: 3 De Febrero 1940\n"
        "o Horario: Lunes a Viernes, 8 a 14 h.\n"
        "o Pago: Tarjeta de débito/crédito.\n"
    )
    padding = ("texto irrelevante de relleno sin costos. " * 100) + "\n"
    costs = (
        "6. Primer DNI (Recién Nacidos)\n"
        "• Costo:\n"
        "o Gratis (hasta 6 meses).\n"
        "o $7,500 (pasados 6 meses).\n"
        "8. Actualización de DNI\n"
        "o Costo: $7,500.\n"
        "10. DNI 24 Horas\n"
        "• Costo: $29,500.\n"
    )
    big = centers + padding + costs
    assert len(big) > 3000
    chunks = [
        Chunk(
            id="chunk_7",
            text=big,
            metadata={"category_norm": "registro nacional de las personas"},
        )
    ]
    cands = CandidateSet(chunks=chunks, route=RetrievalRoute.ONCE)
    out = filter_candidates_for_query(
        cands,
        "¿Cuánto sale el arancel del DNI en RENAPER Posadas?",
        soft_route_mode="hard",
    )
    assert out.intent == "costo"
    assert out.domain == "dni"
    blob = "\n".join(out.retrieved_texts)
    assert "7,500" in blob or "7500" in blob or "$29,500" in blob
    assert out.extras.get("chars_post_filter", 10**9) <= 2800
    assert "s4_passage_focus" in out.warnings or out.extras.get("passage_focus")


def test_passage_focus_horario_emsa_budget():
    os.environ["TESIS_S4_PASSAGE_FOCUS"] = "1"
    os.environ["TESIS_S4_MAX_CHARS_PRE_S5"] = "1200"
    long_head = "Introduccion general EMSA politica institucional. " * 40
    horario = (
        "1. Oficinas Comerciales y Horarios de Atención\n"
        "• Oficina Comercial Central (Yaboti)\n"
        "Dirección: Ayacucho 2035, POSADAS\n"
        "Horario: Lunes a Viernes de 07:00 a 13:45 hs\n"
        "Teléfono: 0376-4427027\n"
    )
    tail = "Anexos varios sin utilidad. " * 40
    chunks = [
        Chunk(
            id="e1",
            text=long_head + horario + tail,
            metadata={"category_norm": "energia de misiones sa"},
        )
    ]
    out = filter_candidates_for_query(
        CandidateSet(chunks=chunks),
        "horario oficina EMSA Posadas",
        soft_route_mode="hard",
    )
    blob = "\n".join(out.retrieved_texts)
    assert "07:00" in blob
    assert "13:45" in blob
    assert len(blob) <= 1300
