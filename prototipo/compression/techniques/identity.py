"""Control C0: no comprime. Contrafactual del compare (Jha / PCToolkit).

Fachada del catálogo (`methods.yaml` → id `identity`). El decorator y el
pipeline llaman `compress(chunks, params, query)`; el motor habla
`TechniqueInput` → `TechniqueOutput` (cero transformación).
"""

from prototipo.compression.modules.identity.engine import IdentityEngine
from prototipo.compression.technique import EngineTechnique


class IdentityTechnique(EngineTechnique):
    """Null Object de S5. Query-agnostic; tokens_in == tokens_out; ratio 1.0."""

    method_id = "identity"
    requires_query = False
    default_params: dict = {}
    engine_cls = IdentityEngine
