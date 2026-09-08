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

export interface ChatResponse {
  conversation_id: number | null;
  reply: string;
  prompt_built: boolean;
  generate: boolean;
  phases: PhaseTrace;
  libraries: string;
  method_id: string;
  method_kind: "technique" | "sequence";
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

export interface CompareAnswer {
  label: AnswerLabel;
  order: number;
  answer: string;
  tokens_in: number | null;
  tokens_out: number | null;
  latency_ms: number;
}

export interface UiMessage {
  role: "user" | "assistant";
  content: string;
  sources?: SourceHit[];
  retrieved?: number;
  methodId?: string;
  options?: CompareAnswer[];
  choice?: AnswerLabel;
  optionsOpen?: boolean;
}

export interface CompareResponse {
  conversation_id: number | null;
  question: string;
  answers: CompareAnswer[];
  technique_count: number;
}

export interface CompareChoiceResponse {
  ok: boolean;
  choice: AnswerLabel;
  technique_id: string | null;
  reveal?: Record<string, string>;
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
