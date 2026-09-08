"""Los tres módulos juntos: S1 → secuencia/decorator → S6."""

from pathlib import Path

import pytest

from prototipo.compression.sequence import CompressionSequence, load_sequence
from prototipo.core.context import (
    CandidateSet,
    Chunk,
    IncomingUserPayload,
    ReducedContext,
    RepresentationKind,
    RetrievalRoute,
)
from prototipo.core.exceptions import SequenceNameMismatchError
from prototipo.core.identity import ApproxTokenCounter, IdentityPromptBuilder
from prototipo.core.pipeline import Pipeline
from prototipo.core.registry import get_default_registry
from prototipo.http.api import config_for_method, run_experiment
from prototipo.core.context import ExperimentRunRequest


pytest.importorskip("yaml")


class ListRetriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks

    def retrieve(self, query, k: int) -> CandidateSet:
        return CandidateSet(chunks=self.chunks[:k], route=RetrievalRoute.ONCE)


CHUNKS = [
    Chunk(id="a", text="Horarios del registro civil."),
    Chunk(id="b", text="Requisitos para el DNI."),
]


def test_pipeline_runs_named_sequence_from_s1_payload():
    registry = get_default_registry()
    pipeline = registry.build_pipeline(
        {
            "method_id": "rerank_then_truncate",
            "compression_sequence": "rerank_then_truncate",
            "observers": ["recording"],
        }
    )
    pipeline.retriever = ListRetriever(CHUNKS)
    record = pipeline.run(
        {
            "question": "¿horario?",
            "history": [
                {"role": "user", "content": "Hola"},
                {"role": "assistant", "content": "En qué puedo ayudar"},
            ],
            "conversation_id": "4",
            "user_id": "9",
        }
    )
    assert record.method_id == "rerank_then_truncate"
    assert record.conversation_id == 4
    assert "horario" in record.answer.lower() or "echo" in record.answer.lower()
    assert record.metrics.tokens_pre_reduce is not None
    assert record.metrics.tokens_post_reduce is not None


def test_same_user_message_packs_with_sequence_and_identity_contexts():
    inbound = IncomingUserPayload.from_mapping(
        {
            "payload": {"question": "¿Cuál es el horario?", "conversation_id": None},
            "conversation_id": "12",
            "history": [{"role": "user", "content": "Hola"}],
        }
    )
    from prototipo.core.identity import IdentityQuerySource

    user = IdentityQuerySource().load(inbound)
    assert user.conversation_id == 12
    assert user.text == "¿Cuál es el horario?"

    seq_pipeline = get_default_registry().build_pipeline(
        {"method_id": "seq", "compression_sequence": "rerank_then_truncate"}
    )
    seq_pipeline.retriever = ListRetriever(CHUNKS)
    identity = Pipeline(method_id="identity", retriever=ListRetriever(CHUNKS))

    packed_seq = IdentityPromptBuilder().build(
        user,
        ReducedContext(
            kind=RepresentationKind.CHUNKS,
            chunks=CHUNKS,
            text=CHUNKS[0].text,
            method_id="rerank_then_truncate",
        ),
        "Sos un asistente.",
        "rerank_then_truncate",
        ApproxTokenCounter(),
    )
    packed_id = IdentityPromptBuilder().build(
        user,
        identity.reducer.reduce(
            CandidateSet(chunks=CHUNKS), user, None, ApproxTokenCounter()
        ),
        "Sos un asistente.",
        "identity",
        ApproxTokenCounter(),
    )
    users_seq = [m.content for m in packed_seq.messages if m.role == "user"]
    users_id = [m.content for m in packed_id.messages if m.role == "user"]
    assert users_seq == users_id == ["Hola", "¿Cuál es el horario?"]
    assert seq_pipeline.reducer.method_id == "rerank_then_truncate"


def test_http_resolves_named_sequence():
    cfg = config_for_method("rerank_then_truncate")
    assert cfg["compression_sequence"] == "rerank_then_truncate"
    payload = run_experiment(
        ExperimentRunRequest(question="¿horario?", method_id="rerank_then_truncate")
    )
    assert payload["method_id"] == "rerank_then_truncate"


def test_sequence_name_must_match_filename(tmp_path: Path):
    path = tmp_path / "foo.yaml"
    path.write_text(
        "name: bar\nsteps:\n  - method: identity\n    params: {}\n",
        encoding="utf-8",
    )
    with pytest.raises(SequenceNameMismatchError):
        load_sequence(path)


def test_sequence_rejects_empty_steps():
    with pytest.raises(ValueError, match="no tiene steps"):
        CompressionSequence.from_mapping({"name": "vacia", "steps": []})
