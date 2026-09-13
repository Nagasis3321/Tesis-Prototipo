import { Component, ElementRef, OnInit, ViewChild, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { RouterLink } from "@angular/router";
import { ChatService } from "../../chat.service";
import { FALLBACK_CATALOG } from "../../data/fallback-catalog";
import { FALLBACK_PROMPTS } from "../../data/fallback-prompts";
import { PromptsCatalog } from "../../prompt-catalog";
import {
  AnswerLabel,
  CatalogResponse,
  CompareAnswer,
  CompareArmStats,
  CompareChoiceResponse,
  CompareResponse,
} from "../../api.types";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import {
  AnswerOptionsModalComponent,
  TrialRating,
} from "../../components/answer-options-modal/answer-options-modal.component";
import { TopicsModalComponent } from "../../components/topics-modal/topics-modal.component";
import { QuestionModelsModalComponent } from "../../components/question-models-modal/question-models-modal.component";
import { AnswerRichTextComponent } from "../../components/answer-rich-text/answer-rich-text.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";
import { LikertScores } from "../../lab.types";
import { CANONICAL_COMPARE, campaignMethodsForTurn } from "../../campaign-methods";
import { SUGGESTED_EXTRA } from "../../suggested-queries";
import { promptAnswered } from "../../prompt-catalog";

const FALLBACK_PROMPT = "¿Cómo tramito el DNI en RENAPER?";

@Component({
  selector: "app-chat-view",
  standalone: true,
  imports: [
    FormsModule,
    RouterLink,
    PageFrameComponent,
    AnswerOptionsModalComponent,
    TopicsModalComponent,
    QuestionModelsModalComponent,
    AnswerRichTextComponent,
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
  @ViewChild("draftBox") draftBox?: ElementRef<HTMLTextAreaElement>;

  draft = "";
  busy = false;
  error = "";
  catalog: CatalogResponse = FALLBACK_CATALOG;
  prompts: PromptsCatalog = FALLBACK_PROMPTS;
  topicsOpen = false;
  modelsOpen = false;
  selectedTopicId = "";
  modelsFilter = "";
  protected readonly assigned = computed(() => this.lab.current()?.assigned ?? null);
  protected readonly askedPrompts = computed(() => {
    const turns = this.session.turns().map((row) => row.question);
    const users = this.session
      .messages()
      .filter((row) => row.role === "user")
      .map((row) => row.content);
    return [...turns, ...users];
  });
  protected readonly assignedPrompts = computed(() => {
    const ids = this.assigned()?.goldQueryIds ?? [];
    return ids
      .map((id) => this.lab.goldById(id)?.prompt ?? "")
      .filter((text) => !!text);
  });
  protected readonly goldTotal = computed(
    () => this.assigned()?.goldQueryIds.length || this.lab.state().protocol.goldPerSession || 10,
  );
  protected readonly goldDone = computed(() => {
    const block = this.assigned();
    const fromLab = block ? Math.min(block.currentQueryIndex, block.goldQueryIds.length) : 0;
    return Math.max(fromLab, Math.min(this.session.turns().length, this.goldTotal()));
  });
  protected readonly goldComplete = computed(() => this.goldDone() >= this.goldTotal());
  protected readonly extraPrompts = computed(() => {
    const asked = this.askedPrompts();
    const assigned = new Set(this.assigned()?.goldQueryIds ?? []);
    const leftover = this.lab
      .state()
      .gold.filter((row) => !assigned.has(row.id))
      .map((row) => row.prompt);
    const pool = leftover.length ? leftover : [...SUGGESTED_EXTRA];
    return pool.filter((prompt) => !promptAnswered(prompt, asked));
  });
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
  selected: string[] = [...CANONICAL_COMPARE].slice(0, 3);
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
    this.chatApi.prompts().subscribe({
      next: (body: unknown) => {
        const data = body as PromptsCatalog;
        if (data?.topics?.length && data?.questions?.length) {
          this.prompts = data;
        }
      },
      error: () => (this.prompts = FALLBACK_PROMPTS),
    });
    const person = this.lab.current();
    if (person?.consentAt && !person.assigned) {
      this.lab.assignBlock();
    }
    if (globalThis.location?.search.includes("loaders=1")) {
      this.modalOpen = true;
      this.loadingOptions = true;
      this.modalQuestion = "Vista previa de carga";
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

  openTopics(): void {
    if (this.loadingOptions || this.modalOpen) {
      return;
    }
    this.modelsOpen = false;
    this.topicsOpen = true;
    if (!this.selectedTopicId) {
      this.selectedTopicId = this.prompts.topics[0]?.id ?? "";
    }
  }

  openModels(): void {
    if (this.loadingOptions || this.modalOpen) {
      return;
    }
    this.topicsOpen = false;
    this.modelsOpen = true;
  }

  closeTopics(): void {
    this.topicsOpen = false;
  }

  closeModels(): void {
    this.modelsOpen = false;
  }

  canExplore(): boolean {
    return this.goldComplete() && !this.busy && !this.loadingOptions && !this.modalOpen;
  }

  askFromCatalog(prompt: string): void {
    const text = prompt.trim();
    if (!text || !this.goldComplete() || this.busy || this.loadingOptions) {
      return;
    }
    this.topicsOpen = false;
    this.modelsOpen = false;
    this.draft = "";
    this.error = "";
    this.session.addUser(text);
    this.scrollSoon();
    this.ask(text);
  }

  guideFromTopic(prefix: string): void {
    const text = prefix.trim();
    if (!text || !this.goldComplete()) {
      return;
    }
    this.topicsOpen = false;
    this.modelsOpen = false;
    this.draft = text.endsWith(" ") ? text : `${text} `;
    setTimeout(() => this.draftBox?.nativeElement.focus(), 0);
  }

  retryPending(): void {
    if (this.busy || this.loadingOptions || !this.lastIsPending()) {
      return;
    }
    const last = this.session.messages().at(-1);
    if (!last?.content) {
      return;
    }
    this.ask(last.content);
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
    this.ask(text);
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
    this.ask(question);
  }

  private ask(question: string): void {
    this.modalQuestion = question;
    this.selected = this.campaignMethods();
    this.answers = [];
    this.picked = "";
    this.optionsError = "";
    this.modalOpen = false;
    this.loadingOptions = true;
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
          this.session.setConversationId(data.conversation_id);
          this.loadingOptions = false;
          if (data.mode === "simple" || !data.needs_rating || !data.answers?.length) {
            this.commitSimple(data.reply || "");
            return;
          }
          this.answers = data.answers;
          this.modalOpen = true;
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
          this.modalOpen = true;
        },
      });
  }

  private commitSimple(reply: string): void {
    this.session.addAssistant({
      content: displayAnswer(reply),
      mode: "simple",
    });
    this.resetModal(false);
    this.scrollSoon();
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
        this.commitChoice(chosen, data.technique_id, scores, data.reveal ?? {}, data.arms ?? []);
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
          [],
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
    this.topicsOpen = false;
    this.modelsOpen = false;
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

  private commitChoice(
    chosen: CompareAnswer,
    methodId: string | null,
    scores: LikertScores,
    reveal: Record<string, string> = {},
    arms: CompareArmStats[] = [],
  ): void {
    const content = displayAnswer(chosen.answer);
    const byLabel = new Map(arms.map((arm) => [arm.label, arm]));
    const options = this.answers.map((item) => {
      const arm = byLabel.get(item.label);
      return {
        label: item.label,
        answer: displayAnswer(item.answer),
        methodId:
          arm?.technique_id ||
          reveal[item.label] ||
          (item.label === chosen.label ? methodId : null),
        ragas: arm?.ragas ?? null,
        tokensIn: arm?.tokens_in ?? null,
        tokensOut: arm?.tokens_out ?? null,
        latencyMs: arm?.latency_ms ?? null,
        retrieveMs: arm?.retrieve_ms ?? null,
        reduceMs: arm?.reduce_ms ?? null,
        reduceDoneFromT0Ms: arm?.reduce_done_from_t0_ms ?? null,
        llmSendFromT0Ms: arm?.llm_send_from_t0_ms ?? null,
        llmMs: arm?.llm_ms ?? null,
        answerFromT0Ms: arm?.answer_from_t0_ms ?? arm?.latency_ms ?? null,
        tokensReceived: arm?.tokens_received ?? null,
        tokensReducedTo: arm?.tokens_reduced_to ?? null,
        tokensCut: arm?.tokens_cut ?? null,
        processingSpeedTokS: arm?.processing_speed_tok_s ?? null,
        compressionRatio: arm?.compression_ratio ?? null,
        costClaudeUsd: arm?.cost_claude_usd ?? null,
        costGroqUsd: arm?.cost_groq_usd ?? null,
      };
    });
    this.session.addAssistant({
      content,
      methodId: methodId ?? undefined,
      mode: "context",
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
    return campaignMethodsForTurn(
      this.assigned()?.methodIds,
      this.goldDone(),
      this.assigned()?.seed || "elm",
      cap,
    );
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
