"""LLMLingua-2: keep/drop token-level. Default `backend=auto` → library si hay llmlingua."""

from prototipo.compression.modules.llmlingua2.engine import LLMLingua2Engine
from prototipo.compression.technique import EngineTechnique


class LLMLingua2Technique(EngineTechnique):
    """Unidad token, familia prompt. `backend=library` usa PromptCompressor(use_llmlingua2=True)."""

    method_id = "llmlingua2"
    requires_query = True
    default_params = {
        "target_tokens": 550,
        "backend": "auto",
        "task_agnostic": True,
    }
    engine_cls = LLMLingua2Engine
