import { RagasScores } from "./api.types";

export type ParticipantStatus = "invited" | "in_progress" | "complete" | "excluded" | "deleted";
export type EvalKind = "likert" | "compare";
export type Difficulty = "baja" | "media" | "alta";

export interface PageChip {
  label: string;
  value: string;
}

export interface ProtocolConfig {
  version: string;
  nTarget: number;
  quotaLikert: number;
  quotaCompare: number;
  goldPerSession: number;
  inclusion: string;
  exclusion: string;
  seed: string;
  frozen: boolean;
  kbFingerprint: string;
  apiVersion: string;
}

export interface GoldQuery {
  id: string;
  category: string;
  difficulty: Difficulty;
  prompt: string;
  expectedHint: string;
}

export interface AssignedBlock {
  seed: string;
  protocol: EvalKind;
  goldQueryIds: string[];
  methodIds: string[];
  currentQueryIndex: number;
}

export interface ParticipantProfile {
  ageRange: string;
  role: string;
  scope: string;
  studyLink: string;
  tramiteExperience: string;
  chatbotExperience: string;
  device: string;
}

export interface Participant {
  id: string;
  code: string;
  status: ParticipantStatus;
  excludeReason: string | null;
  consentAt: string | null;
  protocolVersion: string | null;
  firstName: string;
  lastName: string;
  email: string;
  dni: string;
  profile: ParticipantProfile | null;
  assigned: AssignedBlock | null;
  createdAt: string;
}

export interface LikertScores {
  utilidad: number;
  claridad: number;
  completitud: number;
  confianza: number;
  overall: number;
}

export interface TraceRow {
  id: string;
  sessionId: string;
  participantId: string;
  queryId: string | null;
  query: string;
  answer?: string | null;
  methodId: string;
  conversationId?: number | string | null;
  ragas?: RagasScores | null;
  tokensIn: number | null;
  tokensOut: number | null;
  latencyMs: number;
  retrieveMs?: number | null;
  reduceMs?: number | null;
  reduceDoneFromT0Ms?: number | null;
  llmSendFromT0Ms?: number | null;
  llmMs?: number | null;
  answerFromT0Ms?: number | null;
  tokensReceived?: number | null;
  tokensReducedTo?: number | null;
  tokensCut?: number | null;
  processingSpeedTokS?: number | null;
  costClaudeUsd?: number | null;
  costGroqUsd?: number | null;
  compressionRatio?: number | null;
  retrieved: number;
  kbFingerprint: string;
  apiVersion: string;
  evalKind: EvalKind | null;
  likert: LikertScores | null;
  compareChoice: string | null;
  compareLabel?: string | null;
  compareWinnerId: string | null;
  at: string;
}

export interface FeedbackRecord {
  id: string;
  participantId: string;
  overall: number;
  failed: string;
  missing: string;
  comment: string;
  submittedAt: string;
}

export interface LastTurn {
  question: string;
  answer: string;
  methodId: string;
  conversationId: number | null;
  retrieved: number;
  tokensIn: number | null;
  tokensOut: number | null;
  latencyMs: number;
}

export interface ExportSnapshot {
  id: string;
  createdAt: string;
  nParticipants: number;
  nTraces: number;
  nExcluded: number;
  protocolVersion: string;
  kbFingerprint: string;
  seed: string;
  sha256: string;
}

export interface MethodStat {
  methodId: string;
  nResponses: number;
  nLikert: number;
  nCompare: number;
  nSelections: number;
  likertMean: number | null;
  likertUtilidadMean: number | null;
  likertCompletitudMean: number | null;
  winRate: number | null;
  latencyMean: number;
  tokensInTotal: number;
  tokensOutTotal: number;
  tokensInMean: number | null;
  tokensOutMean: number | null;
  retrieveMsMean?: number | null;
  reduceMsMean?: number | null;
  llmMsMean?: number | null;
  tokensReceivedMean?: number | null;
  tokensReducedToMean?: number | null;
  tokensCutMean?: number | null;
  tokensCutTotal?: number | null;
  processingSpeedTokSMean?: number | null;
  costClaudeUsdMean?: number | null;
  costClaudeUsdTotal?: number | null;
  costFullUsdMean?: number | null;
  costFullUsdTotal?: number | null;
  costGroqUsdMean?: number | null;
  /** Totales solo cuando esta técnica fue la elegida del compare. */
  tokensReceivedSelectedTotal?: number | null;
  tokensReducedToSelectedTotal?: number | null;
  tokensCutSelectedTotal?: number | null;
  costClaudeUsdSelectedTotal?: number | null;
  costFullUsdSelectedTotal?: number | null;
  latencySelectedMean?: number | null;
}

export interface UserStat {
  id: string;
  code: string;
  status: ParticipantStatus;
  firstName: string;
  lastName: string;
  email: string;
  dni: string;
  role: string;
  nResponses: number;
  nSelections: number;
  tokensInTotal: number;
  tokensOutTotal: number;
  reduceMsMean?: number | null;
  tokensCutMean?: number | null;
  tokensReceivedMean?: number | null;
  costClaudeUsdTotal?: number | null;
  lastAt: string | null;
}

export interface LabTotals {
  nUsers: number;
  nRegistered: number;
  nComplete: number;
  nResponses: number;
  nSelections: number;
  nLikert: number;
  nCompare: number;
  nTarget: number;
  coveragePct: number | null;
  tokensInTotal: number;
  tokensOutTotal: number;
  tokensReceivedSelectedTotal?: number | null;
  tokensReducedToSelectedTotal?: number | null;
  tokensCutSelectedTotal?: number | null;
  costClaudeUsdSelectedTotal?: number | null;
  costFullUsdSelectedTotal?: number | null;
}

export interface AuditRow {
  id: number;
  at: string;
  action: string;
  entity: string;
  entityId: string;
  participantId: string | null;
  actor: string;
  actorKind: string;
  ip: string;
  userAgent: string;
  requestPath: string;
  requestMethod: string;
  summary: string;
}

/** Línea de log runtime (Loki / contenedores). */
export interface OpsLogRow {
  timestamp: string;
  compose_service: string;
  container: string;
  role?: string;
  family?: string;
  level: string;
  corr_id: string;
  logger?: string;
  service?: string;
  job_id?: string;
  method?: string;
  phase?: string;
  technique?: string;
  participant_id?: string;
  compare_id?: string;
  duration_ms?: string | number;
  queue_wait_ms?: string | number;
  ttft_ms?: string | number;
  msg: string;
  line?: string;
}

export interface OpsSparkline {
  buckets: number;
  error: number[];
  warn: number[];
}

export interface OpsTimelineHop {
  timestamp: string;
  compose_service?: string;
  family?: string;
  phase?: string;
  method?: string;
  level?: string;
  duration_ms?: string | number;
  queue_wait_ms?: string | number;
  ttft_ms?: string | number;
  gap_ms?: number | null;
  msg?: string;
  job_id?: string;
}

export interface OpsTimeline {
  hops: OpsTimelineHop[];
  count: number;
  wall_ms?: number | null;
  corr_id?: string;
}

/** Resumen agregado de una ventana ops-logs. */
export interface OpsLogSummary {
  by_level: Record<string, number>;
  by_service: Record<string, number>;
  error_count: number;
  warn_count: number;
  total: number;
}

export interface BlockedIp {
  ip: string;
  reason: string;
  createdBy: string;
  createdAt: string;
  lastHitAt: string | null;
}

export interface SessionMetrics {
  participantId: string;
  general: {
    totals: LabTotals;
    techniques: MethodStat[];
  };
  particular: {
    user: UserStat | null;
    techniques: MethodStat[];
    traces: TraceRow[];
  };
}

export interface LabState {
  protocol: ProtocolConfig;
  gold: GoldQuery[];
  participants: Participant[];
  traces: TraceRow[];
  feedback: FeedbackRecord[];
  snapshots: ExportSnapshot[];
  currentId: string;
  lastTurn: LastTurn | null;
}
