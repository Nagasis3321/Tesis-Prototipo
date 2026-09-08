import { Component, ElementRef, OnInit, ViewChild, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { RouterLink } from "@angular/router";
import { ChatService } from "../../chat.service";
import { FALLBACK_CATALOG } from "../../data/fallback-catalog";
import {
  AnswerLabel,
  CatalogResponse,
  CompareAnswer,
  CompareChoiceResponse,
  CompareResponse,
} from "../../api.types";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import {
  AnswerOptionsModalComponent,
  TrialRating,
} from "../../components/answer-options-modal/answer-options-modal.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";
import { LikertScores } from "../../lab.types";

const CANONICAL = ["identity", "truncate_chars", "rerank_then_truncate"];
const FALLBACK_PROMPT = "¿Cómo tramito el DNI en RENAPER?";

@Component({
  selector: "app-chat-view",
  standalone: true,
  imports: [
    FormsModule,
    RouterLink,
    PageFrameComponent,
    AnswerOptionsModalComponent,
    ParticipantProgressComponent,
  ],
  templateUrl: "./chat.view.html",
  styleUrl: "./chat.view.css",
})
export class ChatViewComponent implements OnInit {
  private chatApi = inject(ChatService);
  protected readonly lab = inject(LabStore);
  protected readonly session = inject(ParticipantSessionStore);
  protected readonly displayAnswer = displayAnswer;

  @ViewChild("thread") thread?: ElementRef<HTMLElement>;

  draft = "";
  busy = false;
  error = "";
  catalog: CatalogResponse = FALLBACK_CATALOG;
  protected readonly assigned = computed(() => this.lab.current()?.assigned ?? null);
  protected readonly goldTotal = computed(() => this.assigned()?.goldQueryIds.length || 3);
  protected readonly goldDone = computed(() => {
    const block = this.assigned();
    const fromLab = block ? Math.min(block.currentQueryIndex, block.goldQueryIds.length) : 0;
    return Math.max(fromLab, Math.min(this.session.turns().length, this.goldTotal()));
  });
  protected readonly goldComplete = computed(() => this.goldDone() >= this.goldTotal());
  protected readonly awaitingGold = computed(() => !this.goldComplete());
  protected readonly lastIsPending = computed(() => {
    const msgs = this.session.messages();
    return !!msgs.length && msgs[msgs.length - 1]?.role === "user";
  });
  protected readonly showGuide = computed(() => {
    if (this.goldComplete() || this.lastIsPending()) {
      return false;
    }
    const msgs = this.session.messages();
    if (!msgs.length) {
      return true;
    }
    return msgs[msgs.length - 1]?.role === "assistant";
  });

  modalOpen = false;
  modalQuestion = "";
  selected: string[] = [...CANONICAL];
  answers: CompareAnswer[] = [];
  loadingOptions = false;
  optionsError = "";
  picked: AnswerLabel | "" = "";

  ngOnInit(): void {
    this.chatApi.health().subscribe({
      next: (body: unknown) => {
        const llm = (body as { llm?: string })?.llm;
        if (llm === "echo") {
          this.error = "La API está en modo eco: no hay modelo externo.";
        }
      },
      error: () => (this.error = "No hay conexión con la API."),
    });
    this.chatApi.catalog().subscribe({
      next: (cat: unknown) => {
        this.catalog = cat as CatalogResponse;
        this.selected = this.campaignMethods();
      },
      error: () => (this.catalog = FALLBACK_CATALOG),
    });
    const person = this.lab.current();
    if (person?.consentAt && !person.assigned) {
      this.lab.assignBlock();
    }
    this.scrollSoon();
  }

  requiredPrompt(): string {
    const block = this.assigned();
    if (!block) {
      return FALLBACK_PROMPT;
    }
    const id = block.goldQueryIds[Math.min(this.goldDone(), block.goldQueryIds.length - 1)];
    return this.lab.goldById(id)?.prompt ?? FALLBACK_PROMPT;
  }

  sendGuided(): void {
    if (this.busy || this.loadingOptions) {
      return;
    }
    this.draft = this.requiredPrompt();
    this.send();
  }

  retryPending(): void {
    if (this.busy || this.loadingOptions || !this.lastIsPending()) {
      return;
    }
    const last = this.session.messages().at(-1);
    if (!last?.content) {
      return;
    }
    this.openOptions(last.content);
  }

  send(): void {
    const guided = this.awaitingGold();
    const text = guided ? this.requiredPrompt() : this.draft.trim();
    if (!text || this.busy || this.loadingOptions) {
      return;
    }
    this.draft = "";
    this.error = "";
    this.session.addUser(text);
    this.scrollSoon();
    this.openOptions(text);
  }

  toggleOptions(index: number): void {
    this.session.toggleOptions(index);
  }

  closeModal(): void {
    return;
  }

  generateOptions(): void {
    const question = this.modalQuestion.trim();
    if (!question || this.selected.length < 1) {
      this.optionsError = "Hace falta una consulta.";
      return;
    }
    this.loadingOptions = true;
    this.optionsError = "";
    this.answers = [];
    this.picked = "";
    const history = this.session.historyPayload().slice(0, -1);
    this.chatApi
      .compare(
        question,
        this.selected.slice(0, this.catalog.max_parallel),
        history,
        this.session.conversationId(),
        this.lab.current()?.id ?? null,
      )
      .subscribe({
        next: (out: unknown) => {
          const data = out as CompareResponse;
          this.answers = data.answers;
          this.session.setConversationId(data.conversation_id);
          this.loadingOptions = false;
        },
        error: (err: unknown) => {
          this.loadingOptions = false;
          const payload = err as { error?: { detail?: unknown }; message?: string };
          const detail = payload?.error?.detail;
          if (typeof detail === "string") {
            this.optionsError = detail;
          } else if (detail) {
            this.optionsError = JSON.stringify(detail);
          } else {
            this.optionsError = "No se pudieron generar las respuestas.";
          }
        },
      });
  }

  onPick(label: AnswerLabel): void {
    this.picked = label;
  }

  onConfirm(rating: TrialRating): void {
    const chosen = this.answers.find((item) => item.label === rating.choice);
    if (!chosen) {
      return;
    }
    const conv = this.session.conversationId();
    const scores = this.toScores(rating);
    this.chatApi.choose(conv, rating.choice, this.lab.current()?.id ?? null).subscribe({
      next: (out: unknown) => {
        const data = out as CompareChoiceResponse;
        this.lab.saveLikert(scores);
        this.commitChoice(chosen, data.technique_id, scores, data.reveal ?? {});
      },
      error: () => {
        const fallback = Object.fromEntries(
          this.answers.map((item, i) => [item.label, this.selected[i] || ""]),
        );
        this.lab.saveLikert(scores);
        this.commitChoice(
          chosen,
          this.selected[rating.choice.charCodeAt(0) - 65] || this.selected[0],
          scores,
          fallback,
        );
      },
    });
  }

  onComposerKey(event: KeyboardEvent): void {
    if (this.awaitingGold()) {
      event.preventDefault();
      return;
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      this.send();
    }
  }

  newChat(): void {
    if (!this.goldComplete()) {
      return;
    }
    this.session.newChat();
    this.draft = "";
    this.error = "";
    this.resetModal();
  }

  private toScores(rating: TrialRating): LikertScores {
    const overall = Math.max(1, Math.min(5, Math.round((rating.utilidad + rating.completitud) / 2)));
    return {
      utilidad: rating.utilidad,
      completitud: rating.completitud,
      claridad: overall,
      confianza: overall,
      overall,
    };
  }

  private openOptions(question: string): void {
    this.modalQuestion = question;
    this.selected = this.campaignMethods();
    this.answers = [];
    this.picked = "";
    this.optionsError = "";
    this.modalOpen = true;
    this.generateOptions();
  }

  private commitChoice(
    chosen: CompareAnswer,
    methodId: string | null,
    scores: LikertScores,
    reveal: Record<string, string> = {},
  ): void {
    const content = displayAnswer(chosen.answer);
    const options = this.answers.map((item) => ({
      label: item.label,
      answer: displayAnswer(item.answer),
      methodId: reveal[item.label] || (item.label === chosen.label ? methodId : null),
    }));
    this.session.addAssistant({
      content,
      methodId: methodId ?? undefined,
      options: this.answers.map((item) => ({ ...item, answer: displayAnswer(item.answer) })),
      choice: chosen.label,
      optionsOpen: false,
    });
    this.session.addTurn({
      question: this.modalQuestion,
      answer: content,
      choice: chosen.label,
      methodId,
      conversationId: this.session.conversationId(),
      at: new Date().toISOString(),
      utilidad: scores.utilidad,
      completitud: scores.completitud,
      options,
    });
    this.lab.refresh();
    this.busy = false;
    this.modalOpen = false;
    this.resetModal(false);
    this.scrollSoon();
  }

  private resetModal(clearQuestion = true): void {
    if (clearQuestion) {
      this.modalQuestion = "";
    }
    this.answers = [];
    this.picked = "";
    this.optionsError = "";
    this.loadingOptions = false;
  }

  private campaignMethods(): string[] {
    const cap = this.catalog.max_parallel || 3;
    const assigned = (this.assigned()?.methodIds ?? []).filter(Boolean);
    const seed = assigned.length >= 2 ? assigned : CANONICAL;
    const unique: string[] = [];
    for (const id of seed) {
      if (id && !unique.includes(id)) {
        unique.push(id);
      }
      if (unique.length >= cap) {
        break;
      }
    }
    while (unique.length < cap) {
      const extra = CANONICAL[unique.length] || "identity";
      if (!unique.includes(extra)) {
        unique.push(extra);
      } else {
        break;
      }
    }
    const key = `${this.assigned()?.seed || "elm"}-${this.goldDone()}`;
    return this.shuffle(unique.slice(0, cap), key);
  }

  private shuffle(items: string[], seed: string): string[] {
    const copy = [...items];
    let h = 2166136261;
    for (const ch of seed) {
      h ^= ch.charCodeAt(0);
      h = Math.imul(h, 16777619);
    }
    for (let i = copy.length - 1; i > 0; i--) {
      h = Math.imul(h, 1664525) + 1013904223;
      const j = Math.abs(h) % (i + 1);
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }

  private scrollSoon(): void {
    setTimeout(() => {
      const el = this.thread?.nativeElement;
      if (el) {
        el.scrollTop = el.scrollHeight;
      }
    }, 0);
  }
}
