const LABELS: Record<string, string> = {
  identity: "Sin reducción (control)",
  truncate_chars: "Truncado",
  rerank: "Reordenamiento",
  pruning: "Poda de oraciones",
  cpc: "Poda CPC",
  exit: "EXIT",
  recomp: "RECOMP extractivo",
  summarization: "Resumen extractivo",
  llmlingua2: "LLMLingua-2",
  longllmlingua: "LongLLMLingua",
  compact: "Compact",
  rerank_then_truncate: "Rerank + truncado",
  rerank_then_llmlingua2: "Rerank + LLMLingua-2",
  rerank_then_pruning: "Rerank + poda",
  rerank_then_summarization: "Rerank + resumen",
  pruning_then_truncate: "Poda + truncado",
  llmlingua2_then_truncate: "LLMLingua-2 + truncado",
  summarization_then_truncate: "Resumen + truncado",
  rerank3_then_truncate: "Rerank top-3 + truncado",
  rerank_pruning_truncate: "Rerank + poda + truncado",
  rerank_llmlingua2_truncate: "Rerank + LLMLingua-2 + truncado",
  rerank_summarization_truncate: "Rerank + resumen + truncado",
  pruning_then_llmlingua2: "Poda + LLMLingua-2",
  rerank_then_pruning_mild: "Rerank + poda suave",
  rerank_then_llmlingua2_tight: "Rerank + LLMLingua-2 apretado",
  pruning_then_summarization: "Poda + resumen",
  rerank3_llmlingua2_truncate: "Rerank top-3 + LLMLingua-2 + truncado",
};

export function methodLabel(id: string | null | undefined): string {
  const key = (id || "").trim();
  if (!key) {
    return "Técnica no revelada";
  }
  return LABELS[key] ?? key.replaceAll("_", " ");
}
