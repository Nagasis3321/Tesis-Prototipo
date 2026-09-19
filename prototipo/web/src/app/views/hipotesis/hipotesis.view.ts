import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { LabStore } from "../../lab.store";
import { deepCamel } from "../../lab-map";
import { methodLabel } from "../../method-label";
import { clientError, formatErrorForUi } from "../../error-report";

type TabId = "v1" | "v2" | "v3" | "v4" | "v5";
type LikertPreset = "all" | "lt3" | "ge4" | "mid";

interface FacetItem {
  id: string;
  label: string;
}

interface Facets {
  organismos?: string[];
  complexities?: FacetItem[];
  typologies?: FacetItem[];
  techniques?: string[];
}

interface Kpis {
  savingsUsd?: number | null;
  meanCrPct?: number | null;
  meanFaithfulness?: number | null;
  meanWinRate?: number | null;
}

interface Bubble {
  techniqueId: string;
  xTTotalS: number | null;
  yFaithfulness: number | null;
  sizeCrPct: number | null;
}

interface RadarAxis {
  id: string;
  label: string;
}

interface RadarRow {
  techniqueId: string;
  values: Record<string, number>;
}

interface TradeRow {
  techniqueId: string;
  pipeline?: string;
  tokensInMean?: number | null;
  crPct?: number | null;
  tCompS?: number | null;
  tInfS?: number | null;
  tTotalS?: number | null;
  faithfulness?: number | null;
  answerRelevancy?: number | null;
  likertMean?: number | null;
  winRate?: number | null;
  cost1kUsd?: number | null;
  overheadPct?: number | null;
  deltaTNetoS?: number | null;
  deltaCUsd?: number | null;
  efficiencyUsdPerS?: number | null;
  n?: number;
}

interface StackedBar {
  techniqueId: string;
  tCompS: number;
  tInfS: number;
  tTotalS: number;
}

interface TrendPoint {
  techniqueId: string;
  tokensPre: number;
  tCompS: number;
}

interface DualPoint {
  techniqueId: string;
  likertMean: number | null;
  ragasCombo: number | null;
}

interface Confusion {
  agree?: number;
  disagree?: number;
  highHigh?: number;
  highLow?: number;
  lowHigh?: number;
  lowLow?: number;
}

interface Divergence {
  scoreId?: string;
  queryId?: string;
  question?: string;
  techniqueId?: string;
  faithfulness?: number | null;
  ragasCombo?: number | null;
  likertOverall?: number | null;
  divergence?: number | null;
}

interface HeatRow {
  docTypology: string;
  label: string;
  values: Record<string, number | null>;
}

interface QueryOpt {
  queryHash: string;
  queryId?: string;
  question?: string;
  organismo?: string;
  docTypologyLabel?: string;
  nTechniques?: number;
}

interface SideColumn {
  techniqueId: string;
  retrievedContext?: string;
  compressedContext?: string;
  deletedTokens?: string[];
  answer?: string;
  tokensPre?: number | null;
  tokensPost?: number | null;
  crPct?: number | null;
  tCompMs?: number | null;
  tInfMs?: number | null;
  faithfulness?: number | null;
  answerRelevancy?: number | null;
  likertOverall?: number | null;
}

interface RuleRow {
  when?: { docTypology?: string; label?: string };
  techniqueId?: string;
  faithfulness?: number | null;
  crPct?: number | null;
  n?: number;
}

interface Projection {
  monthlyVolume?: number;
  costIdentityUsd?: number | null;
  costOptimizedUsd?: number | null;
  savingsUsd?: number | null;
  savingsPct?: number | null;
  overheadS?: number | null;
}

interface InspectCard {
  scoreId?: string;
  question?: string;
  techniqueId?: string;
  answer?: string;
  goldAnswer?: string;
  retrievedContext?: unknown;
  compressedContext?: string;
  faithfulness?: number | null;
  answerRelevancy?: number | null;
  likertOverall?: number | null;
  divergence?: number | null;
  organismo?: string;
  docTypologyLabel?: string;
  crPct?: number | null;
  tCompMs?: number | null;
  tInfMs?: number | null;
}

interface DashboardPayload {
  schema?: string;
  hardware?: string;
  nInstances?: number;
  nTotal?: number;
  facets?: Facets;
  view1?: {
    kpis?: Kpis;
    bubbles?: Bubble[];
    radarAxes?: RadarAxis[];
    radar?: RadarRow[];
    table?: TradeRow[];
  };
  view2?: {
    hardware?: string;
    stacked?: StackedBar[];
    trend?: TrendPoint[];
    profitability?: TradeRow[];
  };
  view3?: {
    spearmanRho?: number | null;
    confusion?: Confusion;
    dualAxis?: DualPoint[];
    divergences?: Divergence[];
  };
  view4?: {
    techniques?: string[];
    heatmap?: HeatRow[];
    queries?: QueryOpt[];
  };
  view5?: {
    rules?: RuleRow[];
    pipelineConfig?: Record<string, unknown>;
    projection?: Projection;
  };
}

const COLORS = ["#10a37f", "#e3b341", "#6cb6ff", "#d9786a", "#b48cff", "#7ad0c9"];
const FILTER_KEY = "elmisio.admin.bi.filters";
const TAB_KEY = "elmisio.admin.bi.tab";

interface SavedFilters {
  organismo: string;
  complexity: string[];
  techniques: string[];
  likertPreset: LikertPreset;
  monthlyVolume: number;
}

@Component({
  selector: "app-hipotesis-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule, DataTableComponent],
  templateUrl: "./hipotesis.view.html",
  styleUrl: "./hipotesis.view.css",
})
export class HipotesisViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  protected readonly methodLabel = methodLabel;
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly loading = signal(false);
  protected readonly error = signal("");
  protected readonly tab = signal<TabId>("v1");
  protected readonly dash = signal<DashboardPayload | null>(null);
  protected readonly side = signal<{ question?: string; columns: SideColumn[] } | null>(null);
  protected readonly inspect = signal<InspectCard | null>(null);
  protected readonly inspectError = signal("");
  protected readonly filtersOpen = signal(false);

  organismo = "";
  complexities: string[] = [];
  techniques: string[] = [];
  likertPreset: LikertPreset = "all";
  monthlyVolume = 50000;
  compareQuery = "";
  compareTechs: string[] = [];
  querySearch = "";

  protected readonly tabs: Array<{ id: TabId; label: string; hint: string }> = [
    { id: "v1", label: "Ejecutivo", hint: "Trade-off costo / latencia / fidelidad" },
    { id: "v2", label: "Latencia", hint: "Pregunta 2 · T_comp vs T_inf" },
    { id: "v3", label: "Cuali vs cuanti", hint: "Pregunta 3 · Likert vs RAGAS" },
    { id: "v4", label: "Tipología", hint: "Heatmap por estructura documental" },
    { id: "v5", label: "Producción", hint: "Reglas Adaptive-RAG y costos" },
  ];

  protected readonly v1Columns: DataTableColumn<TradeRow>[] = [
    {
      id: "techniqueId",
      label: "Técnica / pipeline",
      hint: "Política de compresión comparada en el tablero.",
      get: (r) => methodLabel(r.techniqueId || r.pipeline),
    },
    {
      id: "tokensInMean",
      label: "Tokens in (prom)",
      hint: "Promedio de tokens de prompt enviados al modelo.",
      get: (r) => r.tokensInMean,
      align: "right",
      format: (v) => this.num(v as number | null, 0),
    },
    {
      id: "crPct",
      label: "% Compresión",
      hint: "Porcentaje de tokens recortados respecto del contexto recuperado.",
      get: (r) => r.crPct,
      align: "right",
      format: (v) => this.num(v as number | null, 1),
    },
    {
      id: "tCompS",
      label: "T_comp (s)",
      hint: "Tiempo local de compresión en segundos.",
      get: (r) => r.tCompS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "tInfS",
      label: "T_inf (s)",
      hint: "Tiempo de inferencia del LLM en segundos.",
      get: (r) => r.tInfS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "faithfulness",
      label: "RAGAS Faithfulness",
      hint: "Fidelidad automática 0–1 respecto del contexto.",
      get: (r) => r.faithfulness,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "answerRelevancy",
      label: "RAGAS Relevancy",
      hint: "Relevancia automática 0–1 de la respuesta a la consulta.",
      get: (r) => r.answerRelevancy,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "likertMean",
      label: "Likert prom (1-5)",
      hint: "Promedio humano 1–5 sobre la técnica seleccionada.",
      get: (r) => r.likertMean,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
    {
      id: "winRate",
      label: "Win-rate %",
      hint: "Porcentaje de veces que esta técnica fue la elegida.",
      get: (r) => r.winRate,
      align: "right",
      format: (v) => this.pct(v as number | null),
    },
    {
      id: "cost1kUsd",
      label: "Costo est. 1k req ($)",
      hint: "USD estimados para 1.000 consultas con esta política.",
      get: (r) => r.cost1kUsd,
      align: "right",
      format: (v) => this.num(v as number | null, 4),
    },
  ];

  protected readonly profitColumns: DataTableColumn<TradeRow>[] = [
    {
      id: "pipeline",
      label: "Pipeline",
      hint: "Cadena de técnicas medida en este hardware.",
      get: (r) => methodLabel(r.pipeline || r.techniqueId),
    },
    {
      id: "overheadPct",
      label: "Overhead % (T_comp / T_total)",
      hint: "Porcentaje del tiempo total gastado en compresión local.",
      get: (r) => r.overheadPct,
      align: "right",
      format: (v) => this.num(v as number | null, 1),
    },
    {
      id: "deltaTNetoS",
      label: "Ahorro tiempo neto (s)",
      hint: "Segundos netos ganados o perdidos vs. identity.",
      get: (r) => r.deltaTNetoS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "deltaCUsd",
      label: "Ahorro financiero / consulta ($)",
      hint: "USD ahorrados por consulta respecto del control.",
      get: (r) => r.deltaCUsd,
      align: "right",
      format: (v) => this.num(v as number | null, 5),
    },
    {
      id: "efficiencyUsdPerS",
      label: "USD ahorrado / s CPU",
      hint: "Rendimiento del overhead local: dólares ahorrados por segundo de CPU.",
      get: (r) => r.efficiencyUsdPerS,
      align: "right",
      format: (v) => this.num(v as number | null, 5),
    },
  ];

  protected readonly divColumns: DataTableColumn<Divergence>[] = [
    {
      id: "queryId",
      label: "ID consulta",
      hint: "Identificador de la pregunta o score RAGAS.",
      get: (r) => r.queryId || r.scoreId,
    },
    {
      id: "question",
      label: "Consulta del usuario",
      hint: "Texto de la pregunta evaluada.",
      get: (r) => r.question,
    },
    {
      id: "techniqueId",
      label: "Técnica",
      hint: "Política con la que se generó esa respuesta.",
      get: (r) => methodLabel(r.techniqueId),
    },
    {
      id: "faithfulness",
      label: "RAGAS Faithfulness",
      hint: "Puntaje automático 0–1. Valores bajos indican alucinación respecto del contexto.",
      get: (r) => r.faithfulness,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "likertOverall",
      label: "Likert humano",
      hint: "Valoración humana 1–5 de la misma instancia.",
      get: (r) => r.likertOverall,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
    {
      id: "divergence",
      label: "Divergencia (Δ)",
      hint: "Diferencia absoluta entre Likert normalizado y RAGAS. |Δ| ≥ 0.35 se lista acá.",
      get: (r) => r.divergence,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
  ];

  protected readonly divActions: DataTableAction<Divergence>[] = [
    { label: "Inspeccionar", run: (row) => this.openInspect(row) },
  ];

  trackTrade = (row: TradeRow) => row.techniqueId || row.pipeline || "";
  trackDiv = (row: Divergence) => row.scoreId || `${row.queryId}-${row.techniqueId}`;

  ngOnInit(): void {
    this.restore();
    this.reload();
  }

  setTab(id: TabId): void {
    this.tab.set(id);
    try {
      sessionStorage.setItem(TAB_KEY, id);
    } catch {
      /* ignore */
    }
    if (id === "v4" && this.compareQuery) {
      this.loadSide();
    }
  }

  toggleFilters(): void {
    this.filtersOpen.update((open) => !open);
  }

  filterSummary(): string {
    const org = this.organismo || "todos los organismos";
    const likert =
      this.likertPreset === "lt3"
        ? "Likert < 3"
        : this.likertPreset === "ge4"
          ? "Likert ≥ 4"
          : this.likertPreset === "mid"
            ? "Likert 3–5"
            : "todas las valoraciones";
    const complexity = this.complexities.length
      ? this.complexities
          .map((id) => this.complexityFacets().find((item) => item.id === id)?.label ?? id)
          .join(", ")
      : "todas las complejidades";
    const techs = this.techniques.length ? `${this.techniques.length} políticas` : "todas las políticas";
    return `${this.nLabel()} · ${org} · ${likert} · ${complexity} · ${techs} · ${this.monthlyVolume.toLocaleString("es-AR")} req/mes`;
  }

  organismos(): string[] {
    return this.dash()?.facets?.organismos ?? [
      "ATM",
      "EMSA",
      "RENAPER",
      "Hospital Madariaga",
      "ANSES",
    ];
  }

  complexityFacets(): FacetItem[] {
    return (
      this.dash()?.facets?.complexities ?? [
        { id: "directas", label: "Directas / fácticas" },
        { id: "temporales", label: "Temporales / condicionales" },
        { id: "multicriterio", label: "Multi-criterio / procedimentales" },
      ]
    );
  }

  techniqueFacets(): string[] {
    const fromDash = this.dash()?.facets?.techniques ?? [];
    if (fromDash.length) {
      return fromDash;
    }
    return ["identity", "truncate_chars", "llmlingua2", "pruning", "rerank_then_llmlingua2", "rerank_then_summarization"];
  }

  kpis(): Kpis {
    return this.dash()?.view1?.kpis ?? {};
  }

  tradeRows(): TradeRow[] {
    return this.dash()?.view1?.table ?? [];
  }

  stacked(): StackedBar[] {
    return this.dash()?.view2?.stacked ?? [];
  }

  profitRows(): TradeRow[] {
    return this.dash()?.view2?.profitability ?? [];
  }

  dual(): DualPoint[] {
    return this.dash()?.view3?.dualAxis ?? [];
  }

  divergences(): Divergence[] {
    return this.dash()?.view3?.divergences ?? [];
  }

  heatmap(): HeatRow[] {
    return this.dash()?.view4?.heatmap ?? [];
  }

  heatTechniques(): string[] {
    return this.dash()?.view4?.techniques ?? [];
  }

  queries(): QueryOpt[] {
    return this.dash()?.view4?.queries ?? [];
  }

  filteredQueries(): QueryOpt[] {
    const q = this.querySearch.trim().toLowerCase();
    const list = this.queries();
    if (!q) {
      return list;
    }
    return list.filter((item) =>
      [item.question, item.organismo, item.docTypologyLabel, item.queryId]
        .filter(Boolean)
        .some((value) => String(value).toLowerCase().includes(q)),
    );
  }

  selectQuery(hash: string): void {
    this.compareQuery = hash;
    this.loadSide();
  }

  closeInspect(): void {
    this.inspect.set(null);
    this.inspectError.set("");
  }

  rules(): RuleRow[] {
    return this.dash()?.view5?.rules ?? [];
  }

  projection(): Projection {
    return this.dash()?.view5?.projection ?? {};
  }

  hardware(): string {
    return this.dash()?.view2?.hardware || this.dash()?.hardware || "VPS Hostinger 4 vCPU / 8 GB RAM";
  }

  rho(): number | null {
    return this.dash()?.view3?.spearmanRho ?? null;
  }

  rhoLabel(): string {
    const rho = this.rho();
    if (rho == null) {
      return "Sin pares suficientes";
    }
    const abs = Math.abs(rho);
    if (abs >= 0.7) {
      return "Correlación fuerte";
    }
    if (abs >= 0.4) {
      return "Correlación moderada";
    }
    return "Correlación débil";
  }

  confusion(): Confusion {
    const c = this.dash()?.view3?.confusion;
    return {
      agree: c?.agree ?? 0,
      disagree: c?.disagree ?? 0,
      highHigh: c?.highHigh ?? 0,
      highLow: c?.highLow ?? 0,
      lowHigh: c?.lowHigh ?? 0,
      lowLow: c?.lowLow ?? 0,
    };
  }

  kpiCr(): string {
    const value = this.kpis().meanCrPct;
    return value == null ? "—" : `${this.num(value, 1)} %`;
  }

  nLabel(): string {
    const d = this.dash();
    if (!d) {
      return "Sin datos";
    }
    return `${d.nInstances ?? 0} de ${d.nTotal ?? 0} instancias`;
  }

  toggleComplexity(id: string): void {
    this.complexities = this.toggle(this.complexities, id);
    this.persist();
    this.reload();
  }

  toggleTechnique(id: string): void {
    if (!this.techniques.includes(id) && this.techniques.length >= 6) {
      return;
    }
    this.techniques = this.toggle(this.techniques, id);
    this.persist();
    this.reload();
  }

  techniqueHint(): string {
    if (this.techniques.length === 1) {
      return "Seleccioná al menos 2 políticas para comparar, o deseleccioná todas para ver el conjunto completo.";
    }
    if (this.techniques.length >= 6) {
      return "Máximo 6 políticas en simultáneo.";
    }
    if (!this.techniques.length) {
      return "Sin selección se incluyen todas las técnicas con datos.";
    }
    return `${this.techniques.length} políticas en comparación.`;
  }

  toggleCompareTech(id: string): void {
    const next = this.toggle(this.compareTechs, id);
    this.compareTechs = next.slice(0, 3);
    if (this.compareQuery) {
      this.loadSide();
    }
  }

  isOn(list: string[], id: string): boolean {
    return list.includes(id);
  }

  onOrganismo(): void {
    this.persist();
    this.reload();
  }

  onLikert(): void {
    this.persist();
    this.reload();
  }

  onVolume(): void {
    this.monthlyVolume = Math.max(1, Number(this.monthlyVolume) || 50000);
    this.persist();
    this.reload();
  }

  reload(): void {
    this.loading.set(true);
    this.error.set("");
    this.lab.researchDashboard(this.queryParams()).subscribe({
      next: (payload) => {
        const dash = deepCamel(payload) as DashboardPayload;
        this.dash.set(dash);
        if (!this.compareQuery && dash.view4?.queries?.length) {
          this.compareQuery = dash.view4.queries[0].queryHash;
        }
        if (!this.compareTechs.length) {
          this.compareTechs = (dash.view4?.techniques ?? []).slice(0, 3);
        }
        this.loading.set(false);
        if (this.tab() === "v4" && this.compareQuery) {
          this.loadSide();
        }
      },
      error: () => {
        this.error.set(formatErrorForUi(clientError("LAB_HIPOTESIS_BOARD_FAILED")));
        this.loading.set(false);
      },
    });
  }

  loadSide(): void {
    if (!this.compareQuery) {
      this.side.set(null);
      return;
    }
    const techs = this.compareTechs.join(",");
    this.lab.researchSideBySide(this.compareQuery, techs || undefined).subscribe({
      next: (payload) => {
        const raw = deepCamel(payload) as { question?: string; columns?: SideColumn[] };
        this.side.set({ question: raw.question, columns: raw.columns ?? [] });
      },
      error: () => this.side.set(null),
    });
  }

  openInspect(row: Divergence): void {
    const id = row.scoreId || "";
    this.inspect.set(null);
    this.inspectError.set("");
    if (!id) {
      this.inspectError.set(formatErrorForUi(clientError("LAB_HIPOTESIS_INSPECT_NO_SCORE")));
      return;
    }
    this.lab.researchInspect(id).subscribe({
      next: (payload) => this.inspect.set(deepCamel(payload) as InspectCard),
      error: () => this.inspectError.set(formatErrorForUi(clientError("LAB_HIPOTESIS_INSPECT_FAILED"))),
    });
  }

  downloadResearch(): void {
    this.lab.downloadExport("research.csv");
  }

  downloadConfig(): void {
    this.lab.downloadPipelineConfig(this.queryParams());
  }

  retrievedText(card: InspectCard | null): string {
    if (!card) {
      return "";
    }
    const ctx = card.retrievedContext;
    if (Array.isArray(ctx)) {
      return ctx.map(String).join("\n\n");
    }
    return ctx == null ? "" : String(ctx);
  }

  words(text: string | undefined, deleted: string[] | undefined): Array<{ t: string; gone: boolean }> {
    const drop = new Set((deleted || []).map((w) => w.toLowerCase()));
    return (text || "").split(/\s+/).filter(Boolean).map((t) => ({
      t,
      gone: drop.has(t.toLowerCase()),
    }));
  }

  heatValue(row: HeatRow, tid: string): number | null {
    const values = row.values || {};
    if (tid in values) {
      return values[tid];
    }
    const camel = tid.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());
    const found = values[camel];
    return found == null ? null : found;
  }

  heatColor(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "#2a2a2a";
    }
    const t = Math.max(0, Math.min(1, Number(value)));
    const r = Math.round(200 * (1 - t));
    const g = Math.round(40 + 160 * t);
    return `rgb(${r}, ${g}, 70)`;
  }

  heatText(value: number | null | undefined): string {
    return value == null ? "—" : Number(value).toFixed(2);
  }

  bubbles(): Array<{ cx: number; cy: number; r: number; color: string; title: string }> {
    const width = 420;
    const height = 250;
    const pad = 36;
    const pts = (this.dash()?.view1?.bubbles ?? []).filter(
      (p) => p.xTTotalS != null && p.yFaithfulness != null,
    );
    const xs = pts.map((p) => Number(p.xTTotalS));
    const minX = Math.min(0, ...xs);
    const maxX = Math.max(0.01, ...xs);
    const spanX = maxX - minX || 1;
    const sizes = pts.map((p) => Number(p.sizeCrPct) || 0);
    const maxS = Math.max(1, ...sizes);
    return pts.map((p) => ({
      cx: pad + ((Number(p.xTTotalS) - minX) / spanX) * (width - pad * 2),
      cy: height - pad - Number(p.yFaithfulness) * (height - pad * 2),
      r: 7 + (Number(p.sizeCrPct) / maxS) * 14,
      color: this.colorFor(p.techniqueId),
      title: `${methodLabel(p.techniqueId)} · T=${this.num(p.xTTotalS, 3)}s · F=${this.num(p.yFaithfulness, 3)} · CR=${this.num(p.sizeCrPct, 1)}%`,
    }));
  }

  radarAxes(): RadarAxis[] {
    return (
      this.dash()?.view1?.radarAxes ?? [
        { id: "tokens", label: "Ahorro de tokens" },
        { id: "speed", label: "Velocidad (1/T_total)" },
        { id: "faithfulness", label: "Fidelidad RAGAS" },
        { id: "relevancy", label: "Relevancia de respuesta" },
        { id: "preference", label: "Preferencia tester" },
      ]
    );
  }

  radarPolys(): Array<{ points: string; color: string; id: string }> {
    const axes = this.radarAxes();
    const { cx, cy, r } = this.radarGeom();
    const rows = this.dash()?.view1?.radar ?? [];
    const n = axes.length || 5;
    return rows.map((row) => {
      const pts = axes.map((axis, i) => {
        const value = Number(row.values?.[axis.id] ?? 0) / 100;
        const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
        return `${cx + r * value * Math.cos(ang)},${cy + r * value * Math.sin(ang)}`;
      });
      return { points: pts.join(" "), color: this.colorFor(row.techniqueId), id: row.techniqueId };
    });
  }

  radarGuides(): string[] {
    const axes = this.radarAxes();
    const n = axes.length || 5;
    const { cx, cy, r } = this.radarGeom();
    const rings = [0.25, 0.5, 0.75, 1];
    return rings.map((scale) =>
      Array.from({ length: n }, (_, i) => {
        const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
        return `${cx + r * scale * Math.cos(ang)},${cy + r * scale * Math.sin(ang)}`;
      }).join(" "),
    );
  }

  radarLabels(): Array<{ x: number; y: number; label: string; anchor: string; dy: string }> {
    const axes = this.radarAxes();
    const n = axes.length || 1;
    const { cx, cy, labelR } = this.radarGeom();
    const shorts: Record<string, string> = {
      tokens: "Tokens",
      speed: "Velocidad",
      faithfulness: "Fidelidad",
      relevancy: "Relevancia",
      preference: "Preferencia",
    };
    return axes.map((axis, i) => {
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / n;
      const cos = Math.cos(ang);
      const sin = Math.sin(ang);
      return {
        x: cx + labelR * cos,
        y: cy + labelR * sin,
        label: shorts[axis.id] || axis.label,
        anchor: Math.abs(cos) < 0.35 ? "middle" : cos > 0 ? "start" : "end",
        dy: sin < -0.5 ? "-0.2em" : sin > 0.5 ? "0.85em" : "0.35em",
      };
    });
  }

  stackedMax(): number {
    return Math.max(0.01, ...this.stacked().map((r) => Number(r.tTotalS) || 0));
  }

  stackedWidth(part: number): number {
    return Math.max(0, (part / this.stackedMax()) * 100);
  }

  trendDots(): Array<{ cx: number; cy: number; color: string; title: string }> {
    const pts = this.dash()?.view2?.trend ?? [];
    const width = 420;
    const height = 220;
    const pad = 36;
    if (!pts.length) {
      return [];
    }
    const xs = pts.map((p) => Number(p.tokensPre) || 0);
    const ys = pts.map((p) => Number(p.tCompS) || 0);
    const minX = Math.min(...xs);
    const maxX = Math.max(minX + 1, ...xs);
    const maxY = Math.max(0.01, ...ys);
    return pts.map((p) => ({
      cx: pad + ((Number(p.tokensPre) - minX) / (maxX - minX)) * (width - pad * 2),
      cy: height - pad - (Number(p.tCompS) / maxY) * (height - pad * 2),
      color: this.colorFor(p.techniqueId),
      title: `${methodLabel(p.techniqueId)} · ${p.tokensPre} tok · ${this.num(p.tCompS, 3)}s`,
    }));
  }

  trendLines(): Array<{ points: string; color: string; id: string }> {
    const pts = this.dash()?.view2?.trend ?? [];
    const width = 420;
    const height = 220;
    const pad = 36;
    if (!pts.length) {
      return [];
    }
    const xs = pts.map((p) => Number(p.tokensPre) || 0);
    const ys = pts.map((p) => Number(p.tCompS) || 0);
    const minX = Math.min(...xs);
    const maxX = Math.max(minX + 1, ...xs);
    const maxY = Math.max(0.01, ...ys);
    const groups = new Map<string, TrendPoint[]>();
    for (const point of pts) {
      const list = groups.get(point.techniqueId) ?? [];
      list.push(point);
      groups.set(point.techniqueId, list);
    }
    return [...groups.entries()].map(([id, list]) => {
      const sorted = [...list].sort((a, b) => Number(a.tokensPre) - Number(b.tokensPre));
      const points = sorted
        .map((p) => {
          const x = pad + ((Number(p.tokensPre) - minX) / (maxX - minX)) * (width - pad * 2);
          const y = height - pad - (Number(p.tCompS) / maxY) * (height - pad * 2);
          return `${x},${y}`;
        })
        .join(" ");
      return { id, points, color: this.colorFor(id) };
    });
  }

  dualBars(): Array<{ x: number; h: number; w: number; color: string; label: string; likert: string }> {
    const rows = this.dual();
    const w = 420;
    const pad = 36;
    const inner = w - pad * 2;
    const slot = rows.length ? inner / rows.length : inner;
    const barW = Math.max(14, Math.min(28, slot * 0.55));
    return rows.map((row, i) => ({
      x: pad + i * slot + (slot - barW) / 2,
      h: ((Number(row.likertMean) || 0) / 5) * 160,
      w: barW,
      color: this.colorFor(row.techniqueId),
      label: this.shortLabel(row.techniqueId),
      likert: this.num(row.likertMean, 2),
    }));
  }

  shortLabel(id: string | null | undefined): string {
    const label = methodLabel(id);
    return label.length > 12 ? `${label.slice(0, 10)}…` : label;
  }

  dualLine(): string {
    const rows = this.dual();
    const w = 420;
    const pad = 36;
    const inner = w - pad * 2;
    const slot = rows.length ? inner / rows.length : inner;
    return rows
      .map((row, i) => {
        const x = pad + i * slot + slot * 0.5;
        const y = 200 - (Number(row.ragasCombo) || 0) * 160;
        return `${x},${y}`;
      })
      .join(" ");
  }

  legend(): Array<{ id: string; label: string; color: string }> {
    const ids = [
      ...new Set([
        ...(this.dash()?.view1?.bubbles ?? []).map((p) => p.techniqueId),
        ...this.techniqueFacets(),
      ]),
    ].filter(Boolean);
    return ids.map((id) => ({ id, label: methodLabel(id), color: this.colorFor(id) }));
  }

  num(value: number | null | undefined, digits = 2): string {
    if (value == null || Number.isNaN(Number(value))) {
      return "—";
    }
    return Number(value).toFixed(digits);
  }

  pct(value: number | null | undefined): string {
    if (value == null || Number.isNaN(Number(value))) {
      return "—";
    }
    return `${Math.round(Number(value) * 100)} %`;
  }

  money(value: number | null | undefined): string {
    if (value == null || Number.isNaN(Number(value))) {
      return "—";
    }
    return `US$ ${Number(value).toFixed(2)}`;
  }

  private queryParams(): Record<string, string | number> {
    const params: Record<string, string | number> = {
      monthly_volume: this.monthlyVolume,
    };
    if (this.organismo) {
      params["organismo"] = this.organismo;
    }
    if (this.complexities.length) {
      params["complexity"] = this.complexities.join(",");
    }
    if (this.techniques.length) {
      params["techniques"] = this.techniques.join(",");
    }
    if (this.likertPreset === "lt3") {
      params["likert_max"] = 3;
    } else if (this.likertPreset === "ge4") {
      params["likert_min"] = 4;
    } else if (this.likertPreset === "mid") {
      params["likert_min"] = 3;
    }
    return params;
  }

  private toggle(list: string[], id: string): string[] {
    return list.includes(id) ? list.filter((item) => item !== id) : [...list, id];
  }

  private persist(): void {
    const payload: SavedFilters = {
      organismo: this.organismo,
      complexity: this.complexities,
      techniques: this.techniques,
      likertPreset: this.likertPreset,
      monthlyVolume: this.monthlyVolume,
    };
    try {
      sessionStorage.setItem(FILTER_KEY, JSON.stringify(payload));
    } catch {
      /* ignore */
    }
  }

  private restore(): void {
    try {
      const raw = sessionStorage.getItem(FILTER_KEY);
      if (raw) {
        const saved = JSON.parse(raw) as SavedFilters;
        this.organismo = saved.organismo || "";
        this.complexities = saved.complexity || [];
        this.techniques = saved.techniques || [];
        this.likertPreset = saved.likertPreset || "all";
        this.monthlyVolume = saved.monthlyVolume || 50000;
      }
      const tab = sessionStorage.getItem(TAB_KEY) as TabId | null;
      if (tab && ["v1", "v2", "v3", "v4", "v5"].includes(tab)) {
        this.tab.set(tab);
      }
    } catch {
      /* ignore */
    }
  }

  private radarGeom(): { cx: number; cy: number; r: number; labelR: number } {
    return { cx: 210, cy: 200, r: 112, labelR: 148 };
  }

  private colorFor(id: string): string {
    let hash = 0;
    for (let i = 0; i < id.length; i += 1) {
      hash = (hash + id.charCodeAt(i) * (i + 1)) % COLORS.length;
    }
    return COLORS[hash];
  }
}
