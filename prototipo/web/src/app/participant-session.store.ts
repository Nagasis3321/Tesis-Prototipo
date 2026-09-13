import { Injectable, inject, signal } from "@angular/core";
import { RagasScores, UiMessage, CompareRagasArm } from "./api.types";
import { LabStore } from "./lab.store";

/** Brazo A/B/C ofrecido en un turno, con métricas S5 para auditoría. */
export interface SessionOffered {
  label: string;
  answer: string;
  methodId: string | null;
  ragas?: RagasScores | null;
  tokensIn?: number | null;
  tokensOut?: number | null;
  latencyMs?: number | null;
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
  compressionRatio?: number | null;
  costClaudeUsd?: number | null;
  costGroqUsd?: number | null;
}

export interface SessionTurn {
  question: string;
  answer: string;
  choice: string;
  methodId: string | null;
  conversationId: number | null;
  at: string;
  utilidad?: number;
  completitud?: number;
  options?: SessionOffered[];
}

interface SessionSnapshot {
  participantId: string;
  conversationId: number | null;
  messages: UiMessage[];
  turns: SessionTurn[];
}

const KEY = "prototipo.participantSession";

@Injectable({ providedIn: "root" })
export class ParticipantSessionStore {
  private lab = inject(LabStore);
  readonly conversationId = signal<number | null>(null);
  readonly messages = signal<UiMessage[]>([]);
  readonly turns = signal<SessionTurn[]>([]);

  constructor() {
    this.restore();
  }

  addUser(text: string): void {
    this.messages.update((rows) => [...rows, { role: "user", content: text }]);
    this.persist();
  }

  addAssistant(msg: Omit<UiMessage, "role">): void {
    this.messages.update((rows) => [...rows, { ...msg, role: "assistant" }]);
    this.persist();
  }

  addTurn(turn: SessionTurn): void {
    this.turns.update((rows) => [...rows, turn]);
    this.persist();
  }

  applyRagas(arms: CompareRagasArm[]): boolean {
    if (!arms?.length) {
      return false;
    }
    let changed = false;
    const next = this.turns().map((turn) => {
      if (!turn.options?.length) {
        return turn;
      }
      let touch = false;
      const options = turn.options.map((opt) => {
        const match = arms.find((arm) => this.ragasMatches(turn, opt, arm));
        if (!match?.ragas) {
          return opt;
        }
        if (this.sameRagas(opt.ragas, match.ragas)) {
          return opt;
        }
        touch = true;
        changed = true;
        return { ...opt, ragas: match.ragas };
      });
      return touch ? { ...turn, options } : turn;
    });
    if (changed) {
      this.turns.set(next);
      this.persist();
    }
    return changed;
  }

  ragasPending(): boolean {
    return this.turns().some((turn) =>
      (turn.options || []).some((opt) => {
        const status = opt.ragas?.status;
        return !status || status === "pending";
      }),
    );
  }

  toggleOptions(index: number): void {
    this.messages.update((rows) =>
      rows.map((row, i) => (i === index ? { ...row, optionsOpen: !row.optionsOpen } : row)),
    );
    this.persist();
  }

  setConversationId(id: number | null): void {
    this.conversationId.set(id);
    this.persist();
  }

  newChat(): void {
    this.messages.set([]);
    this.conversationId.set(null);
    this.persist();
  }

  resetSession(): void {
    this.messages.set([]);
    this.conversationId.set(null);
    this.turns.set([]);
    this.persist();
  }

  /** Borra el chat persistido (p. ej. al cerrar sesión del participante). */
  clearPersisted(): void {
    this.messages.set([]);
    this.conversationId.set(null);
    this.turns.set([]);
    try {
      sessionStorage.removeItem(KEY);
    } catch {
      /* ignore */
    }
  }

  historyPayload(): { role: "user" | "assistant"; content: string }[] {
    return this.messages().map((m) => ({ role: m.role, content: m.content }));
  }

  private ragasMatches(turn: SessionTurn, opt: SessionOffered, arm: CompareRagasArm): boolean {
    const armQ = (arm.question || "").trim();
    if (armQ && armQ !== (turn.question || "").trim()) {
      return false;
    }
    if (arm.technique_id && opt.methodId) {
      return arm.technique_id === opt.methodId;
    }
    if (arm.label && opt.label) {
      return arm.label === opt.label;
    }
    return false;
  }

  private sameRagas(left: RagasScores | null | undefined, right: RagasScores): boolean {
    if (!left) {
      return false;
    }
    return (
      left.status === right.status &&
      left.faithfulness === right.faithfulness &&
      left.answer_relevancy === right.answer_relevancy &&
      left.context_precision === right.context_precision
    );
  }

  private restore(): void {
    try {
      const raw = sessionStorage.getItem(KEY);
      if (!raw) {
        return;
      }
      const snap = JSON.parse(raw) as SessionSnapshot;
      this.conversationId.set(snap.conversationId ?? null);
      this.messages.set(snap.messages ?? []);
      this.turns.set(snap.turns ?? []);
    } catch {
      return;
    }
  }

  private persist(): void {
    const snap: SessionSnapshot = {
      participantId: this.lab.current()?.id ?? "",
      conversationId: this.conversationId(),
      messages: this.messages(),
      turns: this.turns(),
    };
    sessionStorage.setItem(KEY, JSON.stringify(snap));
  }
}
