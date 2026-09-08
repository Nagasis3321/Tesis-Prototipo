"""EXIT: keep/drop de oraciones mirando una ventana de vecinas, no la frase aislada."""

from prototipo.compression.modules.exit.engine import ExitEngine
from prototipo.compression.technique import EngineTechnique


class ExitTechnique(EngineTechnique):
    """hwang2025exit. `window=1` cubre cláusulas anafóricas (“salvo que…”)."""

    method_id = "exit"
    requires_query = True
    default_params = {"keep_ratio": 0.5, "window": 1}
    engine_cls = ExitEngine
