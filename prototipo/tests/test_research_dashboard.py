"""Dashboard tesista: taxonomía, 5 vistas y comparador side-by-side."""

from __future__ import annotations

from prototipo.data.ledger import query_hash
from prototipo.evaluation.research.dashboard import (
    dashboard,
    deleted_spans,
    inspect_instance,
    side_by_side,
)
from prototipo.evaluation.research.taxonomy import classify, facets_catalog
from prototipo.lab.store import get_store


Q_G01 = "¿Cómo tramito el DNI en RENAPER?"
Q_G05 = "¿Cómo saco un turno en un hospital público?"
CRET_G01 = (
    "Para tramitar el DNI en RENAPER hay que reunir requisitos, sacar turno "
    "y presentarse en un lugar de emisión habilitado con documentación original."
)
CCOMP_G01 = "Para tramitar el DNI en RENAPER hay que reunir requisitos y sacar turno."


def _row(
    *,
    score_id: str,
    run_id: str,
    technique_id: str,
    question: str,
    query_id: str,
    faithfulness: float,
    relevancy: float,
    tokens_pre: int,
    tokens_post: int,
    t_comp_ms: int,
    t_inf_ms: int,
    retrieved: str,
    compressed: str,
) -> dict:
    return {
        "score_id": score_id,
        "run_id": run_id,
        "query_id": query_id,
        "technique_id": technique_id,
        "question": question,
        "answer": compressed,
        "retrieved_context": [retrieved],
        "compressed_context": compressed,
        "gold_answer": "respuesta gold de prueba",
        "status": "ready",
        "source": "stub",
        "faithfulness": faithfulness,
        "answer_relevancy": relevancy,
        "context_precision": 0.7,
        "tokens_pre": tokens_pre,
        "tokens_post": tokens_post,
        "tokens_out": 40,
        "t_comp_ms": t_comp_ms,
        "t_inf_ms": t_inf_ms,
        "at": "2026-09-13T15:00:00Z",
    }


def _seed_dashboard(store) -> None:
    store.upsert_ragas_scores(
        [
            _row(
                score_id="RG-DASH-I1",
                run_id="run-g01",
                technique_id="identity",
                question=Q_G01,
                query_id="G01",
                faithfulness=0.98,
                relevancy=0.95,
                tokens_pre=2000,
                tokens_post=2000,
                t_comp_ms=2,
                t_inf_ms=2100,
                retrieved=CRET_G01,
                compressed=CRET_G01,
            ),
            _row(
                score_id="RG-DASH-T1",
                run_id="run-g01",
                technique_id="truncate_chars",
                question=Q_G01,
                query_id="G01",
                faithfulness=0.40,
                relevancy=0.38,
                tokens_pre=2000,
                tokens_post=700,
                t_comp_ms=40,
                t_inf_ms=900,
                retrieved=CRET_G01,
                compressed=CCOMP_G01,
            ),
            _row(
                score_id="RG-DASH-I5",
                run_id="run-g05",
                technique_id="identity",
                question=Q_G05,
                query_id="G05",
                faithfulness=1.0,
                relevancy=0.9,
                tokens_pre=3500,
                tokens_post=3500,
                t_comp_ms=3,
                t_inf_ms=2400,
                retrieved="calendario de vacunación y turnos del Hospital Madariaga",
                compressed="calendario de vacunación y turnos del Hospital Madariaga",
            ),
            _row(
                score_id="RG-DASH-T5",
                run_id="run-g05",
                technique_id="truncate_chars",
                question=Q_G05,
                query_id="G05",
                faithfulness=0.95,
                relevancy=0.9,
                tokens_pre=3500,
                tokens_post=800,
                t_comp_ms=55,
                t_inf_ms=700,
                retrieved="calendario de vacunación y turnos del Hospital Madariaga",
                compressed="turnos del Hospital Madariaga",
            ),
        ]
    )

    def _traces(state):
        state.setdefault("participants", [])
        if not any(p.get("id") == "P-DASH" for p in state["participants"]):
            state["participants"].append(
                {
                    "id": "P-DASH",
                    "code": "T-DASH",
                    "status": "complete",
                    "exclude_reason": None,
                    "consent_at": "2026-09-13T12:00:00Z",
                    "protocol_version": "v1.3",
                    "first_name": "Tesista",
                    "last_name": "Dashboard",
                    "email": "dash@test.local",
                    "dni": "30000000",
                    "profile": {"role": "Tesista"},
                    "assigned": None,
                    "created_at": "2026-09-13T12:00:00Z",
                }
            )
        state.setdefault("traces", []).extend(
            [
                {
                    "id": "TR-DASH-1",
                    "session_id": "S-DASH-1",
                    "participant_id": "P-DASH",
                    "query_id": "G01",
                    "query": Q_G01,
                    "method_id": "identity",
                    "likert": {"overall": 5, "utilidad": 5, "completitud": 5},
                    "compare_winner_id": "identity",
                    "compare_choice": "A",
                    "eval_kind": "compare",
                    "at": "2026-09-13T15:01:00Z",
                },
                {
                    "id": "TR-DASH-2",
                    "session_id": "S-DASH-1",
                    "participant_id": "P-DASH",
                    "query_id": "G01",
                    "query": Q_G01,
                    "method_id": "truncate_chars",
                    "likert": {"overall": 1, "utilidad": 1, "completitud": 1},
                    "compare_winner_id": "identity",
                    "compare_choice": "A",
                    "eval_kind": "compare",
                    "at": "2026-09-13T15:02:00Z",
                },
                {
                    "id": "TR-DASH-3",
                    "session_id": "S-DASH-1",
                    "participant_id": "P-DASH",
                    "query_id": "G05",
                    "query": Q_G05,
                    "method_id": "truncate_chars",
                    "likert": {"overall": 1, "utilidad": 1, "completitud": 1},
                    "eval_kind": "likert",
                    "at": "2026-09-13T15:03:00Z",
                },
            ]
        )
        return state

    store.mutate(_traces)


def test_classify_gold_and_keywords():
    g01 = classify(Q_G01, gold_id="G01")
    assert g01["organismo"] == "RENAPER"
    assert g01["complexity"] == "directas"
    assert g01["doc_typology"] == "listas_requisitos"

    g05 = classify(Q_G05, gold_id="G05")
    assert g05["organismo"] == "Hospital Madariaga"
    assert g05["complexity"] == "multicriterio"
    assert g05["doc_typology"] == "fechas_calendarios"

    atm = classify("¿Cuál es el arancel de ATM para el impuesto inmobiliario?")
    assert atm["organismo"] == "ATM"
    assert atm["doc_typology"] == "tablas_aranceles"

    facets = facets_catalog()
    assert "ATM" in facets["organismos"]
    assert "EMSA" in facets["organismos"]
    assert {row["id"] for row in facets["complexities"]} == {
        "directas",
        "temporales",
        "multicriterio",
    }


def test_deleted_spans_marks_pruned_words():
    gone = deleted_spans("alpha beta gamma", "alpha gamma")
    assert gone == ["beta"]


def test_dashboard_empty_schema():
    payload = dashboard()
    assert payload["schema"] == "tesis.research.dashboard.v1"
    assert payload["n_instances"] == 0
    assert payload["view1"]["table"] == []
    assert "kpis" in payload["view1"]
    assert "pipeline_config" in payload["view5"]


def test_dashboard_five_views_and_filters():
    _seed_dashboard(get_store())
    payload = dashboard()
    assert payload["n_instances"] == 4
    techs = {row["technique_id"] for row in payload["view1"]["table"]}
    assert techs == {"identity", "truncate_chars"}
    assert payload["view1"]["kpis"]["mean_cr_pct"] is not None
    assert payload["view1"]["bubbles"]
    assert payload["view1"]["radar"]
    stacked = {row["technique_id"]: row for row in payload["view2"]["stacked"]}
    assert stacked["identity"]["t_inf_s"] > stacked["identity"]["t_comp_s"]
    assert payload["view2"]["hardware"]
    heat = {row["doc_typology"]: row["values"] for row in payload["view4"]["heatmap"]}
    assert heat["listas_requisitos"]["identity"] is not None
    assert heat["fechas_calendarios"]["truncate_chars"] is not None
    likert_view = payload["view_likert"]
    assert likert_view["kpis"]["n_likert"] >= 1
    assert likert_view["techniques"]
    assert sum(item["n"] for item in likert_view["distribution"]) == likert_view["kpis"]["n_likert"]
    assert likert_view["ranking"]
    assert payload["view3"]["divergences"]
    confusion = payload["view3"]["confusion"]
    assert "high_high" in confusion
    assert "high_low" in confusion
    assert confusion["agree"] + confusion["disagree"] == (
        confusion["high_high"]
        + confusion["high_low"]
        + confusion["low_high"]
        + confusion["low_low"]
    )
    assert payload["view5"]["projection"]["monthly_volume"] == 50000
    assert payload["view5"]["pipeline_config"]["schema"] == "elmisio.pipeline_config.v1"

    only_renaper = dashboard(organismo="RENAPER")
    questions = {row["question"] for row in only_renaper["view4"]["queries"]}
    assert Q_G01 in questions
    assert Q_G05 not in questions

    only_multi = dashboard(complexity="multicriterio")
    assert only_multi["n_instances"] == 2

    low_likert = dashboard(likert_max=3)
    assert low_likert["n_instances"] == 2
    high = dashboard(likert_min=4)
    assert high["n_instances"] == 1


def test_side_by_side_and_inspect():
    _seed_dashboard(get_store())
    qh = query_hash(Q_G01)
    cmp = side_by_side(qh, techniques="identity,truncate_chars")
    assert cmp is not None
    assert cmp["question"] == Q_G01
    assert len(cmp["columns"]) == 2
    trunc = next(col for col in cmp["columns"] if col["technique_id"] == "truncate_chars")
    assert trunc["deleted_tokens"]
    card = inspect_instance("RG-DASH-T1")
    assert card is not None
    assert card["technique_id"] == "truncate_chars"
    assert card["organismo"] == "RENAPER"
    assert inspect_instance("no-existe") is None
