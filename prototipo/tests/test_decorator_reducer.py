"""Contrato: un reducer nuevo no exige tocar PromptBuilder ni LlmClient."""

from prototipo.core.context import CandidateSet, Chunk, Query, RetrievalRoute
from prototipo.core.identity import IdentityPromptBuilder, EchoLlmClient
from prototipo.core.pipeline import Pipeline
from prototipo.core.strategies.truncate import TruncateCharsReducer


class ListRetriever:
    def retrieve(self, query: Query, k: int) -> CandidateSet:
        long_text = "palabra " * 200
        return CandidateSet(
            chunks=[Chunk(id="1", text=long_text)],
            route=RetrievalRoute.ONCE,
        )


def test_truncate_reducer_does_not_require_orchestrator_changes():
    pipeline = Pipeline(
        method_id="truncate_chars",
        retriever=ListRetriever(),
        reducer=TruncateCharsReducer(max_chars=40),
        prompt_builder=IdentityPromptBuilder(),
        llm=EchoLlmClient(),
        budget=40,
    )
    record = pipeline.run("pregunta de prueba")
    assert record.method_id == "truncate_chars"
    assert record.metrics.tokens_post_reduce is not None
    assert record.metrics.tokens_pre_reduce is not None
    assert record.metrics.tokens_post_reduce <= record.metrics.tokens_pre_reduce
    assert record.metrics.compression_ratio is not None
    assert record.metrics.compression_ratio <= 1.0
