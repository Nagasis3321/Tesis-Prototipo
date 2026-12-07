import { AnswerLabel, CompareAnswer, UiMessage } from "./api.types";
import { TraceRow } from "./lab.types";
import type { SessionOffered, SessionTurn } from "./participant-session.store";
import { displayAnswer } from "./text-display";
import { normalizeRagas } from "./ragas-normalize";

const LABELS = ["A", "B", "C"] as const;

/** Agrupa trazas del participante en turnos (una consulta = hasta 3 brazos A/B/C). */
export function turnsFromTraces(
  traces: TraceRow[],
  participantId: string | null | undefined,
): SessionTurn[] {
  const pid = (participantId || "").trim();
  if (!pid) {
    return [];
  }
  const rows = traces.filter((row) => row.participantId === pid);
  const order: string[] = [];
  const groups = new Map<string, TraceRow[]>();
  for (const row of rows) {
    const key = (row.query || "").trim() || row.id;
    if (!groups.has(key)) {
      order.push(key);
      groups.set(key, []);
    }
    groups.get(key)!.push(row);
  }
  return order.map((key) => {
    const group = sortArms(groups.get(key) || []);
    const chosen =
      group.find((row) => row.compareChoice) ||
      group.find((row) => row.likert) ||
      group[group.length - 1];
    const options = canonicalizeOptionLabels(
      group.slice(0, 3).map((row, i) => offeredFromTrace(row, labelOf(row, i))),
    );
    return {
      question: chosen?.query || key,
      answer: displayAnswer(chosen?.answer || "—"),
      choice: chosen?.compareChoice || "",
      methodId: chosen?.methodId || null,
      conversationId: conversationIdFromGroup(group),
      at: chosen?.at || group[0]?.at || "",
      utilidad: chosen?.likert?.utilidad,
      completitud: chosen?.likert?.completitud,
      options: options.length ? options : chosen ? [offeredFromTrace(chosen, "A")] : [],
    };
  });
}

/** Une turnos locales con los reconstruidos desde DB; la DB gana si hay más consultas. */
export function mergeSessionTurns(local: SessionTurn[], fromDb: SessionTurn[]): SessionTurn[] {
  if (!fromDb.length) {
    return local.slice();
  }
  if (!local.length) {
    return fromDb.slice();
  }
  const byKey = new Map<string, SessionTurn>();
  const order: string[] = [];

  const push = (turn: SessionTurn, preferIncoming: boolean): void => {
    const key = normalizeQuestion(turn.question);
    if (!key) {
      return;
    }
    const prev = byKey.get(key);
    if (!prev) {
      order.push(key);
      byKey.set(key, turn);
      return;
    }
    byKey.set(key, preferIncoming ? richerTurn(turn, prev) : richerTurn(prev, turn));
  };

  for (const turn of fromDb) {
    push(turn, true);
  }
  for (const turn of local) {
    push(turn, false);
  }

  return order
    .map((key) => byKey.get(key)!)
    .sort((a, b) => compareAt(a.at, b.at));
}

/** Reconstruye el hilo user/assistant a partir de turnos (fuente DB o fusionada). */
export function messagesFromTurns(turns: SessionTurn[]): UiMessage[] {
  const out: UiMessage[] = [];
  for (const turn of turns) {
    const question = (turn.question || "").trim();
    if (!question) {
      continue;
    }
    out.push({ role: "user", content: question });
    const options = (turn.options || []).map(
      (opt, i): CompareAnswer => ({
        label: (opt.label || "A") as AnswerLabel,
        order: i + 1,
        answer: displayAnswer(opt.answer || "—"),
      }),
    );
    out.push({
      role: "assistant",
      content: displayAnswer(turn.answer || "—"),
      methodId: turn.methodId ?? undefined,
      mode: "context",
      options: options.length ? options : undefined,
      choice: (turn.choice || undefined) as AnswerLabel | undefined,
      optionsOpen: false,
    });
  }
  return out;
}

export function userMessageCount(messages: UiMessage[]): number {
  return messages.filter((row) => row.role === "user" && (row.content || "").trim()).length;
}

export function shouldRebuildMessages(
  messages: UiMessage[],
  turns: SessionTurn[],
  threadCleared: boolean,
): boolean {
  if (!turns.length) {
    return false;
  }
  if (threadCleared) {
    return false;
  }
  return userMessageCount(messages) < turns.length;
}

/**
 * `compare_choice` es la letra elegida por el usuario (brazo ganador).
 * La letra del brazo ofrecido es `compare_label` (o el fallback A/B/C por índice).
 */
function offeredFromTrace(row: TraceRow, label: string): SessionOffered {
  const slot = (label || "").trim().toUpperCase();
  return {
    label: slot === "A" || slot === "B" || slot === "C" ? slot : "A",
    answer: displayAnswer(row.answer || "—"),
    methodId: row.methodId,
    ragas: normalizeRagas(row.ragas),
    tokensIn: row.tokensIn,
    tokensOut: row.tokensOut,
    latencyMs: row.latencyMs,
    retrieveMs: row.retrieveMs ?? null,
    reduceMs: row.reduceMs ?? null,
    reduceDoneFromT0Ms: row.reduceDoneFromT0Ms ?? null,
    llmSendFromT0Ms: row.llmSendFromT0Ms ?? null,
    llmMs: row.llmMs ?? null,
    answerFromT0Ms: row.answerFromT0Ms ?? row.latencyMs,
    tokensReceived: row.tokensReceived ?? null,
    tokensReducedTo: row.tokensReducedTo ?? null,
    tokensCut: row.tokensCut ?? null,
    processingSpeedTokS: row.processingSpeedTokS ?? null,
    compressionRatio: row.compressionRatio ?? null,
    costClaudeUsd: row.costClaudeUsd ?? null,
    costGroqUsd: row.costGroqUsd ?? null,
  };
}

function labelOf(row: TraceRow, index: number): string {
  const fromRow = (row.compareLabel || "").trim().toUpperCase();
  if (fromRow === "A" || fromRow === "B" || fromRow === "C") {
    return fromRow;
  }
  return LABELS[index] || "A";
}

function sortArms(group: TraceRow[]): TraceRow[] {
  return group.slice().sort((a, b) => {
    const la = labelRank(a);
    const lb = labelRank(b);
    if (la !== lb) {
      return la - lb;
    }
    return compareAt(a.at, b.at);
  });
}

function labelRank(row: TraceRow): number {
  // Solo compare_label identifica el brazo; compare_choice es la elección del usuario.
  const label = (row.compareLabel || "").trim().toUpperCase();
  if (label === "A") return 0;
  if (label === "B") return 1;
  if (label === "C") return 2;
  return 9;
}

/** Si llegaron labels duplicados (p. ej. A,A,A), reasigna A/B/C por orden estable. */
export function canonicalizeOptionLabels<T extends { label: string }>(options: T[]): T[] {
  if (!options.length) {
    return options;
  }
  const labels = options.map((opt) => (opt.label || "").trim().toUpperCase());
  const unique = new Set(labels.filter((lab) => lab === "A" || lab === "B" || lab === "C"));
  if (options.length <= 3 && unique.size === options.length) {
    return options;
  }
  return options.slice(0, 3).map((opt, index) => ({
    ...opt,
    label: LABELS[index] || "A",
  }));
}

function normalizeQuestion(question: string): string {
  return (question || "").replace(/\s+/g, " ").trim().toLowerCase();
}

function richerTurn(preferred: SessionTurn, other: SessionTurn): SessionTurn {
  const aScore = turnScore(preferred);
  const bScore = turnScore(other);
  if (bScore > aScore) {
    return {
      ...other,
      ...pickDefined(preferred),
      options: richerOptions(preferred.options, other.options),
    };
  }
  return {
    ...preferred,
    ...pickDefined(other),
    options: richerOptions(other.options, preferred.options),
    question: preferred.question || other.question,
    answer: preferred.answer && preferred.answer !== "—" ? preferred.answer : other.answer,
    choice: preferred.choice || other.choice,
    methodId: preferred.methodId || other.methodId,
    conversationId: preferred.conversationId ?? other.conversationId,
    at: preferred.at || other.at,
    utilidad: preferred.utilidad ?? other.utilidad,
    completitud: preferred.completitud ?? other.completitud,
  };
}

function richerOptions(
  primary: SessionOffered[] | undefined,
  secondary: SessionOffered[] | undefined,
): SessionOffered[] | undefined {
  const a = primary?.length ? primary : undefined;
  const b = secondary?.length ? secondary : undefined;
  if (!a) return b;
  if (!b) return a;
  const byKey = new Map<string, SessionOffered>();
  const order: string[] = [];
  const optionKey = (opt: SessionOffered, fallbackIndex: number): string => {
    const method = (opt.methodId || "").trim();
    if (method) {
      return `m:${method}`;
    }
    const label = (opt.label || "").trim().toUpperCase();
    if (label === "A" || label === "B" || label === "C") {
      // Evitar colapsar tres brazos distintos que llegaron todos como "A".
      const collision = [...byKey.values()].some(
        (prev) => (prev.label || "").trim().toUpperCase() === label && prev !== opt,
      );
      if (!collision) {
        return `l:${label}`;
      }
    }
    return `i:${fallbackIndex}`;
  };
  const ingest = (opt: SessionOffered, preferIncoming: boolean, index: number) => {
    const key = optionKey(opt, index);
    const prev = byKey.get(key);
    if (!prev) {
      order.push(key);
      byKey.set(key, opt);
      return;
    }
    byKey.set(key, preferIncoming ? mergeOffered(opt, prev) : mergeOffered(prev, opt));
  };
  b.forEach((opt, index) => ingest(opt, false, index));
  a.forEach((opt, index) => ingest(opt, true, index));
  return canonicalizeOptionLabels(order.map((key) => byKey.get(key)!));
}

function mergeOffered(preferred: SessionOffered, other: SessionOffered): SessionOffered {
  return {
    label: preferred.label || other.label,
    answer: betterAnswer(preferred.answer, other.answer),
    methodId: preferred.methodId || other.methodId,
    ragas: betterRagas(preferred.ragas, other.ragas),
    tokensIn: preferred.tokensIn ?? other.tokensIn,
    tokensOut: preferred.tokensOut ?? other.tokensOut,
    latencyMs: preferred.latencyMs ?? other.latencyMs,
    retrieveMs: preferred.retrieveMs ?? other.retrieveMs,
    reduceMs: preferred.reduceMs ?? other.reduceMs,
    reduceDoneFromT0Ms: preferred.reduceDoneFromT0Ms ?? other.reduceDoneFromT0Ms,
    llmSendFromT0Ms: preferred.llmSendFromT0Ms ?? other.llmSendFromT0Ms,
    llmMs: preferred.llmMs ?? other.llmMs,
    answerFromT0Ms: preferred.answerFromT0Ms ?? other.answerFromT0Ms,
    tokensReceived: preferred.tokensReceived ?? other.tokensReceived,
    tokensReducedTo: preferred.tokensReducedTo ?? other.tokensReducedTo,
    tokensCut: preferred.tokensCut ?? other.tokensCut,
    processingSpeedTokS: preferred.processingSpeedTokS ?? other.processingSpeedTokS,
    compressionRatio: preferred.compressionRatio ?? other.compressionRatio,
    costClaudeUsd: preferred.costClaudeUsd ?? other.costClaudeUsd,
    costGroqUsd: preferred.costGroqUsd ?? other.costGroqUsd,
  };
}

function betterAnswer(preferred: string, other: string): string {
  if (preferred && preferred !== "—") {
    return preferred;
  }
  return other || preferred;
}

function betterRagas(
  preferred: SessionOffered["ragas"],
  other: SessionOffered["ragas"],
): SessionOffered["ragas"] {
  const left = normalizeRagas(preferred);
  const right = normalizeRagas(other);
  const rank = (ragas: SessionOffered["ragas"]): number => {
    const status = (ragas?.status || "").toLowerCase();
    if (status === "ready") {
      return 4;
    }
    if (status === "error") {
      return 3;
    }
    if (status === "skipped") {
      return 2;
    }
    if (status === "pending" || ragas) {
      return 1;
    }
    return 0;
  };
  return rank(left) >= rank(right) ? left ?? right ?? null : right ?? null;
}

function conversationIdFromGroup(group: TraceRow[]): number | null {
  for (const row of group) {
    const parsed = parseConversationId(row.conversationId);
    if (parsed != null) {
      return parsed;
    }
  }
  return null;
}

function parseConversationId(value: TraceRow["conversationId"]): number | null {
  if (value == null || value === "") {
    return null;
  }
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function turnScore(turn: SessionTurn): number {
  let score = 0;
  if ((turn.question || "").trim()) score += 1;
  if ((turn.answer || "").trim() && turn.answer !== "—") score += 2;
  if (turn.choice) score += 2;
  if (turn.options?.length) score += turn.options.length;
  if (turn.utilidad != null) score += 1;
  if (turn.completitud != null) score += 1;
  if (turn.conversationId != null) score += 1;
  return score;
}

function pickDefined(turn: SessionTurn): Partial<SessionTurn> {
  const out: Partial<SessionTurn> = {};
  if (turn.utilidad != null) out.utilidad = turn.utilidad;
  if (turn.completitud != null) out.completitud = turn.completitud;
  if (turn.conversationId != null) out.conversationId = turn.conversationId;
  if (turn.methodId) out.methodId = turn.methodId;
  if (turn.choice) out.choice = turn.choice;
  return out;
}

function compareAt(a: string | undefined, b: string | undefined): number {
  const ta = a ? Date.parse(a) : NaN;
  const tb = b ? Date.parse(b) : NaN;
  if (Number.isNaN(ta) && Number.isNaN(tb)) return 0;
  if (Number.isNaN(ta)) return 1;
  if (Number.isNaN(tb)) return -1;
  return ta - tb;
}
