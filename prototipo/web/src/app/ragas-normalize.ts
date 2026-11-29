import { RagasScores } from "./api.types";

function asScore(value: unknown): number | null {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return null;
  }
  return value;
}

/** Unifica snake_case del API y camelCase de deepCamel en el contrato del front. */
export function normalizeRagas(raw: unknown): RagasScores | null {
  if (!raw || typeof raw !== "object") {
    return null;
  }
  const row = raw as Record<string, unknown>;
  return {
    status: typeof row.status === "string" ? row.status : undefined,
    source: typeof row.source === "string" ? row.source : undefined,
    faithfulness: asScore(row.faithfulness),
    answer_relevancy: asScore(row.answer_relevancy ?? row.answerRelevancy),
    context_precision: asScore(row.context_precision ?? row.contextPrecision),
    reason: typeof row.reason === "string" ? row.reason : undefined,
    judge_model:
      (row.judge_model as string | null | undefined) ??
      (row.judgeModel as string | null | undefined) ??
      null,
  };
}

/** ready = juez LLM; ready_fallback = ContentJudge (terminal, filtrable). */
export function isRagasTerminal(status: string | undefined | null): boolean {
  return status === "ready" || status === "ready_fallback";
}

export function ragasMetric(
  ragas: RagasScores | null | undefined,
  key: "faithfulness" | "answer_relevancy" | "context_precision",
): number | null {
  const normalized = normalizeRagas(ragas);
  if (!normalized || !isRagasTerminal(normalized.status)) {
    return null;
  }
  return asScore(normalized[key]);
}
