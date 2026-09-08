"""Alias de catálogo `summarization` = mismo RECOMP extractivo, no BART."""

from prototipo.compression.techniques.recomp import RecompTechnique


class SummarizationTechnique(RecompTechnique):
    """Mismo motor que `recomp`. El id cambia; el texto de salida no."""

    method_id = "summarization"
    requires_query = True
    default_params = {"max_tokens": 256}
