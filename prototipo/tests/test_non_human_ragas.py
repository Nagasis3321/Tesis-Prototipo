"""Análisis no humano (RAGAS): motor + persistencia en lab_ragas_scores."""

from __future__ import annotations

from prototipo.adapters.ragas.observer import RagasObserver
from prototipo.core.context import (
    CandidateSet,
    ChatTurn,
    Chunk,
    LlmResult,
    PipelineContext,
    ReducedContext,
    RepresentationKind,
    UserMessage,
)
from prototipo.core.events import PipelineEvent
from prototipo.core.trials import AutomatedScores, UserFacingResponse, UserFacingTrial
from prototipo.data.ragas_metrics import build_metrics_json, pick_ragas
from prototipo.evaluation.non_human import (
    NonHumanAnalysisService,
    StubRagasEngine,
    aggregate_records,
    analyze_user_facing,
    resolve_engine,
)
from prototipo.evaluation.non_human.contract import STATUS_READY, STATUS_SKIPPED
from prototipo.lab.service import LabService
from prototipo.lab.store import reset_store


def _trial(technique_id: str = "identity", order: int = 0) -> UserFacingTrial:
    return UserFacingTrial(
        technique_id=technique_id,
        order=order,
        user_message="¿Cuándo renuevo el DNI?",
        history=[],
        compressed_context="El DNI se renueva cada 15 años.\n\nPresentar turno online.",
        answer="Debés renovar el DNI cada 15 años con turno online.",
        tokens_in=100,
        tokens_out=20,
        latency_ms=50,
        automated_scores=AutomatedScores.pending(),
        extras={"tokens_received": 200, "tokens_reduced_to": 80, "reduce_ms": 5, "llm_ms": 40},
    )


def test_stub_scores_persist_in_lab_db(tmp_path):
    store = reset_store(tmp_path / "ragas.sqlite")
    service = NonHumanAnalysisService(engine=StubRagasEngine(), persist_jsonl=False)
    response = UserFacingResponse(
        conversation_id=1,
        user_id=1,
        trials=[_trial(), _trial("truncate_chars", 1)],
    )
    updated, records = service.analyze_response(response, run_id="run-db-1")
    assert all(r["ragas"]["status"] == STATUS_READY for r in records)
    saved = store.upsert_ragas_scores(records)
    assert saved == 2
    assert store.counts()["lab_ragas_scores"] == 2
    agg = store.ragas_aggregate()
    assert agg["n_records"] == 2
    by_id = {row["technique_id"]: row for row in agg["techniques"]}
    assert by_id["identity"]["mean_faithfulness"] == 0.8
    assert updated.trials[0].automated_scores.ragas["faithfulness"] == 0.8


def test_skip_engine_registers_skipped_without_fake_scores():
    from prototipo.evaluation.non_human import SkipRagasEngine

    service = NonHumanAnalysisService(
        engine=SkipRagasEngine(reason="test_skip"), persist_jsonl=False
    )
    _, records = service.analyze_response(
        UserFacingResponse(conversation_id=None, user_id=None, trials=[_trial()]),
        run_id="run-skip",
    )
    assert records[0]["ragas"]["status"] == STATUS_SKIPPED
    assert records[0]["ragas"]["faithfulness"] is None


def test_aggregate_only_ready():
    rows = [
        {
            "technique_id": "identity",
            "ragas": {
                "status": "ready",
                "faithfulness": 0.9,
                "answer_relevancy": 0.8,
                "context_precision": 0.7,
            },
        },
        {"technique_id": "identity", "ragas": {"status": "skipped", "faithfulness": None}},
        {
            "technique_id": "truncate_chars",
            "ragas": {
                "status": "ready",
                "faithfulness": 0.5,
                "answer_relevancy": 0.4,
                "context_precision": 0.3,
            },
        },
    ]
    agg = aggregate_records(rows)
    by_id = {r["technique_id"]: r for r in agg}
    assert by_id["identity"]["n_ready"] == 1
    assert by_id["identity"]["mean_faithfulness"] == 0.9
    assert by_id["truncate_chars"]["mean_faithfulness"] == 0.5


def test_build_metrics_json_keeps_ragas_branch():
    payload = build_metrics_json(
        {
            "reduce_ms": 12,
            "tokens_received": 100,
            "tokens_reduced_to": 40,
            "ragas": {
                "status": "ready",
                "faithfulness": 0.7,
                "answer_relevancy": 0.6,
                "context_precision": 0.5,
            },
            "compressed_context": "ctx",
        }
    )
    assert payload is not None
    assert payload["reduce_ms"] == 12
    assert pick_ragas(payload)["faithfulness"] == 0.7
    assert payload["compressed_context"] == "ctx"


def test_build_metrics_json_keeps_conversation_id():
    payload = build_metrics_json(
        {
            "reduce_ms": 4,
            "tokens_received": 50,
            "tokens_reduced_to": 50,
            "conversation_id": 42,
            "compare_label": "B",
        }
    )
    assert payload is not None
    assert payload["conversation_id"] == "42"
    assert payload["compare_label"] == "B"


def test_build_record_keeps_retrieved_context_and_gold():
    from prototipo.evaluation.non_human.persist import build_record

    record = build_record(
        run_id="run-ret",
        technique_id="identity",
        order=0,
        question="¿Cómo tramito el DNI en RENAPER?",
        answer="En RENAPER con turno.",
        compressed_context="ctx",
        retrieved_context=["chunk S4 uno", "chunk S4 dos"],
        gold_answer="GT curada",
        tokens_pre=80,
        tokens_post=80,
        cost_aux_usd=0.0,
    )
    assert record["retrieved_context"] == ["chunk S4 uno", "chunk S4 dos"]
    assert record["gold_answer"] == "GT curada"
    assert record["cr_pct"] == 0.0


def test_analyze_trial_reads_retrieved_context_from_extras():
    from dataclasses import replace

    service = NonHumanAnalysisService(engine=StubRagasEngine(), persist_jsonl=False)
    trial = replace(
        _trial(),
        extras={
            **(_trial().extras or {}),
            "retrieved_context": ["C_ret A", "C_ret B"],
        },
    )
    _, record = service.analyze_trial(trial, run_id="run-extras")
    assert record["retrieved_context"] == ["C_ret A", "C_ret B"]


def test_analyze_user_facing_helper():
    response = UserFacingResponse(conversation_id=2, user_id=2, trials=[_trial()])
    updated, records = analyze_user_facing(
        response, engine=StubRagasEngine(faithfulness=0.55), persist_jsonl=False
    )
    assert updated.trials[0].automated_scores.ragas["faithfulness"] == 0.55
    assert records[0]["schema_version"].startswith("tesis.non_human")


def test_ragas_observer_writes_extras():
    observer = RagasObserver(engine=StubRagasEngine())
    ctx = PipelineContext(method_id="identity")
    ctx.query = UserMessage(
        text="¿Cómo saco turno?", history=[ChatTurn(role="user", content="hola")]
    )
    ctx.reduced = ReducedContext(
        kind=RepresentationKind.TEXT,
        method_id="identity",
        text="Turnos online en la web oficial.",
        tokens_in=10,
        tokens_out=10,
    )
    ctx.llm_result = LlmResult(
        text="Sacá turno en la web oficial.", provider="echo", model="echo", latency_ms=1
    )
    ctx.candidates = CandidateSet(
        chunks=[Chunk(id="c1", text="Turnos online en la web oficial.")]
    )
    observer.on_event(PipelineEvent.RUN_FINISHED, ctx)
    assert ctx.extras["ragas"]["status"] == STATUS_READY
    assert observer.last_scores["faithfulness"] == 0.8
    assert ctx.extras["retrieved_context"] == ["Turnos online en la web oficial."]


def test_lab_service_exposes_ragas_table(tmp_path):
    store = reset_store(tmp_path / "ragas-http.sqlite")
    store.upsert_ragas_scores(
        [
            {
                "score_id": "RG-1",
                "run_id": "run-a",
                "query_hash": "abc",
                "technique_id": "identity",
                "order_index": 0,
                "question": "q",
                "answer": "a",
                "compressed_context": "c",
                "status": "ready",
                "source": "stub_non_human",
                "faithfulness": 0.9,
                "answer_relevancy": 0.8,
                "context_precision": 0.7,
                "at": "2026-09-13T12:00:00Z",
            }
        ]
    )
    payload = LabService(store).non_human_metrics()
    assert payload["table"]["source"] == "lab_ragas_scores"
    assert payload["table"]["n_records"] == 1
    assert payload["table"]["techniques"][0]["mean_faithfulness"] == 0.9


def test_content_judge_differentiates_techniques():
    from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

    engine = ContentJudgeEngine()
    question = "¿Cuál es el horario de RENAPER para renovar el DNI?"
    good_ctx = [
        "RENAPER Posadas atiende de lunes a viernes de 8 a 14 hs para DNI.",
        "Se requiere turno previo online.",
    ]
    bad_ctx = [
        "La EMSA corta el suministro eléctrico los domingos por mantenimiento.",
        "Consultar boleta en la web municipal.",
    ]
    good_answer = "RENAPER atiende de lunes a viernes de 8 a 14 y necesitás turno online."
    bad_answer = "Podés pagar la boleta de luz en la municipalidad los domingos."
    hallucinated = (
        "RENAPER atiende los domingos a las 22 hs y entrega el DNI en 10 minutos sin turno."
    )

    good = engine.score(question=question, answer=good_answer, contexts=good_ctx)
    bad = engine.score(question=question, answer=bad_answer, contexts=bad_ctx)
    hall = engine.score(question=question, answer=hallucinated, contexts=good_ctx)

    assert good["status"] == STATUS_READY
    assert good["source"] == "content_reference_free"
    assert good["faithfulness"] > bad["faithfulness"]
    assert good["answer_relevancy"] > bad["answer_relevancy"]
    assert good["faithfulness"] > hall["faithfulness"]
    assert good["context_precision"] >= bad["context_precision"]


def test_resolve_engine_auto_defaults_to_content_without_live_llm(monkeypatch):
    monkeypatch.delenv("PROTOTIPO_RAGAS_ENGINE", raising=False)
    monkeypatch.setenv("TESIS_DISABLE_LIVE_LLM", "1")
    engine = resolve_engine()
    from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

    assert isinstance(engine, ContentJudgeEngine)


def test_library_engine_falls_back_to_content_on_empty_contexts():
    from prototipo.evaluation.non_human.engine import LibraryRagasEngine

    engine = LibraryRagasEngine(judge_model="test")
    payload = engine.score(
        question="¿Cómo tramito el DNI?",
        answer="Con turno online en RENAPER.",
        contexts=[],
        compressed_context="",
    )
    assert payload["status"] == STATUS_READY
    assert payload["source"] == "content_reference_free"
    assert (payload.get("extras") or {}).get("library_fallback_reason") == "empty_contexts"


def test_ensure_ready_scores_never_leaves_pending(tmp_path, monkeypatch):
    monkeypatch.setenv("TESIS_DISABLE_LIVE_LLM", "1")
    monkeypatch.setenv("PROTOTIPO_RAGAS_ENGINE", "skip")
    from prototipo.evaluation.non_human.contract import pending_ragas
    from prototipo.evaluation.non_human.persist import build_record, new_run_id
    from prototipo.evaluation.non_human.service import NonHumanAnalysisService

    store = reset_store(tmp_path / "ragas_ensure.sqlite")
    lab = LabService(store)
    run_id = new_run_id("TST")
    record = build_record(
        run_id=run_id,
        technique_id="truncate",
        order=0,
        question="¿Cómo tramito el DNI?",
        answer="Sacá turno en RENAPER y llevá DNI anterior.",
        compressed_context="RENAPER exige turno online para DNI.",
        ragas=pending_ragas(reason="test"),
    )
    lab.save_ragas_scores([record], conversation_id=1, question=record["question"])
    service = NonHumanAnalysisService(persist_jsonl=False)
    updated = service.ensure_ready_scores(run_id=run_id)
    assert updated
    rows = store.list_ragas(run_id=run_id)
    assert rows
    assert all(row.get("status") in {"ready", "ready_fallback"} for row in rows)
    assert rows[0].get("faithfulness") is not None

