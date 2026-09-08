"""LLMLingua-2: keep/drop a nivel token. Offline = ranking léxico, no XLM-R destilado."""

from prototipo.compression.modules.llmlingua2.engine import LLMLingua2Engine
from prototipo.compression.technique import EngineTechnique


class LLMLingua2Technique(EngineTechnique):
    """Unidad token, familia prompt. `backend=library` usa PromptCompressor."""

    method_id = "llmlingua2"
    requires_query = True
    default_params = {"target_tokens": 400, "backend": "offline"}
    engine_cls = LLMLingua2Engine
