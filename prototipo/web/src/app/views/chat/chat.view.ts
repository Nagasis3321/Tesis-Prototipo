import {
  ChangeDetectorRef,
  Component,
  ElementRef,
  NgZone,
  OnInit,
  ViewChild,
  computed,
  inject,
} from "@angular/core";
import { FormsModule } from "@angular/forms";
import { Router, RouterLink } from "@angular/router";
import { ChatService } from "../../chat.service";
import { FALLBACK_CATALOG } from "../../data/fallback-catalog";
import { FALLBACK_PROMPTS } from "../../data/fallback-prompts";
import { PromptModel, PromptsCatalog } from "../../prompt-catalog";
import {
  AnswerLabel,
  CatalogResponse,
  CompareAnswer,
  CompareArmStats,
  CompareChoiceResponse,
  CompareStreamEvent,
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
import { GuidedTourService } from "../../guided-tour/guided-tour.service";
import { ParticipantRememberService } from "../../participant-remember.service";
import { ParticipantSessionStore, SessionOffered } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";
import { LikertScores } from "../../lab.types";
import {
  CANONICAL_COMPARE,
  campaignMethodsForTurn,
  methodExposureCounts,
} from "../../campaign-methods";
import { SUGGESTED_EXTRA } from "../../suggested-queries";
import {
  clientError,
  formatApiError,
  formatErrorForUi,
  parseApiError,
} from "../../error-report";
import { promptAnswered } from "../../prompt-catalog";
import { assignedAnsweredCount, nextAssignedPrompt } from "../../gold-prompt";
import { normalizeRagas } from "../../ragas-normalize";

interface PendingTrial {
  question: string;
  answers: CompareAnswer[];
  conversationId: number | null;
  selected: string[];
}

const PENDING_TRIAL_KEY = "prototipo.pendingTrial";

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
  private router = inject(Router);
  private remember = inject(ParticipantRememberService);
  private guidedTour = inject(GuidedTourService);
  private zone = inject(NgZone);
  private cdr = inject(ChangeDetectorRef);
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
  assigning = false;
  protected readonly assigned = computed(() => this.lab.current()?.assigned ?? null);
  protected readonly askedPrompts = computed(() => {
    const turns = this.session.turns().map((row) => row.question);
    const users = this.session
      .messages()
      .filter((row) => row.role === "user")
      .map((row) => row.content);
    return [...turns, ...users].filter((text) => !!(text || "").trim());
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
    const total = this.goldTotal();
    const fromLab = block ? Math.min(block.currentQueryIndex, block.goldQueryIds.length) : 0;
    const answered = assignedAnsweredCount(
      block?.goldQueryIds,
      (id) => this.lab.goldById(id)?.prompt,
      this.askedPrompts(),
    );
    const ratedTurns = this.session.turns().length;
    return Math.min(total, Math.max(fromLab, answered, ratedTurns));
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
    if (this.goldComplete() || this.lastIsPending() || this.pendingTrial) {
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
  /** performance.now() al abrir el modal A/B/C (para dwell_ms). */
  private modalOpenedAt: number | null = null;
  selected: string[] = [...CANONICAL_COMPARE].slice(0, 3);
  answers: CompareAnswer[] = [];
  /**
   * Compare ya calculado, pero el tester cerró sin elegir A/B/C + Likert.
   * Se reabre sin volver a generar.
   */
  pendingTrial: PendingTrial | null = null;
  loadingOptions = false;
  /** Invalida un compare en vuelo si el tester cierra el modal antes de que termine. */
  private compareGen = 0;
  /** Typewriter: texto objetivo vs lo ya mostrado (deltas llegan en ráfaga). */
  private streamTarget = new Map<AnswerLabel, string>();
  private streamShown = new Map<AnswerLabel, string>();
  private typeTimer: ReturnType<typeof setInterval> | null = null;
  private readonly typeMs = 18;
  private readonly typeStep = 2;
  optionsError = "";
  /** True cuando la API respondió COMPARE_BUSY (cola llena). */
  optionsBusyQueue = false;
  picked: AnswerLabel | "" = "";
  reviewing = false;
  reviewTurnIndex: number | null = null;
  reviewConversationId: number | null = null;
  seedUtilidad = 0;
  seedCompletitud = 0;
  ngOnInit(): void {
    if (this.remember.peekPendingConsent()) {
      void this.router.navigateByUrl("/participante/ficha");
      return;
    }
    this.chatApi.health().subscribe({
      next: (body: unknown) => {
        const llm = (body as { llm?: string })?.llm;
        if (llm === "echo") {
          this.error = formatErrorForUi(clientError("CHAT_API_ECHO_MODE"));
        }
      },
      error: () => (this.error = formatErrorForUi(clientError("CHAT_API_UNREACHABLE"))),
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
          const catByTopic = new Map(data.topics.map((t) => [t.id, t.category]));
          const rawQuestions = data.questions as Array<
            Partial<PromptModel> & { question?: string; topic?: string }
          >;
          this.prompts = {
            ...data,
            questions: rawQuestions.map((q) => ({
              id: q.id ?? "",
              category: q.category || (q.topic ? catByTopic.get(q.topic) ?? "" : ""),
              difficulty: q.difficulty ?? "",
              prompt: q.prompt || q.question || "",
              source: q.source ?? "campaign",
            })),
          };
        }
      },
      error: () => (this.prompts = FALLBACK_PROMPTS),
    });
    void this.bootstrapSession();
    if (globalThis.location?.search.includes("loaders=1")) {
      this.modalOpen = true;
      this.loadingOptions = true;
      this.modalQuestion = "Vista previa de carga";
    }
    this.scrollSoon();
  }

  private async bootstrapSession(): Promise<void> {
    this.session.syncFromLab();
    await this.lab.refreshParticipantSession(this.lab.current()?.id);
    await this.ensureAssignment();
    this.session.syncFromLab();
    await this.restorePendingTrial();
    this.scrollSoon();
  }

  requiredPrompt(): string {
    return nextAssignedPrompt(
      this.assigned()?.goldQueryIds,
      (id) => this.lab.goldById(id)?.prompt,
      this.askedPrompts(),
      this.goldDone(),
    );
  }

  private async ensureAssignment(): Promise<void> {
    const person = this.lab.current();
    if (!person?.consentAt) {
      return;
    }
    if (person.assigned?.goldQueryIds?.length) {
      return;
    }
    this.assigning = true;
    try {
      await this.lab.ensureAssigned();
    } catch {
      this.error = formatErrorForUi(clientError("LAB_ASSIGN_FAILED"));
    } finally {
      this.assigning = false;
    }
  }

  sendGuided(): void {
    if (this.pendingTrial) {
      this.resumePendingChoice();
      return;
    }
    if (this.busy || this.loadingOptions || this.assigning) {
      return;
    }
    const prompt = this.requiredPrompt();
    if (!prompt) {
      return;
    }
    this.draft = prompt;
    this.send();
  }

  openTopics(): void {
    if (this.loadingOptions || this.modalOpen || this.pendingTrial) {
      return;
    }
    this.modelsOpen = false;
    this.selectedTopicId = "";
    this.topicsOpen = true;
  }

  openModels(): void {
    if (this.loadingOptions || this.modalOpen || this.pendingTrial) {
      return;
    }
    this.topicsOpen = false;
    this.modelsOpen = true;
  }

  closeTopics(): void {
    this.topicsOpen = false;
    this.selectedTopicId = "";
  }

  closeModels(): void {
    this.modelsOpen = false;
  }

  canExplore(): boolean {
    return this.goldComplete() && !this.busy && !this.loadingOptions && !this.modalOpen;
  }

  canPickModel(): boolean {
    return (
      !this.busy &&
      !this.loadingOptions &&
      !this.modalOpen &&
      !this.assigning &&
      !this.pendingTrial
    );
  }

  askFromCatalog(prompt: string): void {
    const text = prompt.trim();
    if (!text) {
      return;
    }
    if (this.busy || this.loadingOptions || this.modalOpen || this.assigning || this.pendingTrial) {
      return;
    }
    this.topicsOpen = false;
    this.modelsOpen = false;
    this.selectedTopicId = "";
    this.draft = "";
    this.error = "";
    if (this.awaitingGold() && !promptAnswered(text, this.assignedPrompts())) {
      return;
    }
    if (this.lastIsPending()) {
      this.session.dropTrailingUser();
    }
    this.session.addUser(text);
    this.scrollSoon();
    this.ask(text);
  }

  reviewFromCatalog(prompt: string): void {
    if (this.busy || this.loadingOptions || this.modalOpen) {
      return;
    }
    this.topicsOpen = false;
    this.modelsOpen = false;
    this.selectedTopicId = "";
    this.openReviewByPrompt(prompt);
  }

  retryPending(): void {
    if (this.busy || this.loadingOptions || this.pendingTrial) {
      return;
    }
    if (!this.lastIsPending()) {
      return;
    }
    const last = this.session.messages().at(-1);
    if (!last?.content) {
      return;
    }
    this.ask(last.content);
  }

  /** Reabre A/B/C + Likert sin recalcular (usa pendingTrial o API). */
  resumePendingChoice(): void {
    if (this.busy || this.loadingOptions || this.modalOpen) {
      return;
    }
    if (this.pendingTrial?.answers?.length) {
      this.openStashedTrial(this.pendingTrial);
      return;
    }
    void this.restorePendingTrial(true);
  }

  send(): void {
    if (this.pendingTrial) {
      this.resumePendingChoice();
      return;
    }
    const guided = this.awaitingGold();
    const text = guided ? this.requiredPrompt() : this.draft.trim();
    if (!text || this.busy || this.loadingOptions || this.assigning) {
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

  answeredPair(index: number): boolean {
    const msgs = this.session.messages();
    const msg = msgs[index];
    if (!msg) {
      return false;
    }
    if (msg.role === "user") {
      const next = msgs[index + 1];
      return next?.role === "assistant" && !!next.options?.length && !!next.choice;
    }
    return msg.role === "assistant" && !!msg.options?.length && !!msg.choice;
  }

  openReview(messageIndex: number): void {
    if (this.busy || this.loadingOptions || this.modalOpen || this.lastIsPending()) {
      return;
    }
    if (!this.answeredPair(messageIndex)) {
      return;
    }
    const msgs = this.session.messages();
    let assistantIndex = messageIndex;
    if (msgs[messageIndex]?.role === "user") {
      assistantIndex = messageIndex + 1;
    }
    const turnIndex = this.turnIndexForAssistant(assistantIndex);
    const turn = turnIndex >= 0 ? this.session.turns()[turnIndex] : undefined;
    const assistant = msgs[assistantIndex];
    if (!assistant?.options?.length || !turn) {
      return;
    }
    this.reviewing = true;
    this.reviewTurnIndex = turnIndex;
    this.reviewConversationId = turn.conversationId;
    this.modalQuestion = turn.question;
    this.answers = assistant.options.map((item, order) => ({
      label: item.label,
      order,
      answer: item.answer,
    }));
    this.picked = (assistant.choice || turn.choice || "") as AnswerLabel | "";
    this.seedUtilidad = turn.utilidad || 0;
    this.seedCompletitud = turn.completitud || 0;
    this.optionsError = "";
    this.loadingOptions = false;
    this.modalOpen = true;
    this.syncGuideToUi();
  }

  private openReviewByPrompt(prompt: string): void {
    const msgs = this.session.messages();
    for (let i = 0; i < msgs.length; i++) {
      const row = msgs[i];
      if (row.role !== "user" || !promptAnswered(row.content, [prompt])) {
        continue;
      }
      if (this.answeredPair(i)) {
        this.openReview(i);
        return;
      }
    }
  }

  closeModal(): void {
    this.compareGen += 1;
    this.stopTypewriter(true);
    // Si ya había respuestas listas y no confirmó, guardar para reabrir sin recalcular.
    if (!this.reviewing) {
      this.stashPendingTrialFromModal();
    }
    this.modalOpen = false;
    this.resetModal();
    this.syncGuideToUi();
  }

  generateOptions(): void {
    const question = this.modalQuestion.trim();
    if (!question || this.selected.length < 1) {
      this.optionsError = formatErrorForUi(clientError("CHAT_OPTIONS_EMPTY_QUERY_UI"));
      return;
    }
    this.ask(question);
  }

  private ask(question: string): void {
    this.reviewing = false;
    this.reviewTurnIndex = null;
    this.reviewConversationId = null;
    this.seedUtilidad = 0;
    this.seedCompletitud = 0;
    this.modalQuestion = question;
    this.selected = this.campaignMethods();
    const techniques = this.selected.slice(0, Math.min(3, this.catalog.max_parallel || 3));
    const labels: AnswerLabel[] = ["A", "B", "C"].slice(0, techniques.length) as AnswerLabel[];
    // Slots A/B/C listos: el SSE + typewriter van llenando cada brazo.
    this.stopTypewriter(true);
    this.answers = labels.map((label, order) => ({ label, order, answer: "" }));
    this.picked = "";
    this.optionsError = "";
    this.optionsBusyQueue = false;
    this.loadingOptions = true;
    this.modalOpen = true;
    const gen = ++this.compareGen;
    this.syncGuideToUi();
    const history = this.session.historyPayload().slice(0, -1);
    let simpleReply = "";
    let sawContextAnswers = false;
    const onEvent = (ev: CompareStreamEvent) => {
      // fetch corre fuera de NgZone: sin esto la UI no pinta deltas a medida que llegan.
      this.zone.run(() => {
        if (gen !== this.compareGen) {
          return;
        }
        if (ev.event === "answer_delta") {
          const label = ev.data.label;
          const delta = ev.data.delta || "";
          if (!label || !delta) {
            return;
          }
          sawContextAnswers = true;
          this.enqueueType(label, delta);
          return;
        }
        if (ev.event === "answer_done") {
          const label = ev.data.label;
          const answer = ev.data.answer || "";
          if (!label) {
            return;
          }
          if (answer) {
            sawContextAnswers = true;
          }
          this.finishType(label, answer);
          return;
        }
        if (ev.event === "meta") {
          if (ev.data.conversation_id != null) {
            this.session.setConversationId(ev.data.conversation_id);
          }
          if (ev.data.mode === "simple") {
            simpleReply = ev.data.reply || "";
          }
          return;
        }
        if (ev.event === "error") {
          const code = String((ev.data as { code?: string }).code || "").trim();
          const msg = String(ev.data.message || "").trim();
          this.optionsBusyQueue =
            code === "COMPARE_BUSY" || this.isCompareBusyMessage(msg);
          if (this.optionsBusyQueue) {
            this.optionsError = formatErrorForUi(clientError("COMPARE_BUSY"));
            this.answers = [];
          } else {
            this.optionsError =
              msg || formatErrorForUi(clientError("CHAT_GENERATION_FAILED"));
          }
        }
      });
    };
    void this.chatApi
      .compareStream(
        question,
        techniques,
        history,
        // Cada compare gold necesita su propio cid: si se reusa, blind/arms/RAGAS
        // de preguntas distintas se pisan y el resumen puede perder B/C.
        null,
        this.lab.current()?.id ?? null,
        onEvent,
      )
      .then(() => {
        this.zone.run(() => {
          if (gen !== this.compareGen) {
            return;
          }
          const wrapUp = () => {
            if (gen !== this.compareGen) {
              return;
            }
            this.loadingOptions = false;
            if (simpleReply && !sawContextAnswers) {
              this.clearPendingTrial();
              this.commitSimple(simpleReply);
              return;
            }
            this.answers = this.normalizeAnswerSlots(
              this.answers.filter((item) => (item.answer || "").trim()),
            );
            if (!this.answers.length) {
              this.optionsError =
                this.optionsError ||
                formatErrorForUi(clientError("CHAT_GENERATION_FAILED"));
              this.openChoiceModal();
              return;
            }
            this.stashPendingTrialFromModal();
            this.openChoiceModal();
            this.cdr.detectChanges();
            this.syncGuideToUi();
          };
          // Esperá a que el typewriter termine de volcar el buffer.
          this.flushTypewriter().then(wrapUp);
        });
      })
      .catch((err: unknown) => {
        this.zone.run(() => {
          if (gen !== this.compareGen) {
            return;
          }
          this.stopTypewriter(true);
          this.loadingOptions = false;
          const parsed = parseApiError(err);
          if (
            parsed.code === "COMPARE_BUSY" ||
            this.isCompareBusyMessage(parsed.message)
          ) {
            this.optionsBusyQueue = true;
            this.optionsError = formatErrorForUi(
              parsed.code === "COMPARE_BUSY"
                ? parsed
                : clientError("COMPARE_BUSY"),
            );
            // Sin slots vacíos: el modal muestra el estado de cola llena + Reintentar.
            this.answers = [];
          } else {
            this.optionsBusyQueue = false;
            this.optionsError =
              formatApiError(err) ||
              (err as { message?: string })?.message ||
              formatErrorForUi(clientError("CHAT_GENERATION_FAILED"));
            this.answers = this.normalizeAnswerSlots(
              this.answers.filter((item) => (item.answer || "").trim()),
            );
          }
          this.openChoiceModal();
          this.cdr.detectChanges();
        });
      });
  }

  private isCompareBusyMessage(message: string): boolean {
    const m = (message || "").toLowerCase();
    return m.includes("compare_busy") || m.includes("mucha demanda") || m.includes("unos minutos");
  }

  private enqueueType(label: AnswerLabel, delta: string): void {
    const target = (this.streamTarget.get(label) || "") + delta;
    this.streamTarget.set(label, target);
    if (!this.streamShown.has(label)) {
      this.streamShown.set(label, "");
    }
    this.ensureTypewriter();
  }

  private finishType(label: AnswerLabel, answer: string): void {
    const finalText = answer || this.streamTarget.get(label) || "";
    this.streamTarget.set(label, finalText);
    this.ensureTypewriter();
  }

  private ensureTypewriter(): void {
    if (this.typeTimer != null) {
      return;
    }
    this.typeTimer = setInterval(() => this.tickTypewriter(), this.typeMs);
  }

  private tickTypewriter(): void {
    let pending = false;
    for (const [label, target] of this.streamTarget) {
      const shown = this.streamShown.get(label) || "";
      if (shown.length >= target.length) {
        continue;
      }
      pending = true;
      const next = target.slice(0, Math.min(target.length, shown.length + this.typeStep));
      this.streamShown.set(label, next);
      this.patchStreamAnswer(label, () => next);
    }
    if (!pending && this.typeTimer != null && !this.loadingOptions) {
      this.stopTypewriter(false);
    }
  }

  private flushTypewriter(): Promise<void> {
    return new Promise((resolve) => {
      const finish = () => {
        for (const [label, target] of this.streamTarget) {
          this.streamShown.set(label, target);
          this.patchStreamAnswer(label, () => target);
        }
        this.stopTypewriter(false);
        resolve();
      };
      // Si ya está al día, resolvé ya; si no, acelerá el step hasta vaciar.
      let guard = 0;
      const pump = () => {
        guard += 1;
        let pending = false;
        for (const [label, target] of this.streamTarget) {
          const shown = this.streamShown.get(label) || "";
          if (shown.length < target.length) {
            pending = true;
            const next = target.slice(
              0,
              Math.min(target.length, shown.length + Math.max(8, this.typeStep * 4)),
            );
            this.streamShown.set(label, next);
            this.patchStreamAnswer(label, () => next);
          }
        }
        if (!pending || guard > 400) {
          finish();
          return;
        }
        window.setTimeout(pump, this.typeMs);
      };
      pump();
    });
  }

  private stopTypewriter(reset: boolean): void {
    if (this.typeTimer != null) {
      clearInterval(this.typeTimer);
      this.typeTimer = null;
    }
    if (reset) {
      this.streamTarget.clear();
      this.streamShown.clear();
    }
  }

  private patchStreamAnswer(
    label: AnswerLabel,
    next: (prev: string) => string,
  ): void {
    const idx = this.answers.findIndex((item) => item.label === label);
    if (idx < 0) {
      this.answers = [
        ...this.answers,
        { label, order: this.answers.length, answer: next("") },
      ];
      this.cdr.detectChanges();
      return;
    }
    const copy = this.answers.slice();
    copy[idx] = { ...copy[idx], answer: next(copy[idx].answer || "") };
    this.answers = copy;
    this.cdr.detectChanges();
  }

  private commitSimple(reply: string): void {
    this.session.addAssistant({
      content: displayAnswer(reply),
      mode: "simple",
    });
    this.modalOpen = false;
    this.resetModal(false);
    this.scrollSoon();
  }

  onPick(label: AnswerLabel): void {
    this.picked = label;
  }

  onConfirm(rating: TrialRating): void {
    const chosen = this.answers.find((item) => item.label === rating.choice);
    if (!chosen || !this.modalOpen) {
      return;
    }
    this.clearPendingTrial();
    const reviewing = this.reviewing;
    const conv =
      reviewing && this.reviewConversationId != null
        ? this.reviewConversationId
        : this.session.conversationId();
    const scores = this.toScores(rating);
    const likertExtra = {
      query: this.modalQuestion || this.session.turns().at(-1)?.question || "",
      conversationId: conv,
    };
    const answers = this.answers.map((item) => ({ ...item }));
    const fallbackReveal = Object.fromEntries(
      answers.map((item, i) => [item.label, this.selected[i] || ""]),
    );
    const methodId =
      (reviewing ? this.reviewWinner(rating.choice) : "") ||
      this.selected[rating.choice.charCodeAt(0) - 65] ||
      this.selected[0] ||
      null;
    const turnIndex =
      reviewing && this.reviewTurnIndex != null
        ? this.reviewTurnIndex
        : this.session.turns().length;
    if (reviewing) {
      this.commitReview(chosen, methodId, scores, fallbackReveal, []);
    } else {
      this.commitChoice(chosen, methodId, scores, fallbackReveal, []);
    }
    const dwellMs =
      this.modalOpenedAt != null && typeof performance !== "undefined"
        ? Math.max(0, Math.round(performance.now() - this.modalOpenedAt))
        : null;
    this.chatApi
      .choose(conv, rating.choice, this.lab.current()?.id ?? null, {
        dwellMs,
        clientRttMs: this.chatApi.lastClientRttMs,
      })
      .subscribe({
      next: (out: unknown) => {
        const data = out as CompareChoiceResponse;
        this.patchCommittedChoice(
          turnIndex,
          answers,
          data.technique_id,
          scores,
          data.reveal ?? fallbackReveal,
          data.arms ?? [],
        );
        this.lab.saveLikert(scores, likertExtra);
      },
      error: () => {
        if (methodId) {
          this.lab.saveCompare(rating.choice, methodId, methodId, conv);
        }
        this.lab.saveLikert(scores, likertExtra);
      },
    });
  }

  onComposerKey(event: KeyboardEvent): void {
    if (this.awaitingGold() || this.pendingTrial) {
      event.preventDefault();
      return;
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      this.send();
    }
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
    const answers = this.normalizeAnswerSlots(this.answers);
    const picked =
      answers.find((item) => item.label === chosen.label) ||
      answers.find((item) => item.answer === chosen.answer) ||
      answers[0];
    if (!picked) {
      return;
    }
    const content = displayAnswer(picked.answer);
    const options = this.offeredOptions(answers, picked.label, methodId, reveal, arms);
    this.session.addAssistant({
      content,
      methodId: methodId ?? undefined,
      mode: "context",
      options: answers.map((item) => ({ ...item, answer: displayAnswer(item.answer) })),
      choice: picked.label,
      optionsOpen: false,
    });
    this.session.addTurn({
      question: this.modalQuestion,
      answer: content,
      choice: picked.label,
      methodId,
      conversationId: this.session.conversationId(),
      at: new Date().toISOString(),
      utilidad: scores.utilidad,
      completitud: scores.completitud,
      options,
    });
    this.busy = false;
    this.modalOpen = false;
    this.resetModal(false);
    this.scrollSoon();
  }

  private commitReview(
    chosen: CompareAnswer,
    methodId: string | null,
    scores: LikertScores,
    reveal: Record<string, string> = {},
    arms: CompareArmStats[] = [],
  ): void {
    const turnIndex = this.reviewTurnIndex;
    if (turnIndex == null) {
      this.commitChoice(chosen, methodId, scores, reveal, arms);
      return;
    }
    this.applyCommittedChoice(
      turnIndex,
      this.answers,
      chosen,
      methodId,
      scores,
      reveal,
      arms,
    );
    this.busy = false;
    this.modalOpen = false;
    this.resetModal();
  }

  private patchCommittedChoice(
    turnIndex: number,
    answers: CompareAnswer[],
    methodId: string | null,
    scores: LikertScores,
    reveal: Record<string, string>,
    arms: CompareArmStats[],
  ): void {
    const turn = this.session.turns()[turnIndex];
    if (!turn) {
      return;
    }
    const chosen = answers.find((item) => item.label === turn.choice);
    if (!chosen) {
      return;
    }
    this.applyCommittedChoice(turnIndex, answers, chosen, methodId, scores, reveal, arms);
  }

  private applyCommittedChoice(
    turnIndex: number,
    answers: CompareAnswer[],
    chosen: CompareAnswer,
    methodId: string | null,
    scores: LikertScores,
    reveal: Record<string, string>,
    arms: CompareArmStats[],
  ): void {
    const normalized = this.normalizeAnswerSlots(answers);
    const picked =
      normalized.find((item) => item.label === chosen.label) ||
      normalized.find((item) => item.answer === chosen.answer) ||
      normalized[0];
    if (!picked) {
      return;
    }
    const content = displayAnswer(picked.answer);
    const existing = this.session.turns()[turnIndex]?.options || [];
    const options = this.offeredOptions(
      normalized,
      picked.label,
      methodId,
      reveal,
      arms,
      existing,
    );
    this.session.updateTurn(turnIndex, {
      answer: content,
      choice: picked.label,
      methodId,
      utilidad: scores.utilidad,
      completitud: scores.completitud,
      options,
    });
    const assistantIndex = this.assistantIndexForTurn(turnIndex);
    if (assistantIndex >= 0) {
      this.session.updateAssistantAt(assistantIndex, {
        content,
        methodId: methodId ?? undefined,
        choice: picked.label,
        options: normalized.map((item) => ({ ...item, answer: displayAnswer(item.answer) })),
        optionsOpen: false,
      });
    }
  }

  /** Garantiza letras A/B/C únicas; si ya venían bien, solo ordena. */
  private normalizeAnswerSlots(answers: CompareAnswer[]): CompareAnswer[] {
    const labels: AnswerLabel[] = ["A", "B", "C"];
    const slice = answers
      .filter((item) => (item.answer || "").trim())
      .slice(0, 3)
      .map((item) => ({ ...item, answer: item.answer || "" }));
    const unique = new Set(
      slice
        .map((item) => (item.label || "").trim().toUpperCase())
        .filter((lab): lab is AnswerLabel => lab === "A" || lab === "B" || lab === "C"),
    );
    if (unique.size === slice.length) {
      return [...slice]
        .sort((a, b) => String(a.label).localeCompare(String(b.label)))
        .map((item, order) => ({ ...item, label: labels[order] || item.label, order }));
    }
    return slice.map((item, order) => ({
      ...item,
      label: labels[order] || "A",
      order,
    }));
  }

  private offeredOptions(
    answers: CompareAnswer[],
    chosenLabel: string,
    methodId: string | null,
    reveal: Record<string, string>,
    arms: CompareArmStats[],
    existing: SessionOffered[] = [],
  ): SessionOffered[] {
    const byLabel = new Map(arms.map((arm) => [arm.label, arm]));
    return answers.map((item, index) => {
      const arm = byLabel.get(item.label) || arms[index];
      const prior =
        existing.find((row) => row.label === item.label) ||
        existing[index];
      return {
        label: item.label,
        answer: displayAnswer(item.answer),
        methodId:
          arm?.technique_id ||
          reveal[item.label] ||
          prior?.methodId ||
          (item.label === chosenLabel ? methodId : null) ||
          this.selected[index] ||
          null,
        ragas: normalizeRagas(arm?.ragas ?? prior?.ragas ?? null),
        tokensIn: arm?.tokens_in ?? prior?.tokensIn ?? null,
        tokensOut: arm?.tokens_out ?? prior?.tokensOut ?? null,
        latencyMs: arm?.latency_ms ?? prior?.latencyMs ?? null,
        retrieveMs: arm?.retrieve_ms ?? prior?.retrieveMs ?? null,
        reduceMs: arm?.reduce_ms ?? prior?.reduceMs ?? null,
        reduceDoneFromT0Ms: arm?.reduce_done_from_t0_ms ?? prior?.reduceDoneFromT0Ms ?? null,
        llmSendFromT0Ms: arm?.llm_send_from_t0_ms ?? prior?.llmSendFromT0Ms ?? null,
        llmMs: arm?.llm_ms ?? prior?.llmMs ?? null,
        answerFromT0Ms: arm?.answer_from_t0_ms ?? prior?.answerFromT0Ms ?? prior?.latencyMs ?? null,
        tokensReceived: arm?.tokens_received ?? prior?.tokensReceived ?? null,
        tokensReducedTo: arm?.tokens_reduced_to ?? prior?.tokensReducedTo ?? null,
        tokensCut: arm?.tokens_cut ?? prior?.tokensCut ?? null,
        processingSpeedTokS: arm?.processing_speed_tok_s ?? prior?.processingSpeedTokS ?? null,
        compressionRatio: arm?.compression_ratio ?? prior?.compressionRatio ?? null,
        costClaudeUsd: arm?.cost_claude_usd ?? prior?.costClaudeUsd ?? null,
        costGroqUsd: arm?.cost_groq_usd ?? prior?.costGroqUsd ?? null,
        retrievedContext:
          arm?.retrieved_context ?? prior?.retrievedContext ?? null,
        compressedContextRaw:
          arm?.compressed_context_raw ?? prior?.compressedContextRaw ?? null,
        compressedContext:
          arm?.compressed_context ?? prior?.compressedContext ?? null,
        focusWarnings: arm?.focus_warnings ?? prior?.focusWarnings ?? null,
      };
    });
  }

  private reviewWinner(label: AnswerLabel): string {
    const turn = this.reviewTurnIndex != null ? this.session.turns()[this.reviewTurnIndex] : undefined;
    const fromTurn = turn?.options?.find((row) => row.label === label)?.methodId;
    if (fromTurn) {
      return fromTurn;
    }
    return "";
  }

  private turnIndexForAssistant(messageIndex: number): number {
    let n = -1;
    const msgs = this.session.messages();
    for (let i = 0; i <= messageIndex && i < msgs.length; i++) {
      const row = msgs[i];
      if (row.role === "assistant" && row.options?.length) {
        n += 1;
      }
    }
    return n;
  }

  private assistantIndexForTurn(turnIndex: number): number {
    let n = -1;
    const msgs = this.session.messages();
    for (let i = 0; i < msgs.length; i++) {
      const row = msgs[i];
      if (row.role === "assistant" && row.options?.length) {
        n += 1;
        if (n === turnIndex) {
          return i;
        }
      }
    }
    return -1;
  }

  private openChoiceModal(): void {
    this.modalOpen = true;
    this.modalOpenedAt =
      typeof performance !== "undefined" ? performance.now() : Date.now();
  }

  private stashPendingTrialFromModal(): void {
    const answers = this.answers
      .filter((item) => (item.answer || "").trim())
      .map((item, order) => ({
        label: item.label,
        order: item.order ?? order,
        answer: item.answer,
      }));
    const question = this.modalQuestion.trim();
    if (!answers.length || !question) {
      return;
    }
    this.pendingTrial = {
      question,
      answers,
      conversationId: this.session.conversationId(),
      selected: [...this.selected],
    };
    this.persistPendingTrial();
  }

  private openStashedTrial(trial: PendingTrial): void {
    this.reviewing = false;
    this.reviewTurnIndex = null;
    this.reviewConversationId = trial.conversationId;
    this.modalQuestion = trial.question;
    this.answers = this.normalizeAnswerSlots(
      trial.answers.map((item, order) => ({
        label: item.label,
        order: item.order ?? order,
        answer: item.answer,
      })),
    );
    this.selected = trial.selected?.length ? [...trial.selected] : this.campaignMethods();
    this.picked = "";
    this.seedUtilidad = 0;
    this.seedCompletitud = 0;
    this.optionsError = "";
    this.optionsBusyQueue = false;
    this.loadingOptions = false;
    if (trial.conversationId != null) {
      this.session.setConversationId(trial.conversationId);
    }
    this.openChoiceModal();
    this.syncGuideToUi();
  }

  private clearPendingTrial(): void {
    this.pendingTrial = null;
    try {
      sessionStorage.removeItem(PENDING_TRIAL_KEY);
    } catch {
      /* ignore */
    }
  }

  private persistPendingTrial(): void {
    if (!this.pendingTrial) {
      return;
    }
    try {
      sessionStorage.setItem(
        PENDING_TRIAL_KEY,
        JSON.stringify({
          ...this.pendingTrial,
          participantId: this.lab.current()?.id || this.session.participantId() || "",
        }),
      );
    } catch {
      /* ignore */
    }
  }

  private async restorePendingTrial(forceOpen = false): Promise<void> {
    // 1) Cache local
    try {
      const raw = sessionStorage.getItem(PENDING_TRIAL_KEY);
      if (raw) {
        const snap = JSON.parse(raw) as PendingTrial & { participantId?: string };
        const pid = this.lab.current()?.id || this.session.participantId() || "";
        if (
          snap?.question &&
          Array.isArray(snap.answers) &&
          snap.answers.length &&
          (!snap.participantId || !pid || snap.participantId === pid)
        ) {
          this.pendingTrial = {
            question: snap.question,
            answers: snap.answers,
            conversationId: snap.conversationId ?? null,
            selected: Array.isArray(snap.selected) ? snap.selected : [],
          };
          if (forceOpen || this.lastIsPending()) {
            this.openStashedTrial(this.pendingTrial);
            return;
          }
        }
      }
    } catch {
      /* ignore */
    }

    // 2) API: pending_blind de la conversación actual (sin recalcular).
    if (!this.lastIsPending() && !forceOpen) {
      return;
    }
    const cid = this.session.conversationId();
    if (cid == null) {
      return;
    }
    const pid = this.lab.current()?.id || this.session.participantId() || null;
    try {
      const body = await new Promise<{
        conversation_id: number | null;
        question: string;
        answers: CompareAnswer[];
      } | null>((resolve) => {
        this.chatApi.pendingCompare(cid, pid).subscribe({
          next: (row) => resolve(row),
          error: () => resolve(null),
        });
      });
      if (!body?.answers?.length || !body.question) {
        return;
      }
      this.pendingTrial = {
        question: body.question,
        answers: body.answers.map((item, order) => ({
          label: item.label,
          order: item.order ?? order,
          answer: item.answer,
        })),
        conversationId: body.conversation_id ?? cid,
        selected: this.campaignMethods(),
      };
      this.persistPendingTrial();
      if (forceOpen || this.lastIsPending()) {
        this.openStashedTrial(this.pendingTrial);
      }
    } catch {
      /* ignore */
    }
  }

  private resetModal(clearQuestion = true): void {
    this.modalOpenedAt = null;
    if (clearQuestion) {
      this.modalQuestion = "";
    }
    this.answers = [];
    this.picked = "";
    this.optionsError = "";
    this.optionsBusyQueue = false;
    this.loadingOptions = false;
    this.reviewing = false;
    this.reviewTurnIndex = null;
    this.reviewConversationId = null;
    this.seedUtilidad = 0;
    this.seedCompletitud = 0;
  }

  private campaignMethods(): string[] {
    const cap = this.catalog.max_parallel || 3;
    const pool = this.assigned()?.methodIds?.length
      ? this.assigned()!.methodIds
      : [...CANONICAL_COMPARE];
    const traces = this.lab.state().traces;
    const pid = this.lab.current()?.id;
    return campaignMethodsForTurn(
      this.assigned()?.methodIds,
      this.goldDone(),
      this.assigned()?.seed || "elm",
      cap,
      methodExposureCounts(traces, pool, pid),
      methodExposureCounts(traces, pool),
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

  /** Si la guía está abierta, rearmá pasos según lo visible (modal, asignada, etc.). */
  private syncGuideToUi(): void {
    if (!this.guidedTour.active()) {
      return;
    }
    const view = this.guidedTour.viewId();
    if (view !== "chat" && view !== "modal") {
      return;
    }
    queueMicrotask(() => {
      this.guidedTour.rebuildSteps(this.modalOpen ? "modal" : "chat");
      if (this.modalOpen && this.guidedTour.active()) {
        const steps = this.guidedTour.steps();
        const idx = steps.findIndex((s) => s.target === "options");
        if (idx >= 0) {
          this.guidedTour.goToStep(idx);
        }
      }
    });
  }
}
















