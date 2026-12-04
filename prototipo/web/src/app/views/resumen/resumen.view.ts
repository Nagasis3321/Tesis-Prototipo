import { Component, OnDestroy, OnInit, computed, effect, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { RouterLink } from "@angular/router";
import { ChatService } from "../../chat.service";
import { AnswerRichTextComponent } from "../../components/answer-rich-text/answer-rich-text.component";
import { AuditStatsModalComponent } from "../../components/audit-stats-modal/audit-stats-modal.component";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { TipComponent } from "../../components/tip/tip.component";
import { TIPS } from "../../metric-tips";
import {
  RagasRadarComponent,
  RagasRadarSeries,
  seriesSlot as optionSlot,
} from "../../components/ragas-radar/ragas-radar.component";
import { LabStore } from "../../lab.store";
import { TraceRow } from "../../lab.types";
import {
  ParticipantSessionStore,
  SessionOffered,
  SessionTurn,
} from "../../participant-session.store";
import { mergeSessionTurns, turnsFromTraces as turnsFromTraceRows } from "../../session-from-traces";
import { displayAnswer } from "../../text-display";
import { methodLabel, methodShortLabel } from "../../method-label";
import { campaignMethodsForTurn, methodFitsCompression } from "../../campaign-methods";
import { AspectWinners, winnersForOptions } from "../../metric-winners";
import { normalizeRagas, ragasMetric } from "../../ragas-normalize";

interface QueryEntry {
  index: number;
  title: string;
  choice: string;
  when: string;
  methods: string[];
  methodShort: string[];
}

@Component({
  selector: "app-resumen-view",
  standalone: true,
  imports: [
    PageFrameComponent,
    RouterLink,
    FormsModule,
    ParticipantProgressComponent,
    AnswerRichTextComponent,
    RagasRadarComponent,
    AuditStatsModalComponent,
    TipComponent,
  ],
  templateUrl: "./resumen.view.html",
  styleUrl: "./resumen.view.css",
})
export class ResumenViewComponent implements OnInit, OnDestroy {
  protected readonly tips = TIPS;
  protected readonly lab = inject(LabStore);
  protected readonly session = inject(ParticipantSessionStore);
  private readonly chatApi = inject(ChatService);
  protected readonly displayAnswer = displayAnswer;
  protected readonly methodLabel = methodLabel;
  protected readonly methodShortLabel = methodShortLabel;
  protected readonly seriesSlot = optionSlot;
  protected statsOpen = false;
  protected statsIndex = 0;
  protected statsTurn: SessionTurn | null = null;
  protected readonly selectedIndex = signal(0);
  protected readonly queryFilter = signal("");
  /** Sección de opciones A/B/C expandida (independiente del gráfico). */
  protected readonly optionsExpanded = signal(true);
  /** Sección de gráfico / info RAGAS expandida. */
  protected readonly chartExpanded = signal(false);
  /** Índice 0-based de Vista 1/2/3 en el radar. */
  protected readonly radarVista = signal(0);
  protected readonly vistasOpen = signal(false);
  protected readonly ragasBusy = signal(false);
  protected readonly ragasBusyId = signal<number | null>(null);
  /** conversationIds encolados para cálculo forzado (FIFO, uno a la vez). */
  protected readonly ragasQueued = signal<number[]>([]);
  /** Bump para forzar recálculo de items/radar tras aplicar scores. */
  private readonly ragasTick = signal(0);
  private ragasTimer: ReturnType<typeof setInterval> | null = null;
  private ragasTries = 0;
  private ragasPumping = false;
  private vistaTurnKey = "";

  constructor() {
    effect(() => {
      const turn = this.current();
      const idx = this.selectedIndex();
      const key = `${idx}:${turn?.conversationId ?? turn?.question ?? ""}`;
      if (key === this.vistaTurnKey) {
        return;
      }
      this.vistaTurnKey = key;
      this.vistasOpen.set(false);
      if (!turn) {
        this.radarVista.set(0);
        return;
      }
      const opts = this.optionsOf(turn);
      const chosen = turn.choice
        ? opts.findIndex((opt) => opt.label === turn.choice)
        : -1;
      this.radarVista.set(chosen >= 0 ? chosen : 0);
    });
  }

  protected readonly items = computed((): SessionTurn[] => {
    this.ragasTick();
    const pid = this.lab.current()?.id;
    const fromDb = turnsFromTraceRows(this.lab.state().traces, pid);
    const merged = mergeSessionTurns(this.session.turns(), fromDb);
    return merged.map((turn, index) => this.enrichTurn(turn, index));
  });

  protected readonly current = computed((): SessionTurn | null => {
    const rows = this.items();
    if (!rows.length) {
      return null;
    }
    const index = Math.min(this.selectedIndex(), rows.length - 1);
    return rows[index];
  });

  protected readonly currentWinners = computed((): Map<string, AspectWinners> => {
    const turn = this.current();
    if (!turn) {
      return new Map();
    }
    return winnersForOptions(this.optionsOf(turn));
  });

  /** Técnicas distintas vistas en toda la sesión (prueba de rotación). */
  protected readonly sessionMethods = computed((): string[] => {
    const ids = new Set<string>();
    for (const turn of this.items()) {
      for (const id of this.methodsOf(turn)) {
        ids.add(id);
      }
    }
    return [...ids].sort((a, b) => methodLabel(a).localeCompare(methodLabel(b), "es"));
  });

  /** Aviso solo si hay consultas y alguna opción aún no tiene RAGAS ready. */
  protected readonly ragasUnavailable = computed((): boolean => {
    const rows = this.items();
    if (!rows.length) {
      return false;
    }
    return rows.some((turn) =>
      this.optionsOf(turn).some((opt) => {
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
  });

  protected readonly filteredEntries = computed((): QueryEntry[] => {
    const needle = this.normalize(this.queryFilter());
    return this.items()
      .map((turn, index) => {
        const methods = this.methodsOf(turn);
        return {
          index,
          title: this.questionTitle(turn.question),
          choice: turn.choice || "",
          when: this.formatWhen(turn.at),
          methods,
          methodShort: methods.map((id) => methodShortLabel(id)),
        };
      })
      .filter((entry) => !needle || this.normalize(entry.title).includes(needle));
  });

  setQueryFilter(value: string): void {
    this.queryFilter.set(value);
  }

  toggleOptionsExpanded(): void {
    this.optionsExpanded.update((open) => !open);
  }

  toggleChartExpanded(): void {
    this.chartExpanded.update((open) => !open);
  }

  /** Encola el cálculo; si hay varios, se procesan uno por uno en orden. */
  forceRagas(turn: SessionTurn): void {
    const cid = turn.conversationId;
    if (cid == null) {
      return;
    }
    const queued = this.ragasQueued();
    const running = this.ragasBusyId();
    if (queued.includes(cid) || running === cid) {
      return;
    }
    this.ragasQueued.set([...queued, cid]);
    this.pumpRagasQueue();
  }

  protected ragasButtonLabel(turn: SessionTurn): string {
    const cid = turn.conversationId;
    if (cid == null) {
      return "Calcular ragas";
    }
    if (this.ragasBusyId() === cid) {
      return "Calculando RAGAS…";
    }
    const pos = this.ragasQueued().indexOf(cid);
    if (pos >= 0) {
      return `En cola (${pos + 1})`;
    }
    return "Calcular ragas";
  }

  protected ragasButtonDisabled(turn: SessionTurn): boolean {
    const cid = turn.conversationId;
    if (cid == null) {
      return true;
    }
    return this.ragasBusyId() === cid || this.ragasQueued().includes(cid);
  }

  private pumpRagasQueue(): void {
    if (this.ragasPumping || this.ragasBusy()) {
      return;
    }
    const queue = this.ragasQueued();
    if (!queue.length) {
      return;
    }
    const cid = queue[0];
    this.ragasQueued.set(queue.slice(1));
    this.ragasPumping = true;
    this.ragasBusy.set(true);
    this.ragasBusyId.set(cid);

    this.chatApi.forceCompareRagas(cid).subscribe({
      next: (payload) => {
        const arms = payload.arms ?? [];
        this.session.applyRagasForConversation(cid, arms);
        this.ragasTick.update((n) => n + 1);
        const finish = () => {
          // Reaplica por si el refresh de lab pisó scores pending viejos.
          this.session.applyRagasForConversation(cid, arms);
          this.session.syncFromLab();
          this.session.applyRagasForConversation(cid, arms);
          this.ragasTick.update((n) => n + 1);
          this.ragasBusy.set(false);
          this.ragasBusyId.set(null);
          this.ragasPumping = false;
          this.pumpRagasQueue();
        };
        this.lab.refresh();
        void this.lab
          .refreshParticipantSession(this.lab.current()?.id)
          .then(finish)
          .catch(finish);
      },
      error: () => {
        this.ragasBusy.set(false);
        this.ragasBusyId.set(null);
        this.ragasPumping = false;
        this.pumpRagasQueue();
      },
    });
  }

  ngOnInit(): void {
    this.lab.refresh();
    void this.lab.refreshParticipantSession(this.lab.current()?.id).then(() => {
      this.session.syncFromLab();
      this.refreshRagas();
    });
    // 8 s: GET ragas es solo lectura; el sweeper/enqueue puntúa en background.
    this.ragasTimer = setInterval(() => this.refreshRagas(), 8000);
  }

  ngOnDestroy(): void {
    if (this.ragasTimer) {
      clearInterval(this.ragasTimer);
      this.ragasTimer = null;
    }
  }

  private refreshRagas(): void {
    // ~8 min de ventana (60 × 8 s). Un tick = un intento batch de ids pending.
    if (this.ragasTries >= 60) {
      if (this.ragasTimer) {
        clearInterval(this.ragasTimer);
        this.ragasTimer = null;
      }
      return;
    }
    if (!this.session.ragasPending()) {
      if (this.ragasTimer) {
        clearInterval(this.ragasTimer);
        this.ragasTimer = null;
      }
      return;
    }
    const ids = [
      ...new Set(
        [
          ...this.session.turns().map((turn) => turn.conversationId),
          ...this.items().map((turn) => turn.conversationId),
          this.session.conversationId(),
        ].filter((id): id is number => id != null),
      ),
    ];
    if (!ids.length) {
      const fallback = this.session.conversationId();
      if (fallback != null) {
        ids.push(fallback);
      }
    }
    if (!ids.length) {
      return;
    }
    this.ragasTries += 1;
    let pending = ids.length;
    for (const id of ids) {
      this.chatApi.compareRagas(id).subscribe({
        next: (payload) => {
          this.session.applyRagas(payload.arms ?? []);
          pending -= 1;
          if (pending <= 0 && !this.session.ragasPending()) {
            if (this.ragasTimer) {
              clearInterval(this.ragasTimer);
              this.ragasTimer = null;
            }
          }
        },
        error: () => {
          pending -= 1;
          /* API vieja o recargando: no gastar el cupo de reintentos de más */
        },
      });
    }
  }

  selectTurn(index: number): void {
    this.selectedIndex.set(index);
  }

  canGoPrev(): boolean {
    return this.selectedIndex() > 0;
  }

  canGoNext(): boolean {
    return this.selectedIndex() < this.items().length - 1;
  }

  goRelative(delta: number): void {
    const next = this.selectedIndex() + delta;
    if (next < 0 || next >= this.items().length) {
      return;
    }
    this.selectTurn(next);
  }

  toggleVistasMenu(): void {
    this.vistasOpen.update((open) => !open);
  }

  setRadarVista(index: number): void {
    this.radarVista.set(Math.max(0, index));
    this.vistasOpen.set(false);
    if (!this.chartExpanded()) {
      this.chartExpanded.set(true);
    }
  }

  shortTitle(question: string): string {
    const title = this.questionTitle(question);
    return title.length > 48 ? `${title.slice(0, 46)}…` : title;
  }

  private questionTitle(question: string): string {
    const raw = (question || "").replace(/\s+/g, " ").trim();
    if (!raw) {
      return "Pregunta sin texto";
    }
    return raw.replace(/^[¿?\s]+/, "").replace(/[?؟]+$/, "").trim() || raw;
  }

  private formatWhen(iso: string | undefined): string {
    if (!iso) {
      return "";
    }
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) {
      return "";
    }
    return date.toLocaleString("es-AR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  private normalize(value: string): string {
    return (value || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim();
  }

  optionsOf(turn: SessionTurn): SessionOffered[] {
    if (turn.options?.length) {
      return turn.options;
    }
    return [
      {
        label: turn.choice || "A",
        answer: turn.answer,
        methodId: turn.methodId,
      },
    ];
  }

  methodsOf(turn: SessionTurn): string[] {
    const ids: string[] = [];
    for (const opt of this.optionsOf(turn)) {
      const id = (opt.methodId || "").trim();
      if (id && !ids.includes(id)) {
        ids.push(id);
      }
    }
    if (!ids.length && turn.methodId) {
      ids.push(turn.methodId);
    }
    return ids;
  }

  openStats(turn: SessionTurn, index: number): void {
    this.statsTurn = turn;
    this.statsIndex = index;
    this.statsOpen = true;
  }

  closeStats(): void {
    this.statsOpen = false;
    this.statsTurn = null;
  }

  radarSeries(turn: SessionTurn): RagasRadarSeries[] {
    return this.optionsOf(turn).map((opt) => ({
      label: opt.label,
      methodId: opt.methodId,
      ragas: opt.ragas ?? null,
      chosen: opt.label === turn.choice,
      answer: opt.answer || turn.answer || "",
      tokensReceived: opt.tokensReceived,
      tokensReducedTo: opt.tokensReducedTo,
      tokensCut: opt.tokensCut,
      compressionRatio: opt.compressionRatio,
      reduceMs: opt.reduceMs,
      llmMs: opt.llmMs,
      latencyMs: opt.latencyMs,
      tokensIn: opt.tokensIn,
      tokensOut: opt.tokensOut,
    }));
  }

  protected isBest(opt: SessionOffered, aspect: keyof AspectWinners): boolean {
    return this.currentWinners().get(opt.label)?.[aspect] === true;
  }

  protected compressionLine(opt: SessionOffered): string {
    const pre = opt.tokensReceived;
    const post = opt.tokensReducedTo;
    if (pre != null && pre > 0 && post != null) {
      const pct = Math.round((1 - post / pre) * 100);
      return `${pct}% recortado`;
    }
    if (opt.compressionRatio != null && !Number.isNaN(opt.compressionRatio)) {
      const pct = Math.round((1 - opt.compressionRatio) * 100);
      return `${pct}% recortado`;
    }
    return "—";
  }

  protected tokensLine(opt: SessionOffered): string {
    const pre = opt.tokensReceived;
    const post = opt.tokensReducedTo;
    if (pre == null && post == null) {
      return "—";
    }
    return `${this.fmtNum(pre)} → ${this.fmtNum(post)} tok`;
  }

  protected ragasLine(opt: SessionOffered): string {
    const ragas = normalizeRagas(opt.ragas);
    if (!ragas || (ragas.status !== "ready" && ragas.status !== "ready_fallback")) {
      if (ragas?.status === "pending" || opt.ragas?.status === "pending") {
        return "Pendiente";
      }
      if (ragas?.status === "skipped" || opt.ragas?.status === "skipped") {
        return "Omitido";
      }
      if (ragas?.status === "error" || opt.ragas?.status === "error") {
        return "Error";
      }
      return "Sin evaluar";
    }
    return `F ${this.fmtRagas(ragasMetric(ragas, "faithfulness"))} · R ${this.fmtRagas(ragasMetric(ragas, "answer_relevancy"))} · P ${this.fmtRagas(ragasMetric(ragas, "context_precision"))}`;
  }

  protected fmtMs(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    if (value >= 1000) {
      return `${(value / 1000).toFixed(2)} s`;
    }
    return `${Math.round(value)} ms`;
  }

  protected fmtNum(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return String(Math.round(value));
  }

  protected fmtUsd(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return `$${value.toFixed(4)}`;
  }

  protected fmtRagas(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return value.toFixed(2);
  }

  private enrichTurn(turn: SessionTurn, index: number): SessionTurn {
    const withWinner = this.enrichFromWinnerTrace(turn);
    return this.fillMissingMethods(withWinner, index);
  }

  /** Completa methodId de A/B/C con trazas del lab y, si hace falta, la terna rotada del turno. */
  private fillMissingMethods(turn: SessionTurn, index: number): SessionTurn {
    const options = this.optionsOf(turn);
    if (!options.length) {
      return turn;
    }
    const byMethod = this.tracesForQuestion(turn.question);
    const inferred = campaignMethodsForTurn(
      this.lab.current()?.assigned?.methodIds,
      index,
      this.lab.current()?.assigned?.seed || this.lab.current()?.id || "elm",
    );

    const used = new Set<string>();
    let changed = false;
    const next = options.map((opt, i) => {
      const slot = Math.max(0, opt.label.charCodeAt(0) - 65);
      const candidates = [
        opt.methodId,
        byMethod.find((row) => (row.compareChoice || "") === opt.label)?.methodId,
        byMethod.find((row) => (row.compareLabel || "") === opt.label)?.methodId,
        inferred[Number.isFinite(slot) ? slot : i],
        ...byMethod.map((row) => row.methodId),
      ];
      let methodId: string | null = null;
      for (const candidate of candidates) {
        const id = (candidate || "").trim();
        if (!id || used.has(id)) {
          continue;
        }
        if (!methodFitsCompression(id, opt.tokensReceived, opt.tokensReducedTo)) {
          continue;
        }
        methodId = id;
        break;
      }
      if (!methodId) {
        methodId = (opt.methodId || "").trim() || null;
      }
      if (!methodId) {
        return opt;
      }
      if (methodId !== opt.methodId) {
        changed = true;
      }
      used.add(methodId);
      const row = byMethod.find((t) => t.methodId === methodId);
      const filled = { ...opt, methodId };
      return row ? this.mergeWinner(filled, row) : filled;
    });
    if (!changed && next.every((opt, i) => opt === options[i])) {
      return turn;
    }
    const chosenId =
      next.find((opt) => opt.label === turn.choice)?.methodId || turn.methodId;
    return { ...turn, methodId: chosenId, options: next };
  }

  private tracesForQuestion(question: string): TraceRow[] {
    const pid = this.lab.current()?.id;
    const q = (question || "").trim();
    if (!pid || !q) {
      return [];
    }
    return this.lab
      .state()
      .traces.filter((row) => row.participantId === pid && (row.query || "").trim() === q);
  }

  /** Completa el brazo ganador con la traza lab si faltan timings (sesiones viejas). */
  private enrichFromWinnerTrace(turn: SessionTurn): SessionTurn {
    if (!turn.options?.length || !turn.choice) {
      return turn;
    }
    const winner = turn.options.find((opt) => opt.label === turn.choice);
    if (!winner || winner.latencyMs != null || winner.tokensReceived != null) {
      return turn;
    }
    const pid = this.lab.current()?.id;
    const trace = this.lab
      .state()
      .traces.find(
        (row) =>
          row.participantId === pid &&
          row.query === turn.question &&
          (row.compareChoice === turn.choice || row.methodId === turn.methodId),
      );
    if (!trace) {
      return turn;
    }
    return {
      ...turn,
      options: turn.options.map((opt) =>
        opt.label === turn.choice ? this.mergeWinner(opt, trace) : opt,
      ),
    };
  }

  private mergeWinner(base: SessionOffered, row: TraceRow): SessionOffered {
    return {
      ...base,
      methodId: base.methodId || row.methodId,
      ragas: this.keepRagas(base.ragas, row.ragas),
      tokensIn: base.tokensIn ?? row.tokensIn,
      tokensOut: base.tokensOut ?? row.tokensOut,
      latencyMs: base.latencyMs ?? row.latencyMs,
      retrieveMs: base.retrieveMs ?? row.retrieveMs ?? null,
      reduceMs: base.reduceMs ?? row.reduceMs ?? null,
      reduceDoneFromT0Ms: base.reduceDoneFromT0Ms ?? row.reduceDoneFromT0Ms ?? null,
      llmSendFromT0Ms: base.llmSendFromT0Ms ?? row.llmSendFromT0Ms ?? null,
      llmMs: base.llmMs ?? row.llmMs ?? null,
      answerFromT0Ms: base.answerFromT0Ms ?? row.answerFromT0Ms ?? row.latencyMs,
      tokensReceived: base.tokensReceived ?? row.tokensReceived ?? null,
      tokensReducedTo: base.tokensReducedTo ?? row.tokensReducedTo ?? null,
      tokensCut: base.tokensCut ?? row.tokensCut ?? null,
      processingSpeedTokS: base.processingSpeedTokS ?? row.processingSpeedTokS ?? null,
      compressionRatio: base.compressionRatio ?? row.compressionRatio ?? null,
      costClaudeUsd: base.costClaudeUsd ?? row.costClaudeUsd ?? null,
      costGroqUsd: base.costGroqUsd ?? row.costGroqUsd ?? null,
    };
  }

  private keepRagas(
    preferred: SessionOffered["ragas"],
    other: SessionOffered["ragas"],
  ): SessionOffered["ragas"] {
    const rank = (ragas: SessionOffered["ragas"]): number => {
      const status = (ragas?.status || "").toLowerCase();
      if (status === "ready") return 4;
      if (status === "error") return 3;
      if (status === "skipped") return 2;
      if (status === "pending" || ragas) return 1;
      return 0;
    };
    return rank(preferred) >= rank(other) ? preferred ?? other ?? null : other ?? null;
  }
}
