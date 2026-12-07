/** Contrato v1 del backend. El frontend no conoce Pipeline, FAISS ni Groq. */

export interface ChatTurnIn {
  role: "user" | "assistant";
  content: string;
}

export interface SourceHit {
  id: string;
  score: number;
  excerpt: string;
  category: string | null;
}

export interface PhaseS1 {
  status: "ok";
  text: string;
  history_turns: number;
  conversation_id: number | null;
  user_id: number | null;
}

export interface PhaseS2 {
  status: "ok";
  query_tokens: number;
  tokenizer: string;
}

export interface PhaseS3 {
  status: "ok" | "unavailable";
  index: string;
  kb_fingerprint: string | null;
  reused_existing_index: boolean;
  note: string;
}

export interface PhaseS4 {
  status: "ok" | "fallback";
  retrieved: number;
  route: string;
  sources: SourceHit[];
  fallback_reason: string | null;
}

export interface PhaseTrace {
  S1: PhaseS1;
  S2: PhaseS2;
  S3: PhaseS3;
  S4: PhaseS4;
}

export interface ChatRequest {
  message: string;
  history: ChatTurnIn[];
  conversation_id: number | null;
  user_id: number;
  generate: false;
  method_id: string;
  participant_id?: string | null;
}

export type ResponseMode = "simple" | "context";

export interface ChatResponse {
  conversation_id: number | null;
  reply: string;
  prompt_built: boolean;
  generate: boolean;
  phases: PhaseTrace;
  libraries: string;
  method_id: string;
  method_kind: "technique" | "sequence";
  mode: ResponseMode;
  intent: string;
  needs_rating: boolean;
}

export interface CatalogItem {
  id: string;
  kind: "technique" | "sequence";
  label: string;
  description: string;
  requires_query?: boolean;
  steps?: string[];
}

export interface EvalType {
  id: "likert" | "compare";
  title: string;
  summary: string;
}

export interface CatalogResponse {
  api_version: string;
  max_parallel: number;
  techniques: CatalogItem[];
  sequences: CatalogItem[];
  eval_types: EvalType[];
}

export type AnswerLabel = "A" | "B" | "C";

/** Scores RAGAS por técnica (contrato es2024ragas). Los llena el evaluador S7. */
export interface RagasScores {
  status?: "pending" | "ready" | "skipped" | "error" | string;
  source?: string;
  faithfulness?: number | null;
  answer_relevancy?: number | null;
  context_precision?: number | null;
  reason?: string;
  judge_model?: string | null;
}

export interface CompareAnswer {
  label: AnswerLabel;
  order: number;
  answer: string;
}

/** Métricas S5 + RAGAS por brazo; llegan en POST /compare/choice tras elegir. */
export interface CompareArmStats {
  label: AnswerLabel;
  technique_id?: string | null;
  tokens_in?: number | null;
  tokens_out?: number | null;
  latency_ms?: number | null;
  retrieve_ms?: number | null;
  reduce_ms?: number | null;
  reduce_done_from_t0_ms?: number | null;
  llm_send_from_t0_ms?: number | null;
  llm_ms?: number | null;
  answer_from_t0_ms?: number | null;
  tokens_received?: number | null;
  tokens_reduced_to?: number | null;
  tokens_cut?: number | null;
  processing_speed_tok_s?: number | null;
  compression_ratio?: number | null;
  cost_claude_usd?: number | null;
  cost_groq_usd?: number | null;
  ragas?: RagasScores | null;
  retrieved_context?: string[] | null;
  compressed_context_raw?: string | null;
  compressed_context?: string | null;
  focus_warnings?: string[] | null;
}

export interface UiMessage {
  role: "user" | "assistant";
  content: string;
  sources?: SourceHit[];
  retrieved?: number;
  methodId?: string;
  mode?: ResponseMode;
  options?: CompareAnswer[];
  choice?: AnswerLabel;
  optionsOpen?: boolean;
}

export interface CompareResponse {
  conversation_id: number | null;
  question: string;
  mode: ResponseMode;
  intent: string;
  reply: string;
  answers: CompareAnswer[];
  technique_count: number;
  needs_rating: boolean;
}

/** Eventos SSE de POST /v1/compare/stream (hasta 3 brazos A/B/C). */
export type CompareStreamEvent =
  | { event: "phase"; data: { id?: string; title?: string } }
  | { event: "answer_delta"; data: { label: AnswerLabel; delta: string } }
  | { event: "answer_done"; data: { label: AnswerLabel; answer: string } }
  | {
      event: "meta";
      data: {
        mode?: ResponseMode;
        conversation_id?: number | null;
        question?: string;
        intent?: string;
        technique_count?: number;
        reply?: string;
        arms?: CompareArmStats[];
      };
    }
  | { event: "done"; data: { ok?: boolean } }
  | { event: "error"; data: { message?: string; code?: string } };

export interface CompareChoiceResponse {
  ok: boolean;
  choice: AnswerLabel;
  technique_id: string | null;
  reveal?: Record<string, string>;
  arms?: CompareArmStats[];
}

export interface CompareRagasArm {
  label?: AnswerLabel | null;
  technique_id?: string | null;
  question?: string;
  ragas?: RagasScores | null;
}

export interface CompareRagasResponse {
  conversation_id?: number | null;
  arms?: CompareRagasArm[];
  forced?: boolean;
}

export interface LibraryItem {
  name: string;
  pip?: string | null;
  npm?: string;
  why: string;
}

export interface LibraryPhase {
  id: string;
  name: string;
  status: string;
  used_now: LibraryItem[];
  planned: LibraryItem[];
}

export interface LibrariesInventory {
  api_version: string;
  note: string;
  phases: LibraryPhase[];
  frontend: { used_now: LibraryItem[] };
}

export interface PhaseCatalogItem {
  id: string;
  name: string;
  in_container: boolean;
  summary: string;
}
