"""LongLLMLingua: coarse (documentos) + fine (tokens). Compone rerank + llmlingua2."""

from prototipo.compression.modules.longllmlingua.engine import LongLLMLinguaEngine
from prototipo.compression.technique import EngineTechnique


class LongLLMLinguaTechnique(EngineTechnique):
    """jiang2024longllmlingua. No encadenar en YAML con llmlingua2 (doble fine)."""

    method_id = "longllmlingua"
    requires_query = True
    default_params = {"target_tokens": 400, "coarse_top_n": 5, "backend": "offline"}
    engine_cls = LongLLMLinguaEngine
    citation = "jiang2024longllmlingua"
