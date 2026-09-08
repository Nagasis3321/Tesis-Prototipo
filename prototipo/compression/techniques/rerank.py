"""Re-ranking de documentos: score → reordenar → `top_n`. Texto interno intacto."""

from prototipo.compression.modules.rerank.engine import RerankEngine
from prototipo.compression.technique import EngineTechnique


class RerankTechnique(EngineTechnique):
    """Unidad chunk. Offline = overlap léxico, no cross-encoder BERT."""

    method_id = "rerank"
    requires_query = True
    default_params = {"top_n": 7}
    engine_cls = RerankEngine
