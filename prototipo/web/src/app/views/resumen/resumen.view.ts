import { Component, OnDestroy, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { RouterLink } from "@angular/router";
import { ChatService } from "../../chat.service";
import { AnswerRichTextComponent } from "../../components/answer-rich-text/answer-rich-text.component";
import { AuditStatsModalComponent } from "../../components/audit-stats-modal/audit-stats-modal.component";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import {
  RagasRadarComponent,
  RagasRadarSeries,
} from "../../components/ragas-radar/ragas-radar.component";
import { LabStore } from "../../lab.store";
import { TraceRow } from "../../lab.types";
import {
  ParticipantSessionStore,
  SessionOffered,
  SessionTurn,
} from "../../participant-session.store";
import { displayAnswer } from "../../text-display";
import { methodLabel, methodShortLabel } from "../../method-label";
import { campaignMethodsForTurn } from "../../campaign-methods";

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
  ],
  templateUrl: "./resumen.view.html",
  styleUrl: "./resumen.view.css",
})
export class ResumenViewComponent implements OnInit, OnDestroy {
  protected readonly lab = inject(LabStore);
  protected readonly session = inject(ParticipantSessionStore);
  private readonly chatApi = inject(ChatService);
  protected readonly displayAnswer = displayAnswer;
  protected readonly methodLabel = methodLabel;
  protected readonly methodShortLabel = methodShortLabel;
  protected statsOpen = false;
  protected statsIndex = 0;
  protected statsTurn: SessionTurn | null = null;
  protected readonly selectedIndex = signal(0);
  protected readonly queryFilter = signal("");
  private ragasTimer: ReturnType<typeof setInterval> | null = null;
  private ragasTries = 0;

  protected readonly items = computed((): SessionTurn[] => {
    const live = this.session.turns();
    if (live.length) {
      return live.map((turn, index) => this.enrichTurn(turn, index));
    }
    return this.turnsFromTraces();
  });

  protected readonly current = computed((): SessionTurn | null => {
    const rows = this.items();
    if (!rows.length) {
      return null;
    }
    const index = Math.min(this.selectedIndex(), rows.length - 1);
    return rows[index];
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

  protected readonly rotationLine = computed((): string => {
    const n = this.sessionMethods().length;
    const q = this.items().length;
    if (!q) {
      return "";
    }
    if (n <= 1) {
      return "Todavía solo aparece una política; con más consultas gold la terna rota.";
    }
    if (n < 6) {
      return `En ${q} consulta${q === 1 ? "" : "s"} ya se usaron ${n} de las 6 políticas (ternas distintas por pregunta).`;
    }
    return `En ${q} consulta${q === 1 ? "" : "s"} se cubrieron las 6 políticas del experimento.`;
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

  ngOnInit(): void {
    this.lab.refresh();
    this.refreshRagas();
    this.ragasTimer = setInterval(() => this.refreshRagas(), 3000);
  }

  ngOnDestroy(): void {
    if (this.ragasTimer) {
      clearInterval(this.ragasTimer);
      this.ragasTimer = null;
    }
  }

  private refreshRagas(): void {
    if (this.ragasTries >= 40) {
      if (this.ragasTimer) {
        clearInterval(this.ragasTimer);
        this.ragasTimer = null;
      }
      return;
    }
    const ids = [
      ...new Set(
        this.session
          .turns()
          .map((turn) => turn.conversationId)
          .filter((id): id is number => id != null),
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
    for (const id of ids) {
      this.chatApi.compareRagas(id).subscribe({
        next: (payload) => {
          this.session.applyRagas(payload.arms ?? []);
          if (!this.session.ragasPending()) {
            if (this.ragasTimer) {
              clearInterval(this.ragasTimer);
              this.ragasTimer = null;
            }
            return;
          }
          this.ragasTries += 1;
        },
        error: () => {
          /* API vieja o recargando: no gastar el cupo de reintentos */
        },
      });
    }
  }

  selectTurn(index: number): void {
    this.selectedIndex.set(index);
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

  protected optionGrid(turn: SessionTurn): string {
    const n = Math.max(1, this.optionsOf(turn).length);
    return `repeat(${n}, minmax(0, 1fr))`;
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
    const ragas = opt.ragas;
    if (!ragas || ragas.status !== "ready") {
      if (ragas?.status === "pending") {
        return "Pendiente";
      }
      if (ragas?.status === "skipped") {
        return "Omitido";
      }
      if (ragas?.status === "error") {
        return "Error";
      }
      return "Sin evaluar";
    }
    return `F ${this.fmtRagas(ragas.faithfulness)} · R ${this.fmtRagas(ragas.answer_relevancy)} · P ${this.fmtRagas(ragas.context_precision)}`;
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
      this.lab.current()?.assigned?.seed || "elm",
    );
    // Si el lab tiene las 3 (o más) trazas del compare, esa es la fuente de verdad
    // (corrige sesiones viejas que guardaron siempre la misma terna).
    const traceIds = [...new Set(byMethod.map((row) => row.methodId).filter(Boolean))];
    const storedIds = options.map((opt) => (opt.methodId || "").trim()).filter(Boolean);
    const storedUnique = new Set(storedIds);
    const preferTraces =
      traceIds.length >= 2 &&
      (storedUnique.size < Math.min(3, traceIds.length) ||
        storedIds.some((id) => !traceIds.includes(id)));

    const used = new Set<string>();
    let changed = false;
    const next = options.map((opt, i) => {
      const slot = Math.max(0, opt.label.charCodeAt(0) - 65);
      let methodId = (opt.methodId || "").trim() || null;
      if (preferTraces) {
        const fromTrace =
          byMethod.find((row) => row.compareChoice === opt.label)?.methodId ||
          byMethod[Number.isFinite(slot) ? slot : i]?.methodId ||
          null;
        if (fromTrace) {
          methodId = fromTrace;
        }
      }
      if (!methodId) {
        methodId =
          inferred[Number.isFinite(slot) ? slot : i] ||
          byMethod[i]?.methodId ||
          null;
      }
      if (methodId && used.has(methodId) && preferTraces) {
        methodId = byMethod.find((row) => !used.has(row.methodId))?.methodId || methodId;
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

  private turnsFromTraces(): SessionTurn[] {
    const pid = this.lab.current()?.id;
    const rows = this.lab.state().traces.filter((row) => row.participantId === pid);
    const order: string[] = [];
    const groups = new Map<string, TraceRow[]>();
    for (const row of rows) {
      const key = (row.query || "").trim() || row.id;
      if (!groups.has(key)) {
        order.push(key);
        groups.set(key, []);
      }
      groups.get(key)!.push(row);
    }
    return order.map((key, index) => {
      const group = groups.get(key) || [];
      const chosen = group.find((row) => row.compareChoice) || group[group.length - 1];
      const labels = ["A", "B", "C"];
      const options = group.slice(0, 3).map((row, i) => this.offeredFromTrace(row, labels[i] || "A"));
      // Preferir etiqueta de la traza elegida
      if (chosen?.compareChoice && options.length) {
        const hit = options.find((opt) => opt.methodId === chosen.methodId);
        if (hit) {
          hit.label = chosen.compareChoice;
        }
      }
      return this.fillMissingMethods(
        {
          question: chosen?.query || key,
          answer: chosen?.answer || "—",
          choice: chosen?.compareChoice || "",
          methodId: chosen?.methodId || null,
          conversationId: null,
          at: chosen?.at || "",
          utilidad: chosen?.likert?.utilidad,
          completitud: chosen?.likert?.completitud,
          options: options.length ? options : chosen ? [this.offeredFromTrace(chosen, "A")] : [],
        },
        index,
      );
    });
  }

  private offeredFromTrace(row: TraceRow, label: string): SessionOffered {
    return {
      label: row.compareChoice || label,
      answer: row.answer || "—",
      methodId: row.methodId,
      tokensIn: row.tokensIn,
      tokensOut: row.tokensOut,
      latencyMs: row.latencyMs,
      retrieveMs: row.retrieveMs ?? null,
      reduceMs: row.reduceMs ?? null,
      reduceDoneFromT0Ms: row.reduceDoneFromT0Ms ?? null,
      llmSendFromT0Ms: row.llmSendFromT0Ms ?? null,
      llmMs: row.llmMs ?? null,
      answerFromT0Ms: row.answerFromT0Ms ?? row.latencyMs,
      tokensReceived: row.tokensReceived ?? null,
      tokensReducedTo: row.tokensReducedTo ?? null,
      tokensCut: row.tokensCut ?? null,
      processingSpeedTokS: row.processingSpeedTokS ?? null,
      compressionRatio: row.compressionRatio ?? null,
      costClaudeUsd: row.costClaudeUsd ?? null,
      costGroqUsd: row.costGroqUsd ?? null,
    };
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
}
