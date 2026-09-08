from prototipo.core.context import (
    CandidateSet,
    Query,
    ReducedContext,
    RepresentationKind,
)
from prototipo.core.exceptions import UnsupportedRepresentationError
from prototipo.core.pipeline import Pipeline
from prototipo.core.ports import TokenCounter
import pytest


class EmbeddingReducer:
    method_id = "xrag_stub"
    requires_query = False

    def reduce(
        self,
        candidates: CandidateSet,
        query: Query | None,
        budget: int | None,
        token_counter: TokenCounter,
    ) -> ReducedContext:
        return ReducedContext(
            kind=RepresentationKind.EMBEDDINGS,
            embeddings=[0.1, 0.2],
            method_id=self.method_id,
        )


def test_embeddings_rejected_by_api_client():
    with pytest.raises(UnsupportedRepresentationError):
        Pipeline(method_id="xrag_stub", reducer=EmbeddingReducer()).run("consulta")
