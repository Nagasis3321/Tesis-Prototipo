"""Baseline de producto: tijera ciega a `max_chars` sobre el concatenado."""

from prototipo.compression.modules.truncate.engine import TruncateEngine
from prototipo.compression.technique import EngineTechnique


class TruncateTechnique(EngineTechnique):
    """Recorre chunks en orden, corta caracteres, no mira la query."""

    method_id = "truncate_chars"
    requires_query = False
    default_params = {"max_chars": 1200}
    engine_cls = TruncateEngine
