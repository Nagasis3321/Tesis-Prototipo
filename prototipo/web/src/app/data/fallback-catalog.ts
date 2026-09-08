import { CatalogResponse } from "../api.types";

/** Catálogo local si la API no está. Los ids coinciden con methods.yaml y sequences/. */
export const FALLBACK_CATALOG: CatalogResponse = {
  api_version: "v1",
  max_parallel: 3,
  eval_types: [
    {
      id: "likert",
      title: "Likert (humano)",
      summary: "Valorás una respuesta del 1 al 5, sin ver el nombre de la técnica.",
    },
    {
      id: "compare",
      title: "Comparación ciega",
      summary: "La misma pregunta, hasta 3 técnicas distintas. Elegís A, B o C.",
    },
  ],
  techniques: [
    { id: "identity", kind: "technique", label: "identity", description: "Control C0. No modifica el contexto." },
    { id: "truncate_chars", kind: "technique", label: "truncate_chars", description: "Truncado por caracteres." },
    { id: "rerank", kind: "technique", label: "rerank", description: "Reordena documentos según la pregunta." },
    { id: "pruning", kind: "technique", label: "pruning", description: "Poda de oraciones query-aware." },
    { id: "cpc", kind: "technique", label: "cpc", description: "Poda por coseno BoW (CPC)." },
    { id: "exit", kind: "technique", label: "exit", description: "Keep/drop con ventana de vecinas." },
    { id: "recomp", kind: "technique", label: "recomp", description: "Extractivo query-aware (oraciones)." },
    { id: "summarization", kind: "technique", label: "summarization", description: "Alias de recomp." },
    { id: "llmlingua2", kind: "technique", label: "llmlingua2", description: "Poda de tokens del prompt." },
    { id: "longllmlingua", kind: "technique", label: "longllmlingua", description: "Coarse-to-fine: rerank + poda." },
    { id: "compact", kind: "technique", label: "compact", description: "Drop iterativo de oraciones." },
  ],
  sequences: [
    { id: "rerank_then_truncate", kind: "sequence", label: "rerank_then_truncate", description: "Rerank → truncate", steps: ["rerank", "truncate_chars"] },
    { id: "rerank_then_llmlingua2", kind: "sequence", label: "rerank_then_llmlingua2", description: "Rerank → LLMLingua-2", steps: ["rerank", "llmlingua2"] },
    { id: "rerank_then_pruning", kind: "sequence", label: "rerank_then_pruning", description: "Rerank → pruning", steps: ["rerank", "pruning"] },
    { id: "rerank_then_summarization", kind: "sequence", label: "rerank_then_summarization", description: "Rerank → summarization", steps: ["rerank", "summarization"] },
    { id: "pruning_then_truncate", kind: "sequence", label: "pruning_then_truncate", description: "Pruning → truncate", steps: ["pruning", "truncate_chars"] },
    { id: "llmlingua2_then_truncate", kind: "sequence", label: "llmlingua2_then_truncate", description: "LLMLingua-2 → truncate", steps: ["llmlingua2", "truncate_chars"] },
    { id: "summarization_then_truncate", kind: "sequence", label: "summarization_then_truncate", description: "Summarization → truncate", steps: ["summarization", "truncate_chars"] },
    { id: "rerank3_then_truncate", kind: "sequence", label: "rerank3_then_truncate", description: "Rerank top-3 → truncate", steps: ["rerank", "truncate_chars"] },
    { id: "rerank_pruning_truncate", kind: "sequence", label: "rerank_pruning_truncate", description: "Rerank → pruning → truncate", steps: ["rerank", "pruning", "truncate_chars"] },
    { id: "rerank_llmlingua2_truncate", kind: "sequence", label: "rerank_llmlingua2_truncate", description: "Rerank → LLMLingua-2 → truncate", steps: ["rerank", "llmlingua2", "truncate_chars"] },
    { id: "rerank_summarization_truncate", kind: "sequence", label: "rerank_summarization_truncate", description: "Rerank → summarization → truncate", steps: ["rerank", "summarization", "truncate_chars"] },
    { id: "pruning_then_llmlingua2", kind: "sequence", label: "pruning_then_llmlingua2", description: "Pruning → LLMLingua-2", steps: ["pruning", "llmlingua2"] },
    { id: "rerank_then_pruning_mild", kind: "sequence", label: "rerank_then_pruning_mild", description: "Rerank → pruning suave", steps: ["rerank", "pruning"] },
    { id: "rerank_then_llmlingua2_tight", kind: "sequence", label: "rerank_then_llmlingua2_tight", description: "Rerank → LLMLingua-2 apretado", steps: ["rerank", "llmlingua2"] },
    { id: "pruning_then_summarization", kind: "sequence", label: "pruning_then_summarization", description: "Pruning → summarization", steps: ["pruning", "summarization"] },
    { id: "rerank3_llmlingua2_truncate", kind: "sequence", label: "rerank3_llmlingua2_truncate", description: "Rerank top-3 → LLMLingua-2 → truncate", steps: ["rerank", "llmlingua2", "truncate_chars"] },
  ],
};
