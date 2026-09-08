from prototipo.compression.modules.recomp.engine import RecompEngine
from prototipo.compression.technique import EngineTechnique


class RecompTechnique(EngineTechnique):
    """RECOMP extractivo: oraciones útiles hasta `max_tokens`; selective augmentation."""

    method_id = "recomp"
    requires_query = True
    default_params = {"max_tokens": 256}
    engine_cls = RecompEngine
