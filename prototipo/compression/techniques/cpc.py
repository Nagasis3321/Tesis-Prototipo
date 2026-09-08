"""CPC: ranking oración–query por similitud (coseno BoW), no por cobertura de términos."""

from prototipo.compression.modules.cpc.engine import CpcEngine
from prototipo.compression.technique import EngineTechnique


class CpcTechnique(EngineTechnique):
    """liskavets2024cpc. Distinto de pruning (`overlap_lexical`)."""

    method_id = "cpc"
    requires_query = True
    default_params = {"keep_ratio": 0.5}
    engine_cls = CpcEngine
    citation = "liskavets2024cpc"
