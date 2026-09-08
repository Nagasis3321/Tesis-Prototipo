"""Fachada CompAct (yoon2024compact). El motor vive en modules/compact."""

from prototipo.compression.modules.compact.engine import CompactEngine
from prototipo.compression.technique import EngineTechnique


class CompactTechnique(EngineTechnique):
    """CompAct iterativo: mientras tokens > presupuesto, drop de la oración más débil."""

    method_id = "compact"
    requires_query = True
    default_params = {
        "local_lm": "HuggingFaceTB/SmolLM2-360M-Instruct",
        "max_tokens": 400,
        "backend": "offline",
    }
    engine_cls = CompactEngine
