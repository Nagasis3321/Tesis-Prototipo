import { Injectable, inject, signal } from "@angular/core";
import { RagasScores, UiMessage, CompareRagasArm } from "./api.types";
import { LabStore } from "./lab.store";
import { TraceRow } from "./lab.types";
import {
  mergeSessionTurns,
  messagesFromTurns,
  shouldRebuildMessages,
  turnsFromTraces,
} from "./session-from-traces";
import { normalizeRagas } from "./ragas-normalize";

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
  retrievedContext?: string[] | null;
  compressedContextRaw?: string | null;
  compressedContext?: string | null;
  focusWarnings?: string[] | null;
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
  threadCleared?: boolean;
}

const KEY = "prototipo.participantSession";

@Injectable({ providedIn: "root" })
export class ParticipantSessionStore {
  private lab = inject(LabStore);
  readonly conversationId = signal<number | null>(null);
  readonly messages = signal<UiMessage[]>([]);
  readonly turns = signal<SessionTurn[]>([]);
  /** Tras "Nueva charla" post-gold: no reconstruir el hilo desde turnos/DB. */
  private threadCleared = false;
  private snapshotParticipantId = "";

  constructor() {
    this.restore();
  }

  /** Id persistido en sessionStorage (sobrevive hard-refresh aunque LabStore aún no tenga current). */
  participantId(): string {
    return (this.lab.current()?.id || this.snapshotParticipantId || "").trim();
  }

  addUser(text: string): void {
    this.messages.update((rows) => [...rows, { role: "user", content: text }]);
    this.persist();
  }

  /** Quita el último mensaje de usuario si quedó sin respuesta (reintento / nueva elección). */
  dropTrailingUser(): void {
    const rows = this.messages();
    if (!rows.length || rows[rows.length - 1]?.role !== "user") {
      return;
    }
    this.messages.set(rows.slice(0, -1));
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

  updateTurn(index: number, patch: Partial<SessionTurn>): void {
    this.turns.update((rows) =>
      rows.map((row, i) => (i === index ? { ...row, ...patch } : row)),
    );
    this.persist();
  }

  updateAssistantAt(index: number, patch: Partial<UiMessage>): void {
    this.messages.update((rows) =>
      rows.map((row, i) => (i === index ? { ...row, ...patch } : row)),
    );
    this.persist();
  }

  applyRagas(arms: CompareRagasArm[]): boolean {
    return this.applyRagasForConversation(null, arms);
  }

  /**
   * Aplica scores RAGAS a los turnos. Si `conversationId` viene, solo toca ese turno
   * y matchea brazos aunque falte label/pregunta en la respuesta del API.
   */
  applyRagasForConversation(
    conversationId: number | null,
    arms: CompareRagasArm[],
  ): boolean {
    if (!arms?.length) {
      return false;
    }
    let changed = false;
    const next = this.turns().map((turn) => {
      if (conversationId != null && turn.conversationId !== conversationId) {
        return turn;
      }
      if (!turn.options?.length) {
        return turn;
      }
      let touch = false;
      const options = turn.options.map((opt) => {
        const match = arms.find((arm) =>
          this.ragasMatches(turn, opt, arm, conversationId != null),
        );
        if (!match?.ragas) {
          return opt;
        }
        const normalized = normalizeRagas(match.ragas);
        if (!normalized) {
          return opt;
        }
        if (this.sameRagas(opt.ragas, normalized)) {
          return opt;
        }
        touch = true;
        changed = true;
        return { ...opt, ragas: normalized };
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
        const ragas = normalizeRagas(opt.ragas);
        if (!ragas || (ragas.status !== "ready" && ragas.status !== "ready_fallback")) {
          return true;
        }
        return (
          ragas.faithfulness == null &&
          ragas.answer_relevancy == null &&
          ragas.context_precision == null
        );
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
    this.threadCleared = true;
    this.persist();
  }

  resetSession(): void {
    this.messages.set([]);
    this.conversationId.set(null);
    this.turns.set([]);
    this.threadCleared = false;
    this.persist();
  }

  /** Borra el chat persistido (p. ej. al cerrar sesión del participante). */
  clearPersisted(): void {
    this.messages.set([]);
    this.conversationId.set(null);
    this.turns.set([]);
    this.threadCleared = false;
    this.snapshotParticipantId = "";
    try {
      sessionStorage.removeItem(KEY);
    } catch {
      /* ignore */
    }
  }

  /**
   * Reconstruye turnos (y el hilo si hace falta) desde trazas persistidas en DB.
   * Fusiona con lo local para no perder progreso en vuelo.
   */
  syncFromTraces(traces?: TraceRow[], participantId?: string | null): boolean {
    const pid = (participantId || this.lab.current()?.id || this.snapshotParticipantId || "").trim();
    if (!pid) {
      return false;
    }
    if (this.snapshotParticipantId && this.snapshotParticipantId !== pid) {
      this.messages.set([]);
      this.turns.set([]);
      this.conversationId.set(null);
      this.threadCleared = false;
    }
    this.snapshotParticipantId = pid;

    const source = traces ?? this.lab.state().traces;
    const fromDb = turnsFromTraces(source, pid);
    if (!fromDb.length && !this.turns().length) {
      this.persist();
      return false;
    }

    const merged = mergeSessionTurns(this.turns(), fromDb);
    this.turns.set(merged);

    if (shouldRebuildMessages(this.messages(), this.turns(), this.threadCleared)) {
      this.messages.set(messagesFromTurns(this.turns()));
    }

    this.persist();
    return true;
  }

  /** Atajo: sincroniza con el estado lab actual del participante. */
  syncFromLab(): boolean {
    return this.syncFromTraces(this.lab.state().traces);
  }

  historyPayload(): { role: "user" | "assistant"; content: string }[] {
    return this.messages().map((m) => ({ role: m.role, content: m.content }));
  }

  private ragasMatches(
    turn: SessionTurn,
    opt: SessionOffered,
    arm: CompareRagasArm,
    scopedToConversation = false,
  ): boolean {
    const armQ = this.normQuestion(arm.question);
    const turnQ = this.normQuestion(turn.question);
    // Fuera de force por conversationId: si ambos traen pregunta y no coinciden, no matchear.
    if (!scopedToConversation && armQ && turnQ && armQ !== turnQ) {
      return false;
    }
    if (arm.technique_id && opt.methodId && arm.technique_id === opt.methodId) {
      return true;
    }
    if (arm.label && opt.label && arm.label === opt.label) {
      return true;
    }
    if (scopedToConversation && arm.technique_id && !opt.methodId && arm.label && opt.label) {
      return arm.label === opt.label;
    }
    return false;
  }

  private normQuestion(value: string | null | undefined): string {
    return (value || "").trim().toLowerCase().replace(/\s+/g, " ");
  }

  private sameRagas(left: RagasScores | null | undefined, right: RagasScores): boolean {
    const a = normalizeRagas(left);
    const b = normalizeRagas(right);
    if (!a || !b) {
      return false;
    }
    return (
      a.status === b.status &&
      a.faithfulness === b.faithfulness &&
      a.answer_relevancy === b.answer_relevancy &&
      a.context_precision === b.context_precision
    );
  }

  private restore(): void {
    try {
      const raw = sessionStorage.getItem(KEY);
      if (!raw) {
        return;
      }
      const snap = JSON.parse(raw) as SessionSnapshot;
      const currentId = this.lab.current()?.id || "";
      if (snap.participantId && currentId && snap.participantId !== currentId) {
        sessionStorage.removeItem(KEY);
        return;
      }
      this.snapshotParticipantId = snap.participantId || "";
      this.conversationId.set(snap.conversationId ?? null);
      this.messages.set(snap.messages ?? []);
      this.turns.set(snap.turns ?? []);
      this.threadCleared = !!snap.threadCleared;
    } catch {
      return;
    }
  }

  private persist(): void {
    const snap: SessionSnapshot = {
      participantId: this.lab.current()?.id || this.snapshotParticipantId || "",
      conversationId: this.conversationId(),
      messages: this.messages(),
      turns: this.turns(),
      threadCleared: this.threadCleared,
    };
    this.snapshotParticipantId = snap.participantId;
    sessionStorage.setItem(KEY, JSON.stringify(snap));
  }
}
