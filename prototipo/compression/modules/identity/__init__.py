from prototipo.compression.modules.identity.engine import IdentityEngine
from prototipo.compression.technique import EngineTechnique


class IdentityTechnique(EngineTechnique):
    method_id = "identity"
    requires_query = False
    default_params: dict = {}
    engine_cls = IdentityEngine
