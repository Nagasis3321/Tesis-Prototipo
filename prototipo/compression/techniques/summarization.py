"""Técnica de catálogo `summarization`: condensación abstractiva query-aware.

No es alias de RECOMP. El extractivo permanece en `recomp` / `RecompEngine`.
Motor: `modules/summarization` (BART/DistilBART en library; proxy offline CI).
"""

from prototipo.compression.modules.summarization.engine import SummarizationEngine
from prototipo.compression.technique import EngineTechnique


class SummarizationTechnique(EngineTechnique):
    """Resumen query-aware ≤ `max_tokens`. Default tesis: backend=library (abstractivo)."""

    method_id = "summarization"
    requires_query = True
    default_params = {"max_tokens": 256, "backend": "library"}
    engine_cls = SummarizationEngine
