import { Injectable, inject, signal } from "@angular/core";
import { UiMessage } from "./api.types";
import { LabStore } from "./lab.store";

export interface SessionOffered {
  label: string;
  answer: string;
  methodId: string | null;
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

  historyPayload(): { role: "user" | "assistant"; content: string }[] {
    return this.messages().map((m) => ({ role: m.role, content: m.content }));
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
