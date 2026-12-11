from prototipo.compression.modules.pruning.engine import PruningEngine
from prototipo.compression.technique import EngineTechnique


class PruningTechnique(EngineTechnique):
    """Poda semántica extractiva: split → score oración–query → keep_ratio → orden."""

    method_id = "pruning"
    requires_query = True
    default_params = {
        "keep_ratio": 0.75,
        "scorer": "semantic",
        "backend": "library",
    }
    engine_cls = PruningEngine
