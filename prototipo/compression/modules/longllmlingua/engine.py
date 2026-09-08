"""jiang2024longllmlingua: coarse-to-fine question-aware, por composición.

Proceso técnico del paper (ACL 2024):
  Prompt_out = Compress_Q( Reorder(Docs), q ; B )

  1. Coarse — seleccionar y reordenar documentos (anti lost-in-the-middle).
  2. Fine  — podar tokens del texto que quedó, alineados a la pregunta.

Proceso técnico de este motor (mismos puertos, sin copiar algoritmos):
  1. Coarse: `RerankEngine.apply` con `top_n = coarse_top_n`.
  2. Fine:   `LLMLingua2Engine.apply` con `target_tokens` y `backend`.

No edita rerank ni llmlingua2. No es LongRAG (aquel agranda el retrieve).
No encadenar en YAML `longllmlingua` + `llmlingua2`: el fine ya es esa poda.
"""

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_PROMPT,
    UNIT_TOKEN,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.modules.llmlingua2.engine import LLMLingua2Engine
from prototipo.compression.modules.rerank.engine import RerankEngine
from prototipo.compression.offline.text import count_tokens, joined_text


class LongLLMLinguaEngine:
    """ACL 2024: primero documentos (`coarse_top_n`), luego tokens (`target_tokens`)."""

    method_id = "longllmlingua"
    family = FAMILY_PROMPT
    unit = UNIT_TOKEN
    extractive = True
    citation = "jiang2024longllmlingua"

    def __init__(self) -> None:
        self.coarse = RerankEngine()
        self.fine = LLMLingua2Engine()

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        target = max(1, inp.param_int("target_tokens", 400))
        n_chunks = len(inp.chunks)
        default_coarse = max(1, min(n_chunks, 5)) if n_chunks else 1
        coarse_n = max(1, inp.param_int("coarse_top_n", default_coarse))
        backend = inp.param_str("backend", BACKEND_OFFLINE).lower()

        # 1. Coarse: unidad chunk. Descarta PDFs irrelevantes y acerca evidencia
        #    a los extremos del prompt (liu2024lost).
        reranked = self.coarse.apply(
            TechniqueInput.from_call(
                "rerank",
                list(inp.chunks),
                {"top_n": coarse_n},
                inp.query,
            )
        )
        # 2. Fine: unidad token sobre lo que sobrevivió. Familia prompt.
        fine = self.fine.apply(
            TechniqueInput.from_call(
                inp.method_id,
                list(reranked.chunks),
                {"target_tokens": target, "backend": backend},
                inp.query,
            )
        )
        selected_ids = [chunk.id for chunk in reranked.chunks]
        warnings = [
            "longllmlingua: coarse-to-fine (selección de documentos + poda de tokens)",
            *reranked.warnings,
            *fine.warnings,
        ]
        out = TechniqueOutput(
            chunks=list(fine.chunks),
            warnings=warnings,
            extras={
                "tokens_in": count_tokens(inp.origin_text),
                "target_tokens": target,
                "coarse_top_n": coarse_n,
                "coarse_selected_ids": selected_ids,
                "tokens_after_coarse": count_tokens(joined_text(reranked.chunks)),
                "citation": self.citation,
            },
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=backend if backend in {BACKEND_OFFLINE, BACKEND_LIBRARY} else BACKEND_OFFLINE,
        )
