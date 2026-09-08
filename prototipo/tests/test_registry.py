from prototipo.core.registry import get_default_registry
from prototipo.patterns.decorators import RerankingRetriever
from prototipo.core.identity import IdentityReranker, IdentityRetriever


def test_registry_builds_truncate_pipeline():
    registry = get_default_registry()
    pipeline = registry.build_pipeline(
        {
            "method_id": "truncate_chars",
            "reducer": "truncate_chars",
            "reducer_params": {"max_chars": 50},
            "observers": ["recording"],
        }
    )
    record = pipeline.run("consulta")
    assert record.method_id == "truncate_chars"
    assert record.to_http()["method_id"] == "truncate_chars"


def test_registry_registers_claude_without_calling_api():
    registry = get_default_registry()
    assert "echo" in registry.known("llm")
    assert "claude" in registry.known("llm")
    assert "extractive" in registry.known("llm")


def test_rerank_decorator_wraps_retriever():
    wrapped = RerankingRetriever(IdentityRetriever(), IdentityReranker(), top_n=3)
    from prototipo.core.context import Query

    result = wrapped.retrieve(Query(text="q"), k=10)
    assert result.chunks == []
