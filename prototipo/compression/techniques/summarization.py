"""Técnica de catálogo `summarization`: condensación query-aware.

C3 ElMisio: default **extractivo** (`backend=offline`). El abstractivo
DistilBART queda opcional (`backend=library`) y no es el brazo de campaña.
RECOMP extractivo multi-chunk permanece en `recomp` / `RecompEngine`.
Motor: `modules/summarization`.
"""

from prototipo.compression.modules.summarization.engine import SummarizationEngine
from prototipo.compression.technique import EngineTechnique


class SummarizationTechnique(EngineTechnique):
    """Resumen query-aware ≤ `max_tokens`. Default C3: extractivo offline."""

    method_id = "summarization"
    requires_query = True
    default_params = {
        "max_tokens": 256,
        "backend": "offline",
        "scorer": "tramite",
        "prefer_facts": True,
    }
    engine_cls = SummarizationEngine
