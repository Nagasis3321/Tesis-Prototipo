"""Pipeline Identity: S1–S6 corren sin ElMisio ni bibliotecas de compresión."""

from prototipo.core.context import CandidateSet, Chunk, Query, RetrievalRoute
from prototipo.core.events import PipelineEvent
from prototipo.core.identity import IdentityReducer
from prototipo.core.pipeline import Pipeline
from prototipo.patterns.observers import RecordingObserver


class ListRetriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks

    def retrieve(self, query: Query, k: int) -> CandidateSet:
        return CandidateSet(chunks=self.chunks[:k], route=RetrievalRoute.ONCE)


def test_identity_pipeline_returns_method_id_and_answer():
    chunks = [
        Chunk(id="a", text="Horarios del registro civil de Posadas."),
        Chunk(id="b", text="Requisitos para el DNI."),
    ]
    recorder = RecordingObserver()
    pipeline = Pipeline(
        method_id="identity",
        retriever=ListRetriever(chunks),
        reducer=IdentityReducer(),
    )
    pipeline.subscribe(recorder)
    record = pipeline.run("¿Cuál es el horario?", user_id=1)

    assert record.method_id == "identity"
    assert "horario" in record.answer.lower() or "echo" in record.answer.lower()
    assert record.metrics.compression_ratio == 1.0
    assert PipelineEvent.QUERY_NORMALIZED in recorder.events
    assert PipelineEvent.CONTEXT_REDUCED in recorder.events
    assert PipelineEvent.LLM_COMPLETED in recorder.events
    assert PipelineEvent.RUN_FINISHED in recorder.events


def test_http_shape():
    pipeline = Pipeline(method_id="identity")
    payload = pipeline.run("hola").to_http()
    assert set(payload) >= {"answer", "method_id", "metrics"}
    assert payload["method_id"] == "identity"
