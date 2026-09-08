from prototipo.compression.modules.pruning.engine import PruningEngine
from prototipo.compression.technique import EngineTechnique


class PruningTechnique(EngineTechnique):
    """Selective Context / overlap: split → score oración → keep_ratio → orden original."""

    method_id = "pruning"
    requires_query = True
    default_params = {"keep_ratio": 0.5}
    engine_cls = PruningEngine
