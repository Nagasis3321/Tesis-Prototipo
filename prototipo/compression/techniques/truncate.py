"""Baseline de producto: tijera ciega a `max_chars` sobre el concatenado."""

from prototipo.compression.modules.truncate.engine import TruncateEngine
from prototipo.compression.technique import EngineTechnique


class TruncateTechnique(EngineTechnique):
    """Recorre chunks en orden, corta caracteres, no mira la query.

    Puerto público S5: MethodCatalog → compress(chunks, params, query).
    Motor: TruncateEngine (modules/truncate). Id catálogo: truncate_chars.
    """

    method_id = "truncate_chars"
    requires_query = False
    default_params = {"max_chars": 1200, "cut": "char"}
    engine_cls = TruncateEngine
