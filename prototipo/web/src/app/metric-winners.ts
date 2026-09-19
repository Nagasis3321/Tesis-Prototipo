import { SessionOffered } from "./participant-session.store";
import { normalizeRagas } from "./ragas-normalize";

export type MetricGoal = "min" | "max";

export type AspectKey =
  | "compressionPct"
  | "tokensReducedTo"
  | "tokensCut"
  | "reduceMs"
  | "llmMs"
  | "latencyMs"
  | "tokensIn"
  | "ragas"
  | "costClaudeUsd"
  | "costGroqUsd";

export type AspectWinners = Record<AspectKey, boolean>;

const ASPECT_GOALS: Record<AspectKey, MetricGoal> = {
  compressionPct: "max",
  tokensReducedTo: "min",
  tokensCut: "max",
  reduceMs: "min",
  llmMs: "min",
  latencyMs: "min",
  tokensIn: "min",
  ragas: "max",
  costClaudeUsd: "min",
  costGroqUsd: "min",
};

const EMPTY: AspectWinners = {
  compressionPct: false,
  tokensReducedTo: false,
  tokensCut: false,
  reduceMs: false,
  llmMs: false,
  latencyMs: false,
  tokensIn: false,
  ragas: false,
  costClaudeUsd: false,
  costGroqUsd: false,
};

/** Marca los mejores valores de un conjunto. Si hay empate total, no marca ninguno. */
export function winnerFlags(
  values: Array<number | null | undefined>,
  goal: MetricGoal,
  epsilon = 1e-9,
): boolean[] {
  const flags = values.map(() => false);
  const valid: { i: number; v: number }[] = [];
  for (let i = 0; i < values.length; i += 1) {
    const raw = values[i];
    if (raw == null || Number.isNaN(Number(raw))) {
      continue;
    }
    valid.push({ i, v: Number(raw) });
  }
  if (valid.length < 2) {
    return flags;
  }
  const best =
    goal === "min" ? Math.min(...valid.map((x) => x.v)) : Math.max(...valid.map((x) => x.v));
  const hits = valid.filter((x) => Math.abs(x.v - best) <= epsilon);
  if (hits.length === valid.length) {
    return flags;
  }
  for (const hit of hits) {
    flags[hit.i] = true;
  }
  return flags;
}

export function compressionPctOf(opt: SessionOffered): number | null {
  const pre = opt.tokensReceived;
  const post = opt.tokensReducedTo;
  if (pre != null && pre > 0 && post != null && !Number.isNaN(pre) && !Number.isNaN(post)) {
    return (1 - post / pre) * 100;
  }
  if (opt.compressionRatio != null && !Number.isNaN(opt.compressionRatio)) {
    return (1 - opt.compressionRatio) * 100;
  }
  return null;
}

export function ragasMeanOf(opt: SessionOffered): number | null {
  const ragas = normalizeRagas(opt.ragas);
  if (!ragas || ragas.status !== "ready") {
    return null;
  }
  const parts = [ragas.faithfulness, ragas.answer_relevancy, ragas.context_precision].filter(
    (value): value is number => value != null && !Number.isNaN(value),
  );
  if (!parts.length) {
    return null;
  }
  return parts.reduce((sum, value) => sum + value, 0) / parts.length;
}

export function winnersForOptions(options: SessionOffered[]): Map<string, AspectWinners> {
  const out = new Map<string, AspectWinners>();
  if (options.length < 2) {
    for (const opt of options) {
      out.set(opt.label, { ...EMPTY });
    }
    return out;
  }
  const aspects: Record<AspectKey, Array<number | null>> = {
    compressionPct: options.map(compressionPctOf),
    tokensReducedTo: options.map((opt) => opt.tokensReducedTo ?? null),
    tokensCut: options.map((opt) => opt.tokensCut ?? null),
    reduceMs: options.map((opt) => opt.reduceMs ?? null),
    llmMs: options.map((opt) => opt.llmMs ?? opt.latencyMs ?? null),
    latencyMs: options.map((opt) => opt.latencyMs ?? null),
    tokensIn: options.map((opt) => opt.tokensIn ?? null),
    ragas: options.map(ragasMeanOf),
    costClaudeUsd: options.map((opt) => opt.costClaudeUsd ?? null),
    costGroqUsd: options.map((opt) => opt.costGroqUsd ?? null),
  };
  const flags = options.map(() => ({ ...EMPTY }));
  (Object.keys(ASPECT_GOALS) as AspectKey[]).forEach((key) => {
    const marked = winnerFlags(aspects[key], ASPECT_GOALS[key]);
    marked.forEach((yes, i) => {
      flags[i][key] = yes;
    });
  });
  options.forEach((opt, i) => {
    out.set(opt.label, flags[i]);
  });
  return out;
}
