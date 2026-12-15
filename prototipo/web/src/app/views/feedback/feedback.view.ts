import { Component, computed, effect, inject, untracked } from "@angular/core";
import { RouterLink } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { FeedbackDataService } from "../../feedback-data.service";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore, SessionTurn } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";
import { methodLabel } from "../../method-label";
import {
  CANONICAL_COMPARE,
  campaignMethodsForTurn,
  methodExposureCounts,
} from "../../campaign-methods";
import { winnerFlags } from "../../metric-winners";

export interface RecapOption {
  label: string;
  answer: string;
  methodId: string | null;
  chosen: boolean;
}

export interface RecapQuery {
  question: string;
  choice: string;
  chosenMethodId: string | null;
  utilidad?: number;
  completitud?: number;
  options: RecapOption[];
}

export type FeedbackScope = "individual" | "global";

export interface MethodCompareRow {
  methodId: string;
  yours: number;
  yoursPct: number | null;
  group: number;
  groupPct: number | null;
  likert: number | null;
  youPicked: boolean;
  latencyMean: number | null;
  reduceMsMean: number | null;
  tokensCutMean: number | null;
  tokensReceivedMean: number | null;
  tokensOutMean: number | null;
  costClaudeUsdMean: number | null;
  tokensReceivedSelectedTotal: number | null;
  tokensReducedToSelectedTotal: number | null;
  tokensCutSelectedTotal: number | null;
  costClaudeUsdSelectedTotal: number | null;
  costFullUsdSelectedTotal: number | null;
  latencySelectedMean: number | null;
}

export interface GlobalMethodRow {
  methodId: string;
  selections: number;
  winPct: number | null;
  tokensReceived: number | null;
  tokensReducedTo: number | null;
  tokensCut: number | null;
  costWith: number | null;
  costFull: number | null;
  latencyMean: number | null;
}

export interface ColTip {
  id: string;
  label: string;
  text: string;
}

export interface ParticularMetricRow {
  id: string;
  query: string;
  methodId: string;
  tokensReceived: number | null;
  tokensCut: number | null;
  reduceMs: number | null;
  latencyMs: number | null;
  costClaudeUsd: number | null;
  costFull: number | null;
  best: {
    tokensCut: boolean;
    reduceMs: boolean;
    latencyMs: boolean;
    costClaudeUsd: boolean;
  };
}

export interface ParticularMetricGroup {
  key: string;
  query: string;
  rows: ParticularMetricRow[];
}

@Component({
  selector: "app-feedback-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, FormsModule, ParticipantProgressComponent],
  templateUrl: "./feedback.view.html",
  styleUrl: "./feedback.view.css",
})
export class FeedbackViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly session = inject(ParticipantSessionStore);
  private readonly feedbackData = inject(FeedbackDataService);
  protected readonly methodLabel = methodLabel;
  overall = 0;
  failed = "";
  missing = "";
  comment = "";
  saved = false;
  scope: FeedbackScope = "global";
  /** Estado de carga de métricas del corte (idle/loading/ready/error). */
  protected readonly metricsPhase = computed(() => this.feedbackData.phase());

  constructor() {
    // Solo reacciona al id (string). untracked evita que applySessionMetrics
    // (que muta LabStore) re-dispare el effect y cuelgue el tab.
    effect(() => {
      const pid = this.lab.current()?.id || this.session.participantId() || null;
      untracked(() => this.feedbackData.ensure(pid, false));
    });
  }

  private readonly claudeUsdPerMIn = 3;
  private readonly claudeUsdPerMOut = 15;
  private readonly defaultCompletionTok = 180;

  protected readonly hasGlobalTokens = computed(() =>
    this.globalRows().some(
      (r) => r.tokensReceived != null || r.tokensCut != null || r.tokensReducedTo != null,
    ),
  );

  protected readonly hasGlobalCostWith = computed(() =>
    this.globalRows().some((r) => r.costWith != null),
  );

  protected readonly visibleGlobalColTips = computed(() =>
    this.globalColTips.filter((col) => {
      if (col.id === "g-recv" || col.id === "g-cut" || col.id === "g-left") {
        return this.hasGlobalTokens();
      }
      if (col.id === "g-usd") {
        return this.hasGlobalCostWith();
      }
      return true;
    }),
  );

  protected readonly globalColTips: ColTip[] = [
    {
      id: "g-method",
      label: "Técnica",
      text: "Estrategia de compresión elegida en al menos una comparación del estudio.",
    },
    {
      id: "g-n",
      label: "Selecciones",
      text: "Cantidad de veces que los participantes eligieron esa técnica.",
    },
    {
      id: "g-pct",
      label: "Preferencia",
      text: "Porcentaje de comparaciones ganadas por esa técnica sobre el total del estudio.",
    },
    {
      id: "g-recv",
      label: "Contexto recuperado",
      text: "Suma de tokens del contexto recuperado (antes de comprimir) en las veces que esa técnica fue elegida.",
    },
    {
      id: "g-cut",
      label: "Tokens eliminados",
      text: "Suma de tokens que esa técnica redujo del contexto en esas selecciones.",
    },
    {
      id: "g-left",
      label: "Contexto al modelo",
      text: "Suma del contexto comprimido que ingresó al modelo cuando esa técnica fue elegida.",
    },
    {
      id: "g-usd",
      label: "Costo con recorte",
      text: "Costo estimado acumulado (entrada comprimida y respuesta) de esas selecciones.",
    },
    {
      id: "g-full",
      label: "Costo sin recorte",
      text: "Costo estimado que habría tenido ese conjunto de selecciones si el contexto se enviaba completo, sin comprimir.",
    },
  ];

  protected readonly compareColTips: ColTip[] = [
    {
      id: "cmp-method",
      label: "Técnica",
      text: "Estrategia de compresión aplicada al contexto. «Sin reducción (control)» mantiene el contexto completo.",
    },
    {
      id: "cmp-yours-n",
      label: "Sus elecciones",
      text: "Cuántas veces eligió esa técnica en su sesión.",
    },
    {
      id: "cmp-yours-pct",
      label: "Usted",
      text: "Su porcentaje de elecciones sobre el total de su sesión.",
    },
    {
      id: "cmp-group-n",
      label: "Grupo",
      text: "Cuántas veces eligió esa técnica el conjunto de participantes válidos.",
    },
    {
      id: "cmp-win",
      label: "Preferencia grupo",
      text: "Porcentaje de comparaciones en las que el grupo prefirió esa técnica.",
    },
    {
      id: "cmp-likert",
      label: "Valoración grupo",
      text: "Valoración media del grupo (1 a 5) sobre las respuestas de esa técnica.",
    },
    {
      id: "cmp-reduce",
      label: "T. compresión",
      text: "Tiempo medio, en milisegundos, que tardó esa técnica en comprimir el contexto. No incluye búsqueda ni generación.",
    },
    {
      id: "cmp-cut",
      label: "Tok. recortados",
      text: "Media de tokens recortados del contexto. En Sin reducción (control) es 0.",
    },
    {
      id: "cmp-usd",
      label: "USD Claude",
      text: "Costo estimado por consulta con esa técnica (entrada comprimida y respuesta), en dólares.",
    },
    {
      id: "cmp-usd-full",
      label: "USD sin reducir",
      text: "Costo estimado por consulta si el contexto se enviaba sin comprimir. En «Sin reducción (control)» coincide con USD Claude.",
    },
  ];

  protected readonly metricColTips: ColTip[] = [
    {
      id: "method",
      label: "Técnica",
      text: "Estrategia de compresión aplicada a esa respuesta (por ejemplo truncado, rerank o control sin recorte).",
    },
    {
      id: "received",
      label: "Recibidos",
      text: "Tokens del contexto recuperado antes de comprimir.",
    },
    {
      id: "cut",
      label: "Recorte",
      text: "Tokens reducidos del contexto. En cada consulta se marca el recorte más alto.",
    },
    {
      id: "reduce",
      label: "T. compresión",
      text: "Tiempo, en milisegundos, que tardó esa técnica en comprimir el contexto. En cada consulta se marca el más bajo.",
    },
    {
      id: "latency",
      label: "Latencia",
      text: "Tiempo total de espera, en milisegundos, desde que envió la consulta hasta obtener la respuesta. En cada consulta se marca el más rápido.",
    },
    {
      id: "usd",
      label: "USD Claude",
      text: "Costo estimado de esa respuesta con la técnica aplicada, en dólares. En cada consulta se marca el más bajo.",
    },
    {
      id: "usd-full",
      label: "USD sin reducir",
      text: "Costo estimado de esa misma consulta si el contexto se enviaba sin comprimir. En «Sin reducción (control)» es el mismo valor que USD Claude.",
    },
  ];

  protected readonly recap = computed((): RecapQuery[] => this.buildRecap());

  protected readonly yourCounts = computed(() => {
    const counts = new Map<string, number>();
    for (const row of this.recap()) {
      const id = row.chosenMethodId;
      if (!id) {
        continue;
      }
      counts.set(id, (counts.get(id) ?? 0) + 1);
    }
    return [...counts.entries()]
      .map(([methodId, n]) => ({ methodId, n }))
      .sort((a, b) => b.n - a.n || a.methodId.localeCompare(b.methodId));
  });

  protected readonly topYours = computed(() => this.yourCounts()[0] ?? null);

  protected readonly yourSelectionTotal = computed(() =>
    this.yourCounts().reduce((a, b) => a + b.n, 0),
  );

  protected readonly compareRows = computed((): MethodCompareRow[] => {
    const yours = this.yourCounts();
    const yourTotal = yours.reduce((a, b) => a + b.n, 0);
    const byYours = new Map(yours.map((row) => [row.methodId, row.n]));
    const group = this.lab.groupMethods();
    const groupTotal = group.reduce((a, b) => a + b.nSelections, 0);
    const ids = new Set([...byYours.keys(), ...group.map((m) => m.methodId)]);
    return [...ids]
      .map((methodId) => {
        const g = group.find((m) => m.methodId === methodId);
        const nYours = byYours.get(methodId) ?? 0;
        const nGroup = g?.nSelections ?? 0;
        return {
          methodId,
          yours: nYours,
          yoursPct: yourTotal ? nYours / yourTotal : null,
          group: nGroup,
          groupPct: g?.winRate ?? (groupTotal ? nGroup / groupTotal : null),
          likert: g?.likertMean ?? null,
          youPicked: nYours > 0,
          latencyMean: g?.latencyMean ?? null,
          reduceMsMean: g?.reduceMsMean ?? null,
          tokensCutMean: g?.tokensCutMean ?? null,
          tokensReceivedMean: g?.tokensReceivedMean ?? null,
          tokensOutMean: g?.tokensOutMean ?? null,
          costClaudeUsdMean: g?.costClaudeUsdMean ?? null,
          tokensReceivedSelectedTotal: g?.tokensReceivedSelectedTotal ?? null,
          tokensReducedToSelectedTotal: g?.tokensReducedToSelectedTotal ?? null,
          tokensCutSelectedTotal: g?.tokensCutSelectedTotal ?? null,
          costClaudeUsdSelectedTotal: g?.costClaudeUsdSelectedTotal ?? null,
          costFullUsdSelectedTotal: g?.costFullUsdSelectedTotal ?? null,
          latencySelectedMean: g?.latencySelectedMean ?? null,
        };
      })
      .sort((a, b) => b.group - a.group || b.yours - a.yours || a.methodId.localeCompare(b.methodId));
  });

  protected readonly topGroup = computed(() => {
    const rows = this.compareRows().filter((row) => row.group > 0);
    return rows[0] ?? null;
  });

  protected readonly globalRows = computed((): GlobalMethodRow[] =>
    this.compareRows()
      .filter((row) => row.group > 0)
      .map((row) => ({
        methodId: row.methodId,
        selections: row.group,
        winPct: row.groupPct,
        tokensReceived: row.tokensReceivedSelectedTotal,
        tokensReducedTo: row.tokensReducedToSelectedTotal,
        tokensCut: row.tokensCutSelectedTotal,
        costWith: row.costClaudeUsdSelectedTotal,
        costFull: row.costFullUsdSelectedTotal ?? this.groupCostFull(row),
        latencyMean: row.latencySelectedMean ?? row.latencyMean,
      })),
  );

  protected readonly globalSavings = computed(() => {
    const t = this.lab.totals();
    const withCut = t.costClaudeUsdSelectedTotal ?? null;
    const full = t.costFullUsdSelectedTotal ?? null;
    const saved =
      withCut != null && full != null ? Math.max(0, full - withCut) : null;
    return {
      participants: t.nRegistered,
      complete: t.nComplete,
      responses: t.nResponses,
      selections: t.nSelections,
      tokensReceived: t.tokensReceivedSelectedTotal ?? null,
      tokensReducedTo: t.tokensReducedToSelectedTotal ?? null,
      tokensCut: t.tokensCutSelectedTotal ?? null,
      costWith: withCut,
      costFull: full,
      costSaved: saved,
    };
  });

  setScope(scope: FeedbackScope): void {
    this.scope = scope;
  }

  protected readonly vsLine = computed(() => {
    const yours = this.topYours();
    const group = this.topGroup();
    if (!yours && !group) {
      return "Todavía no hay suficientes selecciones para comparar.";
    }
    if (yours && group && yours.methodId === group.methodId) {
      return `Su técnica más elegida coincide con la del grupo: ${methodLabel(yours.methodId)}.`;
    }
    if (yours && group) {
      return `Usted se inclinó más por ${methodLabel(yours.methodId)}; en el grupo predomina ${methodLabel(group.methodId)}.`;
    }
    if (yours) {
      return `Su técnica más elegida fue ${methodLabel(yours.methodId)}.`;
    }
    return `En el grupo, la técnica más elegida es ${methodLabel(group!.methodId)}.`;
  });

  setOverall(n: number): void {
    this.overall = n;
  }

  save(): void {
    if (!this.overall) {
      return;
    }
    this.lab.saveFeedback({
      overall: this.overall,
      failed: this.failed.trim(),
      missing: this.missing.trim(),
      comment: this.comment.trim(),
    });
    this.saved = true;
  }

  protected readonly particularTraces = computed(() => {
    const fromApi = this.lab.sessionMetrics()?.particular?.traces;
    if (fromApi?.length) {
      return fromApi;
    }
    const pid = this.lab.current()?.id;
    return this.lab.state().traces.filter((row) => row.participantId === pid);
  });

  protected readonly particularGroups = computed((): ParticularMetricGroup[] => {
    const traces = this.particularTraces();
    const order: string[] = [];
    const buckets = new Map<string, typeof traces>();
    for (const row of traces) {
      const key = (row.query || "").trim() || row.id;
      if (!buckets.has(key)) {
        order.push(key);
        buckets.set(key, []);
      }
      buckets.get(key)!.push(row);
    }
    return order.map((key) => {
      const raw = [...(buckets.get(key) ?? [])].sort((a, b) =>
        methodLabel(a.methodId).localeCompare(methodLabel(b.methodId), "es"),
      );
      const cut = winnerFlags(
        raw.map((row) => row.tokensCut),
        "max",
      );
      const reduce = winnerFlags(
        raw.map((row) => row.reduceMs),
        "min",
      );
      const latency = winnerFlags(
        raw.map((row) => row.latencyMs),
        "min",
      );
      const cost = winnerFlags(
        raw.map((row) => row.costClaudeUsd),
        "min",
      );
      return {
        key,
        query: raw[0]?.query || key,
        rows: raw.map((row, i) => ({
          id: row.id,
          query: row.query,
          methodId: row.methodId,
          tokensReceived: row.tokensReceived ?? null,
          tokensCut: row.tokensCut ?? null,
          reduceMs: row.reduceMs ?? null,
          latencyMs: row.latencyMs ?? null,
          costClaudeUsd: row.costClaudeUsd ?? null,
          costFull: this.traceCostFull(row),
          best: {
            tokensCut: cut[i],
            reduceMs: reduce[i],
            latencyMs: latency[i],
            costClaudeUsd: cost[i],
          },
        })),
      };
    });
  });

  fmt(n: number | null | undefined, digits = 0): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return digits ? Number(n).toFixed(digits) : String(Math.round(Number(n)));
  }

  fmtInt(n: number | null | undefined): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return String(Math.round(Number(n)));
  }

  fmtTok(n: number | null | undefined): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return `${Math.round(Number(n))} tok`;
  }

  fmtMs(n: number | null | undefined): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    const ms = Math.round(Number(n));
    if (ms >= 1000) {
      return `${(ms / 1000).toFixed(2).replace(".", ",")} s`;
    }
    return `${ms} ms`;
  }

  fmtUsd(n: number | null | undefined): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return Number(n).toFixed(4);
  }

  fmtUsdLabel(n: number | null | undefined): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return `USD ${this.fmtUsd(n)}`;
  }

  isIdentity(methodId: string | null | undefined): boolean {
    return (methodId || "") === "identity";
  }

  groupCostFull(row: MethodCompareRow): number | null {
    if (this.isIdentity(row.methodId)) {
      return row.costClaudeUsdMean ?? null;
    }
    const identity = this.compareRows().find((item) => this.isIdentity(item.methodId));
    if (identity?.costClaudeUsdMean != null) {
      return identity.costClaudeUsdMean;
    }
    return this.estimateIdentityUsd(row.tokensReceivedMean, row.tokensOutMean);
  }

  traceCostFull(row: { methodId: string; query: string; tokensReceived?: number | null; tokensOut?: number | null; costClaudeUsd?: number | null }): number | null {
    if (this.isIdentity(row.methodId)) {
      return row.costClaudeUsd ?? null;
    }
    const query = (row.query || "").trim();
    const sibling = this.particularTraces().find(
      (item) => this.isIdentity(item.methodId) && (item.query || "").trim() === query && item.costClaudeUsd != null,
    );
    if (sibling?.costClaudeUsd != null) {
      return sibling.costClaudeUsd;
    }
    return this.estimateIdentityUsd(row.tokensReceived, row.tokensOut);
  }

  cheaper(actual: number | null | undefined, full: number | null | undefined): boolean {
    return actual != null && full != null && actual < full - 1e-9;
  }

  private estimateIdentityUsd(
    tokensReceived: number | null | undefined,
    tokensOut: number | null | undefined,
  ): number | null {
    if (tokensReceived == null || Number.isNaN(tokensReceived)) {
      return null;
    }
    const completion =
      tokensOut == null || Number.isNaN(tokensOut) ? this.defaultCompletionTok : Number(tokensOut);
    return (
      (Number(tokensReceived) * this.claudeUsdPerMIn) / 1_000_000 +
      (completion * this.claudeUsdPerMOut) / 1_000_000
    );
  }

  pct(n: number | null): string {
    return n == null ? "—" : `${Math.round(n * 100)} %`;
  }

  bar(n: number | null): string {
    const pct = Math.max(0, Math.min(100, Math.round((n ?? 0) * 100)));
    return `${pct}%`;
  }

  private buildRecap(): RecapQuery[] {
    const live = this.session.turns();
    const assistants = this.session.messages().filter((msg) => msg.role === "assistant");
    if (live.length) {
      return live.map((turn, i) => this.fromTurn(turn, assistants[i]?.options, i));
    }
    const pid = this.lab.current()?.id;
    const fromApi = this.lab.sessionMetrics()?.particular?.traces;
    const rows = (fromApi?.length ? fromApi : this.lab.state().traces).filter(
      (row) => row.participantId === pid,
    );
    // Una fila por consulta (no una por brazo A/B/C).
    const seen = new Set<string>();
    const out: RecapQuery[] = [];
    for (const row of rows) {
      const key = (row.query || "").trim() || row.id;
      if (seen.has(key)) {
        continue;
      }
      seen.add(key);
      out.push({
        question: row.query,
        choice: row.compareChoice || "",
        chosenMethodId: row.methodId || null,
        utilidad: row.likert?.utilidad,
        completitud: row.likert?.completitud,
        options: [
          {
            label: row.compareChoice || "A",
            answer: displayAnswer(row.answer || "—"),
            methodId: row.methodId || null,
            chosen: true,
          },
        ],
      });
    }
    return out;
  }

  private fromTurn(
    turn: SessionTurn,
    messageOptions: { label: string; answer: string }[] | undefined,
    index: number,
  ): RecapQuery {
    const inferred = this.inferredMethods(index);
    const raw =
      turn.options?.length
        ? turn.options
        : (messageOptions ?? []).map((opt) => ({
            label: opt.label,
            answer: opt.answer,
            methodId: opt.label === turn.choice ? turn.methodId : null,
          }));
    const options: RecapOption[] = (raw.length ? raw : [{
      label: turn.choice || "A",
      answer: turn.answer,
      methodId: turn.methodId,
    }]).map((opt, i) => {
      const slot = Math.max(0, opt.label.charCodeAt(0) - 65);
      const methodId =
        opt.methodId ||
        (opt.label === turn.choice ? turn.methodId : null) ||
        inferred[Number.isFinite(slot) ? slot : i] ||
        null;
      return {
        label: opt.label,
        answer: displayAnswer(opt.answer),
        methodId,
        chosen: opt.label === turn.choice,
      };
    });
    return {
      question: turn.question,
      choice: turn.choice,
      chosenMethodId: turn.methodId || options.find((opt) => opt.chosen)?.methodId || null,
      utilidad: turn.utilidad,
      completitud: turn.completitud,
      options,
    };
  }

  private inferredMethods(index: number): string[] {
    const assigned = this.lab.current()?.assigned?.methodIds;
    const pool = assigned?.length ? assigned : [...CANONICAL_COMPARE];
    const traces = this.lab.state().traces;
    const pid = this.lab.current()?.id;
    return campaignMethodsForTurn(
      assigned,
      index,
      this.lab.current()?.assigned?.seed || "elm",
      3,
      methodExposureCounts(traces, pool, pid),
      methodExposureCounts(traces, pool),
    );
  }
}
