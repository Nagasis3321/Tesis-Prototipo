"""Control C0: no comprime. Contrafactual del compare (Jha / PCToolkit)."""

from prototipo.compression.modules.identity.engine import IdentityEngine
from prototipo.compression.technique import EngineTechnique


class IdentityTechnique(EngineTechnique):
    """Null Object de S5. Query-agnostic; tokens_in == tokens_out."""

    method_id = "identity"
    requires_query = False
    default_params: dict = {}
    engine_cls = IdentityEngine
