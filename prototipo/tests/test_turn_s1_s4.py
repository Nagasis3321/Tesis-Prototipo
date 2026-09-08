"""S1–S4 del núcleo Identity: no ElMisio, no FAISS, no Groq."""

from prototipo.core.context import CandidateSet, Chunk, RetrievalRoute
from prototipo.core.events import PipelineEvent
from prototipo.core.identity import IdentityConversationSource
from prototipo.core.pipeline import Pipeline
from prototipo.core.turn import ContextTurnManager
from prototipo.patterns.observers import RecordingObserver


class ListRetriever:
    def retrieve(self, query, k: int) -> CandidateSet:
        return CandidateSet(
            chunks=[
                Chunk(id="a", text="Horarios del registro civil.", metadata={"category": "RENAPER"}),
                Chunk(id="b", text="Boleto estudiantil.", metadata={"category": "boleto"}),
            ][:k],
            route=RetrievalRoute.ONCE,
        )


def test_run_until_s4_returns_message_history_and_docs():
    manager = ContextTurnManager(retriever=ListRetriever(), retrieve_k=7)
    result = manager.run_until_s4(
        {
            "question": "  ¿horario RENAPER?  ",
            "conversation_id": "4",
            "history": [
                {"role": "user", "content": "Hola"},
                {"role": "assistant", "content": "En qué puedo ayudar"},
            ],
        }
    )
    assert result.user_message.text == "¿horario RENAPER?"
    assert result.user_message.conversation_id == 4
    assert [turn.content for turn in result.conversation] == [
        "Hola",
        "En qué puedo ayudar",
    ]
    assert [chunk.id for chunk in result.candidates.chunks] == ["a", "b"]
    assert result.kb_fingerprint is None


def test_conversation_source_fills_history_on_pipeline():
    inbound = {
        "question": "seguí",
        "history": [
            {"role": "user", "content": "turno"},
            {"role": "assistant", "content": "ok"},
        ],
    }
    pipeline = Pipeline(
        retriever=ListRetriever(),
        conversation_source=IdentityConversationSource(),
    )
    result = pipeline.run_until_s4(inbound)
    assert [turn.content for turn in result.conversation] == ["turno", "ok"]
    assert result.user_message.history[0].content == "turno"


def test_run_until_s4_does_not_call_llm():
    recorder = RecordingObserver()
    pipeline = Pipeline(retriever=ListRetriever())
    pipeline.subscribe(recorder)
    pipeline.run_until_s4("¿horario?")
    assert PipelineEvent.QUERY_NORMALIZED in recorder.events
    assert PipelineEvent.CONVERSATION_LOADED in recorder.events
    assert PipelineEvent.DOCUMENTS_RETRIEVED in recorder.events
    assert PipelineEvent.LLM_COMPLETED not in recorder.events
    assert PipelineEvent.CONTEXT_REDUCED not in recorder.events
