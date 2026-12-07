import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { TipComponent } from "../../components/tip/tip.component";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import { deepCamel } from "../../lab-map";
import { methodLabel } from "../../method-label";
import { clientError, formatErrorForUi } from "../../error-report";
import { TIPS } from "../../metric-tips";

type TabId = "v1" | "vficha" | "v2" | "vcost" | "vlikert" | "v3" | "v4" | "v5";
type LikertPreset = "all" | "lt3" | "ge4" | "mid";

interface SummaryLine {
  kind: "faster" | "slower" | "tokens_down" | "tokens_up" | "cheaper" | "costlier" | "neutral" | "lead";
  text: string;
}

interface ContrastBar {
  id: string;
  label: string;
  valueLabel: string;
  pct: number;
  color: string;
  hint: string;
}

interface ExecutiveHighlight {
  id: string;
  title: string;
  technique: string;
  value: string;
  note: string;
  tone: "good" | "bad" | "neutral";
}

interface ExecutiveHighlightSection {
  id: "speed" | "compression" | "quality" | "likert" | "selection";
  title: string;
  caption: string;
  items: ExecutiveHighlight[];
}

interface ExecutiveMatrixRow {
  id: string;
  label: string;
  nLabel: string;
  timeLabel: string;
  timePct: number;
  timeColor: string;
  crLabel: string;
  crPct: number;
  crColor: string;
  costLabel: string;
  costPct: number;
  costColor: string;
  qualityLabel: string;
  qualityPct: number;
  qualityColor: string;
  selectLabel: string;
  selectPct: number;
  selectColor: string;
  vsIdentity: string;
  hint: string;
}

/** Orden canónico freeze_six (+ extras al final) para alinear lecturas horizontales. */
const EXEC_TECH_ORDER = [
  "identity",
  "truncate_chars",
  "llmlingua2",
  "pruning",
  "rerank_then_llmlingua2",
  "rerank_then_summarization",
  "rerank_then_truncate",
];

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
  tokensPreMean?: number | null;
  tokensPostMean?: number | null;
  tokensInSum?: number | null;
  tokensOutSum?: number | null;
  crPct?: number | null;
  tCompS?: number | null;
  tInfS?: number | null;
  tTotalS?: number | null;
  faithfulness?: number | null;
  answerRelevancy?: number | null;
  contextPrecision?: number | null;
  likertMean?: number | null;
  nLikert?: number | null;
  winRate?: number | null;
  nSelected?: number | null;
  selectRate?: number | null;
  cost1kUsd?: number | null;
  costClaudeUsd?: number | null;
  costSumUsd?: number | null;
  overheadPct?: number | null;
  deltaTNetoS?: number | null;
  deltaCUsd?: number | null;
  deltaCSumUsd?: number | null;
  efficiencyUsdPerS?: number | null;
  n?: number;
}

/** Ficha promedio por técnica (layout 2 columnas). */
interface TechniqueFicha {
  id: string;
  label: string;
  used: number;
  selected: number;
  selectPct: string;
  faithfulness: string;
  relevancy: string;
  precision: string;
  tComp: string;
  tInf: string;
  tTotal: string;
  compression: string;
  tokens: string;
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

interface CoincidenceRow {
  id: string;
  situation: string;
  n: number;
  meaning: string;
}

interface LikertTechRow {
  techniqueId: string;
  n?: number;
  nLikert?: number;
  likertMean?: number | null;
  likertUtilidadMean?: number | null;
  likertCompletitudMean?: number | null;
  winRate?: number | null;
  /** Posición 1..n al ordenar por una dimensión Likert. */
  rank?: number;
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
  viewLikert?: {
    kpis?: {
      nLikert?: number;
      meanOverall?: number | null;
      meanUtilidad?: number | null;
      meanCompletitud?: number | null;
      bestTechniqueId?: string | null;
      bestLikertMean?: number | null;
      worstTechniqueId?: string | null;
      worstLikertMean?: number | null;
    };
    distribution?: Array<{ score: number; n: number }>;
    techniques?: LikertTechRow[];
    ranking?: LikertTechRow[];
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
  imports: [PageFrameComponent, FormsModule, DataTableComponent, TipComponent],
  templateUrl: "./hipotesis.view.html",
  styleUrl: "./hipotesis.view.css",
})
export class HipotesisViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly methodLabel = methodLabel;
  protected readonly tips = TIPS;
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
    { id: "v1", label: "Ejecutivo", hint: "Resumen: tokens, tiempo, costo y calidad entre técnicas" },
    { id: "vficha", label: "Ficha", hint: "Promedios RAGAS + compresión + tiempos por técnica" },
    { id: "v2", label: "Latencia", hint: "Solo tiempos: T_comp, T_inf y total" },
    { id: "vcost", label: "Costo", hint: "Tokens in/out y costo estimado (promedio y total)" },
    { id: "vlikert", label: "Likert", hint: "Promedios humanos por técnica: overall, utilidad, completitud" },
    { id: "v3", label: "Cuali vs cuanti", hint: "¿Coincide el tester con el juez RAGAS?" },
    { id: "v4", label: "Tipología", hint: "Heatmap por estructura documental" },
    { id: "v5", label: "Producción", hint: "Matriz con calidad, reglas Adaptive-RAG y proyección" },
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

  protected readonly latencyColumns: DataTableColumn<TradeRow>[] = [
    {
      id: "pipeline",
      label: "Técnica",
      hint: "Política cuya latencia se descompone abajo.",
      get: (r) => methodLabel(r.pipeline || r.techniqueId),
    },
    {
      id: "tCompS",
      label: "T_comp (s)",
      hint: "Tiempo local de comprimir el contexto (S5) en este hardware. No incluye la API del LLM.",
      get: (r) => r.tCompS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "tInfS",
      label: "T_inf (s)",
      hint: "Tiempo de inferencia del LLM (S6): desde que se envía el prompt hasta la respuesta.",
      get: (r) => r.tInfS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "tTotalS",
      label: "T_total (s)",
      hint: "Suma T_comp + T_inf. Es la espera de esa política una vez listos los chunks.",
      get: (r) => r.tTotalS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "overheadPct",
      label: "Overhead %",
      hint: "Qué fracción del T_total es T_comp: (T_comp / T_total) × 100. Alto = la CPU local pesa mucho.",
      get: (r) => r.overheadPct,
      align: "right",
      format: (v) => this.num(v as number | null, 1),
    },
    {
      id: "deltaTNetoS",
      label: "ΔT vs identity (s)",
      hint: "Segundos ganados (+) o perdidos (−) respecto de no comprimir. Negativo = más lento que identity.",
      get: (r) => r.deltaTNetoS,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
  ];

  protected readonly costColumns: DataTableColumn<TradeRow>[] = [
    {
      id: "pipeline",
      label: "Técnica",
      hint: "Política de reducción en el corte filtrado.",
      get: (r) => methodLabel(r.pipeline || r.techniqueId),
    },
    {
      id: "n",
      label: "Preguntas (n)",
      hint: "Cuántas consultas tuvo esta técnica en el corte. El costo total depende de n: más apariciones ⇒ más gasto acumulado aunque el costo por consulta sea bajo.",
      get: (r) => r.n ?? 0,
      align: "right",
    },
    {
      id: "tokensInMean",
      label: "Tok. entrada (prom.)",
      hint: this.tips.tokensInAvg,
      get: (r) => this.tokensInMeanOf(r),
      align: "right",
      format: (v) => this.num(v as number | null, 0),
    },
    {
      id: "tokensOutMean",
      label: "Tok. salida (prom.)",
      hint: this.tips.tokensOutAvg,
      get: (r) => this.tokensOutMeanOf(r),
      align: "right",
      format: (v) => this.num(v as number | null, 0),
    },
    {
      id: "costClaudeUsd",
      label: "Costo / consulta",
      hint: this.tips.costAvgQuery,
      get: (r) => this.costOfRow(r),
      align: "right",
      format: (v) => this.num(v as number | null, 5),
    },
    {
      id: "costSumUsd",
      label: "Costo total",
      hint: this.tips.costTotalTech,
      get: (r) => this.costTotalOf(r),
      align: "right",
      format: (v) => this.num(v as number | null, 5),
    },
  ];

  protected readonly likertOverallColumns: DataTableColumn<LikertTechRow>[] = [
    {
      id: "rank",
      label: "#",
      hint: "Orden de mayor a menor promedio overall.",
      get: (r) => r.rank ?? "—",
      align: "right",
    },
    {
      id: "techniqueId",
      label: "Técnica",
      hint: "Política valorada por los testers a ciegas.",
      get: (r) => methodLabel(r.techniqueId),
    },
    {
      id: "nLikert",
      label: "n valoraciones",
      hint: this.tips.likertN,
      get: (r) => r.nLikert ?? 0,
      align: "right",
    },
    {
      id: "likertMean",
      label: "Promedio overall",
      hint: this.tips.likertOverall,
      get: (r) => r.likertMean,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
  ];

  protected readonly likertUtilidadColumns: DataTableColumn<LikertTechRow>[] = [
    {
      id: "rank",
      label: "#",
      hint: "Orden de mayor a menor promedio de utilidad.",
      get: (r) => r.rank ?? "—",
      align: "right",
    },
    {
      id: "techniqueId",
      label: "Técnica",
      hint: "Política valorada por los testers a ciegas.",
      get: (r) => methodLabel(r.techniqueId),
    },
    {
      id: "nLikert",
      label: "n valoraciones",
      hint: this.tips.likertN,
      get: (r) => r.nLikert ?? 0,
      align: "right",
    },
    {
      id: "likertUtilidadMean",
      label: "Promedio utilidad",
      hint: this.tips.likertUtilidad,
      get: (r) => r.likertUtilidadMean,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
  ];

  protected readonly likertCompletitudColumns: DataTableColumn<LikertTechRow>[] = [
    {
      id: "rank",
      label: "#",
      hint: "Orden de mayor a menor promedio de completitud.",
      get: (r) => r.rank ?? "—",
      align: "right",
    },
    {
      id: "techniqueId",
      label: "Técnica",
      hint: "Política valorada por los testers a ciegas.",
      get: (r) => methodLabel(r.techniqueId),
    },
    {
      id: "nLikert",
      label: "n valoraciones",
      hint: this.tips.likertN,
      get: (r) => r.nLikert ?? 0,
      align: "right",
    },
    {
      id: "likertCompletitudMean",
      label: "Promedio completitud",
      hint: this.tips.likertCompletitud,
      get: (r) => r.likertCompletitudMean,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
  ];

  protected readonly dualCompareColumns: DataTableColumn<DualPoint>[] = [
    {
      id: "techniqueId",
      label: "Técnica",
      hint: "Política de reducción comparada.",
      get: (r) => methodLabel(r.techniqueId),
    },
    {
      id: "likertMean",
      label: "Promedio humano (Likert)",
      hint: "Promedio 1–5 que dieron los testers a esa técnica.",
      get: (r) => r.likertMean,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
    {
      id: "ragasCombo",
      label: "Promedio automático (RAGAS)",
      hint: "Combo RAGAS 0–1 (Faithfulness + Relevancy) de esa técnica.",
      get: (r) => r.ragasCombo,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
  ];

  protected readonly coincidenceColumns: DataTableColumn<CoincidenceRow>[] = [
    {
      id: "situation",
      label: "Situación",
      hint: "Cómo quedaron tester y juez automático en esa respuesta.",
      get: (r) => r.situation,
    },
    {
      id: "n",
      label: "Cantidad",
      hint: "Respuestas del corte filtrado en esa situación.",
      get: (r) => r.n,
      align: "right",
    },
    {
      id: "meaning",
      label: "Qué significa",
      hint: "Lectura práctica para la tesis / el lab.",
      get: (r) => r.meaning,
    },
  ];

  protected readonly divColumns: DataTableColumn<Divergence>[] = [
    {
      id: "question",
      label: "Pregunta",
      hint: "Consulta evaluada por el tester y por RAGAS.",
      get: (r) => r.question || r.queryId || r.scoreId,
    },
    {
      id: "techniqueId",
      label: "Técnica",
      hint: "Política con la que se generó esa respuesta.",
      get: (r) => methodLabel(r.techniqueId),
    },
    {
      id: "likertOverall",
      label: "Humano",
      hint: "Likert overall 1–5 del tester.",
      get: (r) => r.likertOverall,
      align: "right",
      format: (v) => this.num(v as number | null, 2),
    },
    {
      id: "faithfulness",
      label: "RAGAS",
      hint: "Faithfulness 0–1 del juez automático.",
      get: (r) => r.faithfulness ?? r.ragasCombo,
      align: "right",
      format: (v) => this.num(v as number | null, 3),
    },
    {
      id: "divergence",
      label: "Diferencia",
      hint: "|Likert normalizado − RAGAS|. Se listan si ≥ 0,35.",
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
    this.data.enter("hipotesis");
    const cached = this.data.research().snapshot() as DashboardPayload | null;
    if (cached && !Object.keys(this.queryParams()).filter((k) => k !== "monthly_volume").length) {
      this.dash.set(cached);
    }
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

  /** Filas del ejecutivo / tablas en orden canónico (lectura horizontal estable). */
  orderedTradeRowsPublic(): TradeRow[] {
    return this.orderedTradeRows();
  }

  /** Fichas promedio por técnica (2 columnas). */
  techniqueFichas(): TechniqueFicha[] {
    return this.orderedTradeRows().map((row) => {
      const id = this.techId(row);
      const used = Number(row.n) || 0;
      const selected =
        row.nSelected != null && Number.isFinite(Number(row.nSelected))
          ? Math.round(Number(row.nSelected))
          : row.winRate != null && used > 0
            ? Math.round(Number(row.winRate) * used)
            : 0;
      const selectPct =
        row.selectRate != null
          ? this.pct(row.selectRate)
          : used > 0
            ? this.pct(selected / used)
            : this.pct(row.winRate);
      const pre = row.tokensPreMean ?? row.tokensInMean;
      const post = row.tokensPostMean;
      const tokens =
        pre != null && post != null
          ? `${this.num(pre, 0)} → ${this.num(post, 0)} tok`
          : pre != null
            ? `${this.num(pre, 0)} tok`
            : "—";
      const cr =
        row.crPct != null && Number.isFinite(Number(row.crPct))
          ? `${this.num(row.crPct, 1)} %`
          : "—";
      return {
        id,
        label: methodLabel(id),
        used,
        selected,
        selectPct,
        faithfulness: this.pct01(row.faithfulness),
        relevancy: this.pct01(row.answerRelevancy),
        precision: this.pct01(row.contextPrecision),
        tComp: this.fmtSeconds(row.tCompS),
        tInf: this.fmtSeconds(row.tInfS),
        tTotal: this.fmtSeconds(row.tTotalS),
        compression: cr,
        tokens,
      };
    });
  }

  trackFicha = (row: TechniqueFicha) => row.id;

  /** Filas de latencia: preferir view2; si no hay, reutilizar la tabla de trade-off. */
  latencyRows(): TradeRow[] {
    const fromProfit = this.dash()?.view2?.profitability ?? [];
    if (fromProfit.length) {
      return fromProfit;
    }
    return this.tradeRows();
  }

  costRows(): TradeRow[] {
    return this.tradeRows();
  }

  stacked(): StackedBar[] {
    return this.dash()?.view2?.stacked ?? [];
  }

  /** @deprecated Usar latencyRows; se mantiene por compatibilidad interna. */
  profitRows(): TradeRow[] {
    return this.latencyRows();
  }

  /**
   * Hallazgos agrupados: Velocidad, Compresión de tokens, Calidad, Selección.
   * En cada sección: mejor vs peor del set filtrado.
   */
  executiveHighlightSections(): ExecutiveHighlightSection[] {
    const rows = this.orderedTradeRows();
    const emptyNote =
      "Elegí al menos 2 políticas en el filtro o esperá datos de compare.";
    if (rows.length < 2) {
      return [
        {
          id: "speed",
          title: "Velocidad",
          caption: "Quién responde antes (T_total = T_comp + T_inf).",
          items: [
            {
              id: "empty",
              title: "Sin contraste",
              technique: "—",
              value: "—",
              note: emptyNote,
              tone: "neutral",
            },
          ],
        },
      ];
    }

    const sections: ExecutiveHighlightSection[] = [];

    // —— Velocidad ——
    const speedItems: ExecutiveHighlight[] = [];
    const byTime = [...rows].sort(
      (a, b) => (Number(a.tTotalS) || Infinity) - (Number(b.tTotalS) || Infinity),
    );
    const fast = byTime[0];
    const slow = byTime[byTime.length - 1];
    if (fast && Number.isFinite(Number(fast.tTotalS))) {
      speedItems.push({
        id: "fast",
        title: "Más rápida",
        technique: methodLabel(this.techId(fast)),
        value: `${this.num(fast.tTotalS, 3)} s`,
        note: "Menor T_total",
        tone: "good",
      });
    }
    if (slow && fast && this.techId(slow) !== this.techId(fast) && Number.isFinite(Number(slow.tTotalS))) {
      const f = Number(fast.tTotalS) || 1;
      const rel = ((Number(slow.tTotalS) - f) / f) * 100;
      speedItems.push({
        id: "slow",
        title: "Más lenta",
        technique: methodLabel(this.techId(slow)),
        value: `${this.num(slow.tTotalS, 3)} s`,
        note: `+${this.num(rel, 0)} % vs la más rápida`,
        tone: "bad",
      });
    }
    sections.push({
      id: "speed",
      title: "Velocidad",
      caption: "T_total",
      items: speedItems,
    });

    // —— Compresión de tokens ——
    const crItems: ExecutiveHighlight[] = [];
    const byCr = [...rows].sort((a, b) => (Number(b.crPct) || 0) - (Number(a.crPct) || 0));
    const mostCut = byCr[0];
    const leastCut = byCr[byCr.length - 1];
    if (mostCut && Number.isFinite(Number(mostCut.crPct))) {
      crItems.push({
        id: "cr-high",
        title: "Más recorte",
        technique: methodLabel(this.techId(mostCut)),
        value: `${this.num(mostCut.crPct, 1)} %`,
        note: `≈ ${this.num(mostCut.tokensInMean, 0)} tok prompt`,
        tone: "good",
      });
    }
    if (
      leastCut &&
      mostCut &&
      this.techId(leastCut) !== this.techId(mostCut) &&
      Number.isFinite(Number(leastCut.crPct))
    ) {
      crItems.push({
        id: "cr-low",
        title: "Menos recorte",
        technique: methodLabel(this.techId(leastCut)),
        value: `${this.num(leastCut.crPct, 1)} %`,
        note: Number(leastCut.crPct) <= 0.5 ? "Casi sin comprimir" : "Menor %CR del set",
        tone: "bad",
      });
    }
    sections.push({
      id: "compression",
      title: "Compresión de tokens",
      caption: "%CR",
      items: crItems,
    });

    // —— Calidad (RAGAS) ——
    const qualityItems: ExecutiveHighlight[] = [];
    const withQ = rows.filter((r) => this.qualityOfRow(r) != null);
    if (withQ.length) {
      const byQ = [...withQ].sort(
        (a, b) => Number(this.qualityOfRow(b)) - Number(this.qualityOfRow(a)),
      );
      const bestQ = byQ[0];
      const worstQ = byQ[byQ.length - 1];
      qualityItems.push({
        id: "q-high",
        title: "Mayor fidelidad",
        technique: methodLabel(this.techId(bestQ)),
        value: this.num(this.qualityOfRow(bestQ), 3),
        note: "Faithfulness RAGAS 0–1",
        tone: "good",
      });
      if (worstQ && this.techId(worstQ) !== this.techId(bestQ)) {
        qualityItems.push({
          id: "q-low",
          title: "Menor fidelidad",
          technique: methodLabel(this.techId(worstQ)),
          value: this.num(this.qualityOfRow(worstQ), 3),
          note: "Faithfulness más bajo",
          tone: "bad",
        });
      }
    } else {
      qualityItems.push({
        id: "q-empty",
        title: "Sin RAGAS",
        technique: "—",
        value: "—",
        note: "Sin Faithfulness en el filtro",
        tone: "neutral",
      });
    }
    sections.push({
      id: "quality",
      title: "Calidad (RAGAS)",
      caption: "Faithfulness",
      items: qualityItems,
    });

    // —— Likert (media de todas las puntuaciones 1–5 por técnica) ——
    const likertItems: ExecutiveHighlight[] = [];
    const withL = rows.filter((r) => this.likertOfRow(r) != null);
    if (withL.length) {
      const byL = [...withL].sort(
        (a, b) => Number(this.likertOfRow(b)) - Number(this.likertOfRow(a)),
      );
      const bestL = byL[0];
      const worstL = byL[byL.length - 1];
      const nBest = this.likertNOfRow(bestL);
      likertItems.push({
        id: "lk-high",
        title: "Mayor media",
        technique: methodLabel(this.techId(bestL)),
        value: this.num(this.likertOfRow(bestL), 2),
        note:
          nBest > 0
            ? `Media de ${nBest} puntuaciones Likert (1–5) de esa técnica en el corte.`
            : "Media de todas las puntuaciones Likert (1–5) de esa técnica.",
        tone: "good",
      });
      if (worstL && this.techId(worstL) !== this.techId(bestL)) {
        const nWorst = this.likertNOfRow(worstL);
        likertItems.push({
          id: "lk-low",
          title: "Menor media",
          technique: methodLabel(this.techId(worstL)),
          value: this.num(this.likertOfRow(worstL), 2),
          note:
            nWorst > 0
              ? `Media de ${nWorst} puntuaciones Likert (1–5) de esa técnica en el corte.`
              : "Media de todas las puntuaciones Likert (1–5) de esa técnica.",
          tone: "bad",
        });
      }
    } else {
      likertItems.push({
        id: "lk-empty",
        title: "Sin Likert",
        technique: "—",
        value: "—",
        note: "Sin puntuaciones humanas en el filtro.",
        tone: "neutral",
      });
    }
    sections.push({
      id: "likert",
      title: "Likert",
      caption: "Media 1–5 · todas las puntuaciones por técnica",
      items: likertItems,
    });

    // —— Selección ——
    const selItems: ExecutiveHighlight[] = [];
    const withS = rows.filter((r) => this.selectOfRow(r) != null);
    if (withS.length) {
      const byS = [...withS].sort(
        (a, b) => Number(this.selectOfRow(b)) - Number(this.selectOfRow(a)),
      );
      const mostSel = byS[0];
      const leastSel = byS[byS.length - 1];
      selItems.push({
        id: "sel-high",
        title: "Más seleccionada",
        technique: methodLabel(this.techId(mostSel)),
        value: this.pct(this.selectOfRow(mostSel)),
        note: "Win-rate compare",
        tone: "good",
      });
      if (leastSel && this.techId(leastSel) !== this.techId(mostSel)) {
        selItems.push({
          id: "sel-low",
          title: "Menos seleccionada",
          technique: methodLabel(this.techId(leastSel)),
          value: this.pct(this.selectOfRow(leastSel)),
          note: "Menor win-rate",
          tone: "bad",
        });
      }
    } else {
      selItems.push({
        id: "sel-empty",
        title: "Sin selecciones",
        technique: "—",
        value: "—",
        note: "Sin win-rate",
        tone: "neutral",
      });
    }
    sections.push({
      id: "selection",
      title: "Selección",
      caption: "Win-rate",
      items: selItems,
    });

    return sections;
  }

  /** Lista plana (compat); preferí executiveHighlightSections(). */
  executiveHighlights(): ExecutiveHighlight[] {
    return this.executiveHighlightSections().flatMap((s) => s.items);
  }

  /**
   * Matriz horizontal: una fila = una técnica (mismo orden en todas las columnas).
   * Columnas: tiempo, compresión, USD, calidad (F), selecciones (win-rate).
   */
  executiveMatrix(): ExecutiveMatrixRow[] {
    const rows = this.orderedTradeRows();
    if (!rows.length) {
      return [];
    }
    const times = rows.map((r) => Number(r.tTotalS));
    const crs = rows.map((r) => Number(r.crPct));
    const costs = rows.map((r) => this.costOfRow(r) ?? NaN);
    const qualities = rows.map((r) => this.qualityOfRow(r) ?? NaN);
    const selects = rows.map((r) => this.selectOfRow(r) ?? NaN);
    const maxT = Math.max(0.000001, ...times.filter((v) => Number.isFinite(v)).map((v) => Math.abs(v)));
    const maxCr = Math.max(0.000001, ...crs.filter((v) => Number.isFinite(v)).map((v) => Math.abs(v)));
    const maxC = Math.max(
      0.000001,
      ...costs.filter((v) => Number.isFinite(v)).map((v) => Math.abs(v)),
    );
    const identity = rows.find((r) => this.techId(r) === "identity") ?? null;
    const baseT = identity ? Number(identity.tTotalS) : NaN;
    const baseC = identity ? this.costOfRow(identity) : null;
    const baseQ = identity ? this.qualityOfRow(identity) : null;

    return rows.map((row) => {
      const id = this.techId(row);
      const t = Number(row.tTotalS);
      const cr = Number(row.crPct);
      const cost = this.costOfRow(row);
      const quality = this.qualityOfRow(row);
      const select = this.selectOfRow(row);
      const n = Number(row.n);
      const vsParts: string[] = [];
      if (id !== "identity" && Number.isFinite(baseT) && baseT > 0 && Number.isFinite(t)) {
        const rel = ((t - baseT) / baseT) * 100;
        vsParts.push(
          rel <= -3
            ? `${this.num(Math.abs(rel), 0)} % más rápida`
            : rel >= 3
              ? `${this.num(rel, 0)} % más lenta`
              : "tiempo ≈ identity",
        );
      }
      if (id !== "identity" && baseC != null && baseC > 0 && cost != null) {
        const relC = ((cost - baseC) / baseC) * 100;
        vsParts.push(
          relC <= -3
            ? `${this.num(Math.abs(relC), 0)} % más barata`
            : relC >= 3
              ? `${this.num(relC, 0)} % más cara`
              : "costo ≈ identity",
        );
      }
      if (id !== "identity" && baseQ != null && baseQ > 0 && quality != null) {
        const relQ = ((quality - baseQ) / baseQ) * 100;
        vsParts.push(
          relQ >= 3
            ? `Faithfulness ${this.num(relQ, 0)} % más alto`
            : relQ <= -3
              ? `Faithfulness ${this.num(Math.abs(relQ), 0)} % más bajo`
              : "Faithfulness ≈ identity",
        );
      }
      if (id === "identity") {
        vsParts.push("Línea base (sin comprimir)");
      }
      return {
        id,
        label: methodLabel(id),
        nLabel: Number.isFinite(n) && n > 0 ? `n=${Math.round(n)}` : "n=—",
        timeLabel: Number.isFinite(t) ? `${this.num(t, 3)} s` : "—",
        timePct: Number.isFinite(t) ? Math.max(6, (Math.abs(t) / maxT) * 100) : 0,
        timeColor: this.scaleTraffic(t, times, true),
        crLabel: Number.isFinite(cr) ? `${this.num(cr, 1)} %` : "—",
        crPct: Number.isFinite(cr) ? Math.max(6, (Math.abs(cr) / maxCr) * 100) : 0,
        crColor: this.scaleTraffic(cr, crs, false),
        costLabel: cost != null ? `US$ ${this.num(cost, 5)}` : "—",
        costPct: cost != null ? Math.max(6, (Math.abs(cost) / maxC) * 100) : 0,
        costColor: this.scaleTraffic(cost ?? NaN, costs, true),
        qualityLabel: quality != null ? this.num(quality, 3) : "—",
        qualityPct: quality != null ? Math.max(6, Math.min(100, quality * 100)) : 0,
        qualityColor: this.scaleTraffic(quality ?? NaN, qualities, false),
        selectLabel: select != null ? this.pct(select) : "—",
        selectPct: select != null ? Math.max(6, Math.min(100, select * 100)) : 0,
        selectColor: this.scaleTraffic(select ?? NaN, selects, false),
        vsIdentity: vsParts.join(" · ") || "—",
        hint: `${methodLabel(id)} (${Number.isFinite(n) ? "n=" + Math.round(n) : "n=—"}): tiempo ${Number.isFinite(t) ? this.num(t, 3) + " s" : "—"}, CR ${Number.isFinite(cr) ? this.num(cr, 1) + " %" : "—"}, costo ${cost != null ? "US$ " + this.num(cost, 5) : "—"}, F ${quality != null ? this.num(quality, 3) : "—"}, selecciones ${select != null ? this.pct(select) : "—"}.`,
      };
    });
  }

  /** @deprecated Preferí executiveMatrix / executiveHighlights. */
  executiveSummary(): SummaryLine[] {
    return this.executiveHighlights().map((h) => ({
      kind: h.tone === "good" ? "lead" : h.tone === "bad" ? "slower" : "neutral",
      text: `${h.title}: ${h.technique} (${h.value}). ${h.note}`,
    }));
  }

  contrastBarsTime(): ContrastBar[] {
    return this.buildContrastBars(
      this.orderedTradeRows(),
      (r) => Number(r.tTotalS),
      (v) => `${this.num(v, 3)} s`,
      "T_total: espera de esa política (T_comp + T_inf). Barra más larga = más lenta. Verde = más rápida; rojo = más lenta.",
      true,
    );
  }

  contrastBarsTokens(): ContrastBar[] {
    return this.buildContrastBars(
      this.orderedTradeRows(),
      (r) => Number(r.crPct),
      (v) => `${this.num(v, 1)} %`,
      "% de compresión. Barra más larga = más tokens sacados. Verde = más recorte; rojo = poco o nada (p. ej. identity).",
      false,
    );
  }

  contrastBarsCost(): ContrastBar[] {
    return this.buildContrastBars(
      this.orderedTradeRows(),
      (r) => this.costOfRow(r) ?? NaN,
      (v) => `US$ ${this.num(v, 5)}`,
      "USD/consulta. Barra más larga = más cara. Verde = más barata; rojo = más cara (identity suele quedar en rojo).",
      true,
    );
  }

  /** Tokens de entrada promedio por consulta (prompt = plantilla + pregunta + contexto). */
  costTokensInBars(): ContrastBar[] {
    return this.buildContrastBars(
      this.costRows(),
      (r) => this.tokensInMeanOf(r) ?? NaN,
      (v) => `${this.num(v, 0)} tok`,
      this.tips.tokensInAvg,
      true,
    );
  }

  /** Tokens de salida promedio por consulta (completion del modelo). */
  costTokensOutBars(): ContrastBar[] {
    return this.buildContrastBars(
      this.costRows(),
      (r) => this.tokensOutMeanOf(r) ?? NaN,
      (v) => `${this.num(v, 0)} tok`,
      this.tips.tokensOutAvg,
      true,
    );
  }

  /** Costo estimado medio por consulta (tarifa × tokens in/out). */
  costAvgQueryBars(): ContrastBar[] {
    return this.buildContrastBars(
      this.costRows(),
      (r) => this.costOfRow(r) ?? NaN,
      (v) => `US$ ${this.num(v, 5)}`,
      this.tips.costAvgQuery,
      true,
    );
  }

  /**
   * Costo total de la técnica en el corte (= costo/consulta × n).
   * La etiqueta incluye n para no confundir volumen con precio unitario.
   */
  costTotalTechBars(): ContrastBar[] {
    const rows = this.orderedTradeRows(this.costRows());
    const mapped = rows
      .map((row) => {
        const id = this.techId(row);
        const total = this.costTotalOf(row);
        const n = Number(row.n) || 0;
        return {
          id,
          label: methodLabel(id),
          raw: total == null ? NaN : total,
          n,
          unit: this.costOfRow(row),
        };
      })
      .filter((r) => r.id && Number.isFinite(r.raw) && !Number.isNaN(r.raw));
    if (!mapped.length) {
      return [];
    }
    const values = mapped.map((r) => r.raw);
    const max = Math.max(...values.map((v) => Math.abs(v)), 0.000001);
    return mapped.map((r) => ({
      id: r.id,
      label: r.label,
      valueLabel: `US$ ${this.num(r.raw, 5)} · n=${r.n}`,
      pct: Math.max(4, (Math.abs(r.raw) / max) * 100),
      color: this.scaleTraffic(r.raw, values, true),
      hint:
        `${r.label}: costo total ≈ US$ ${this.num(r.raw, 5)} ` +
        `(${r.unit != null ? "US$ " + this.num(r.unit, 5) + "/consulta" : "sin unitario"} × ${r.n} preguntas). ` +
        this.tips.costTotalTech,
    }));
  }

  /** @deprecated Preferí costAvgQueryBars. */
  costContrastBars(): ContrastBar[] {
    return this.costAvgQueryBars();
  }

  /** @deprecated La vista Costo ya no muestra ΔC; se mantiene por compat. */
  costDeltaBars(): ContrastBar[] {
    return [];
  }

  dual(): DualPoint[] {
    return this.dash()?.view3?.dualAxis ?? [];
  }

  /** Promedios humano vs RAGAS por técnica, ordenados por Likert desc. */
  dualCompareRows(): DualPoint[] {
    return [...this.dual()].sort((a, b) => {
      const av = a.likertMean;
      const bv = b.likertMean;
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      return bv - av;
    });
  }

  trackDual = (row: DualPoint) => row.techniqueId;

  /** Resumen legible de la matriz de confusión. */
  coincidenceRows(): CoincidenceRow[] {
    const c = this.confusion();
    return [
      {
        id: "highHigh",
        situation: "Ambos altos",
        n: c.highHigh ?? 0,
        meaning: "Tester contento y RAGAS también — acuerdo bueno.",
      },
      {
        id: "highLow",
        situation: "Humano alto · RAGAS bajo",
        n: c.highLow ?? 0,
        meaning: "Al tester le sirvió, pero el juez automático castiga — revisar si RAGAS es demasiado estricto.",
      },
      {
        id: "lowHigh",
        situation: "Humano bajo · RAGAS alto",
        n: c.lowHigh ?? 0,
        meaning: "El juez aprueba, el tester no — posible falso positivo de RAGAS.",
      },
      {
        id: "lowLow",
        situation: "Ambos bajos",
        n: c.lowLow ?? 0,
        meaning: "Ambos coinciden en que la respuesta fue mala.",
      },
    ];
  }

  trackCoincidence = (row: CoincidenceRow) => row.id;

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
    return (
      this.dash()?.view2?.hardware ||
      this.dash()?.hardware ||
      "Hostinger KVM8 · modular retune (API 1.6CPU/4g · S4×2@1.0 · prune 1.3 · LL 2.0 pool4 · summ 0.5)"
    );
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
    const params = this.queryParams();
    this.data.research$(params).subscribe({
      next: (payload) => {
        const dash = payload as DashboardPayload;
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

  /** Segundos ganados (+) o perdidos (−) vs identity. Verde = más rápida. */
  latencyDeltaBars(): ContrastBar[] {
    const rows = this.orderedLatencyRows().filter(
      (r) => (r.techniqueId || r.pipeline) !== "identity",
    );
    const deltas = rows
      .map((r) => {
        const id = r.techniqueId || r.pipeline || "";
        const raw = Number(r.deltaTNetoS);
        return { id, label: methodLabel(id), raw };
      })
      .filter((r) => r.id && Number.isFinite(r.raw) && !Number.isNaN(r.raw));
    if (!deltas.length) {
      return [];
    }
    const maxAbs = Math.max(0.000001, ...deltas.map((d) => Math.abs(d.raw)));
    return deltas.map((d) => ({
      id: d.id,
      label: d.label,
      valueLabel:
        d.raw >= 0
          ? `+${this.num(d.raw, 3)} s`
          : `${this.num(d.raw, 3)} s`,
      pct: Math.max(4, (Math.abs(d.raw) / maxAbs) * 100),
      color: d.raw >= 0 ? "#10a37f" : "#d9786a",
      hint:
        d.raw >= 0
          ? `${d.label} ahorra ${this.num(d.raw, 3)} s frente a identity (T_total menor).`
          : `${d.label} cuesta ${this.num(Math.abs(d.raw), 3)} s más que identity (T_total mayor).`,
    }));
  }

  /** % del T_total que es T_comp (carga de hardware local). Rojo = más overhead. */
  latencyOverheadBars(): ContrastBar[] {
    const rows = this.orderedLatencyRows();
    const mapped = rows
      .map((r) => {
        const id = r.techniqueId || r.pipeline || "";
        let raw = Number(r.overheadPct);
        if (!Number.isFinite(raw)) {
          const total = Number(r.tTotalS);
          const comp = Number(r.tCompS);
          raw = total > 0 && Number.isFinite(comp) ? (comp / total) * 100 : NaN;
        }
        return { id, label: methodLabel(id), raw };
      })
      .filter((r) => r.id && Number.isFinite(r.raw) && !Number.isNaN(r.raw));
    if (!mapped.length) {
      return [];
    }
    const values = mapped.map((r) => r.raw);
    const max = Math.max(...values, 0.000001);
    return mapped.map((r) => ({
      id: r.id,
      label: r.label,
      valueLabel: `${this.num(r.raw, 1)} %`,
      pct: Math.max(4, (r.raw / max) * 100),
      color: this.scaleTraffic(r.raw, values, true),
      hint: `${r.label}: ${this.num(r.raw, 1)} % del tiempo total se gasta en comprimir en el VPS (T_comp / T_total).`,
    }));
  }

  private orderedLatencyRows(): TradeRow[] {
    return this.orderedTradeRows(this.latencyRows());
  }

  likertKpis() {
    return (
      this.dash()?.viewLikert?.kpis ?? {
        nLikert: 0,
        meanOverall: null,
        meanUtilidad: null,
        meanCompletitud: null,
        bestTechniqueId: null,
        bestLikertMean: null,
        worstTechniqueId: null,
        worstLikertMean: null,
      }
    );
  }

  likertTechniques(): LikertTechRow[] {
    return this.dash()?.viewLikert?.techniques ?? [];
  }

  /** Filas ordenadas por overall (mayor → menor) con rank. */
  likertRowsByOverall(): LikertTechRow[] {
    return this.rankLikertRows((r) => r.likertMean);
  }

  /** Filas ordenadas por utilidad (mayor → menor) con rank. */
  likertRowsByUtilidad(): LikertTechRow[] {
    return this.rankLikertRows((r) => r.likertUtilidadMean);
  }

  /** Filas ordenadas por completitud (mayor → menor) con rank. */
  likertRowsByCompletitud(): LikertTechRow[] {
    return this.rankLikertRows((r) => r.likertCompletitudMean);
  }

  private rankLikertRows(score: (r: LikertTechRow) => number | null | undefined): LikertTechRow[] {
    const sorted = [...this.likertTechniques()].sort((a, b) => {
      const av = score(a);
      const bv = score(b);
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      return bv - av;
    });
    return sorted.map((row, i) => ({ ...row, rank: i + 1 }));
  }

  trackLikert = (row: LikertTechRow) => `${row.techniqueId}:${row.rank ?? 0}`;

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

  /** Porcentaje 0–1 → "70%" (sin espacio); null → "—". */
  pct01(value: number | null | undefined): string {
    if (value == null || Number.isNaN(Number(value))) {
      return "—";
    }
    return `${Math.round(Number(value) * 100)}%`;
  }

  pct(value: number | null | undefined): string {
    if (value == null || Number.isNaN(Number(value))) {
      return "—";
    }
    return `${Math.round(Number(value) * 100)} %`;
  }

  /** Segundos → "3.59 s" o "7 ms" si &lt; 1 s (misma lectura que el radar). */
  fmtSeconds(value: number | null | undefined): string {
    if (value == null || Number.isNaN(Number(value))) {
      return "—";
    }
    const s = Number(value);
    if (s >= 1) {
      return `${s.toFixed(2)} s`;
    }
    return `${Math.round(s * 1000)} ms`;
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
      if (tab && ["v1", "vficha", "v2", "vcost", "vlikert", "v3", "v4", "v5"].includes(tab)) {
        this.tab.set(tab);
      }
    } catch {
      /* ignore */
    }
  }

  private techId(row: TradeRow): string {
    return row.techniqueId || row.pipeline || "";
  }

  private orderedTradeRows(rows: TradeRow[] = this.tradeRows()): TradeRow[] {
    return [...rows].sort((a, b) => {
      const ia = EXEC_TECH_ORDER.indexOf(this.techId(a));
      const ib = EXEC_TECH_ORDER.indexOf(this.techId(b));
      const ra = ia >= 0 ? ia : 1000;
      const rb = ib >= 0 ? ib : 1000;
      if (ra !== rb) {
        return ra - rb;
      }
      return methodLabel(this.techId(a)).localeCompare(methodLabel(this.techId(b)), "es");
    });
  }

  private costOfRow(row: TradeRow): number | null {
    if (row.costClaudeUsd != null && Number.isFinite(Number(row.costClaudeUsd))) {
      return Number(row.costClaudeUsd);
    }
    if (row.cost1kUsd != null && Number.isFinite(Number(row.cost1kUsd))) {
      return Number(row.cost1kUsd) / 1000;
    }
    return null;
  }

  private tokensInMeanOf(row: TradeRow): number | null {
    if (row.tokensInMean != null && Number.isFinite(Number(row.tokensInMean))) {
      return Number(row.tokensInMean);
    }
    const n = Number(row.n);
    if (row.tokensInSum != null && Number.isFinite(Number(row.tokensInSum)) && n > 0) {
      return Number(row.tokensInSum) / n;
    }
    return null;
  }

  private tokensOutMeanOf(row: TradeRow): number | null {
    const n = Number(row.n);
    if (row.tokensOutSum != null && Number.isFinite(Number(row.tokensOutSum)) && n > 0) {
      return Number(row.tokensOutSum) / n;
    }
    return null;
  }

  private costTotalOf(row: TradeRow): number | null {
    if (row.costSumUsd != null && Number.isFinite(Number(row.costSumUsd))) {
      return Number(row.costSumUsd);
    }
    const unit = this.costOfRow(row);
    const n = Number(row.n);
    if (unit != null && Number.isFinite(n) && n > 0) {
      return unit * n;
    }
    return null;
  }

  /** Calidad automática 0–1 (Faithfulness RAGAS). */
  private qualityOfRow(row: TradeRow): number | null {
    if (row.faithfulness != null && Number.isFinite(Number(row.faithfulness))) {
      return Number(row.faithfulness);
    }
    return null;
  }

  /** Likert humano 1–5: media de todas las puntuaciones de la técnica en el corte. */
  private likertOfRow(row: TradeRow): number | null {
    if (row.likertMean != null && Number.isFinite(Number(row.likertMean))) {
      return Number(row.likertMean);
    }
    return null;
  }

  private likertNOfRow(row: TradeRow): number {
    const n = Number(row.nLikert);
    return Number.isFinite(n) && n > 0 ? Math.round(n) : 0;
  }

  /** Win-rate 0–1: proporción de veces elegida en compare. */
  private selectOfRow(row: TradeRow): number | null {
    if (row.winRate != null && Number.isFinite(Number(row.winRate))) {
      return Number(row.winRate);
    }
    return null;
  }

  /** t=0 mejor, t=1 peor → verde → ámbar → rojo. */
  private scaleTraffic(value: number, values: number[], higherIsWorse: boolean): string {
    const finite = values.filter((v) => Number.isFinite(v));
    if (!finite.length || !Number.isFinite(value)) {
      return "#8e8ea0";
    }
    if (finite.length < 2) {
      return higherIsWorse ? "#e3b341" : "#10a37f";
    }
    const min = Math.min(...finite);
    const max = Math.max(...finite);
    if (max <= min) {
      return "#10a37f";
    }
    let t = (value - min) / (max - min);
    if (!higherIsWorse) {
      t = 1 - t;
    }
    return this.trafficColor(t);
  }

  private trafficColor(t: number): string {
    const x = Math.min(1, Math.max(0, t));
    if (x <= 0.5) {
      return this.mixHex("#10a37f", "#e3b341", x / 0.5);
    }
    return this.mixHex("#e3b341", "#d9786a", (x - 0.5) / 0.5);
  }

  private mixHex(a: string, b: string, t: number): string {
    const pa = this.hexToRgb(a);
    const pb = this.hexToRgb(b);
    const r = Math.round(pa.r + (pb.r - pa.r) * t);
    const g = Math.round(pa.g + (pb.g - pa.g) * t);
    const bl = Math.round(pa.b + (pb.b - pa.b) * t);
    return `rgb(${r}, ${g}, ${bl})`;
  }

  private hexToRgb(hex: string): { r: number; g: number; b: number } {
    const h = hex.replace("#", "");
    return {
      r: parseInt(h.slice(0, 2), 16),
      g: parseInt(h.slice(2, 4), 16),
      b: parseInt(h.slice(4, 6), 16),
    };
  }

  private buildContrastBars(
    rows: TradeRow[],
    valueOf: (row: TradeRow) => number,
    format: (value: number) => string,
    hint: string,
    higherIsWorse: boolean,
  ): ContrastBar[] {
    const mapped = this.orderedTradeRows(rows)
      .map((row: TradeRow) => {
        const id = this.techId(row);
        const raw = valueOf(row);
        return {
          id,
          label: methodLabel(id),
          raw,
        };
      })
      .filter((row) => row.id && Number.isFinite(row.raw) && !Number.isNaN(row.raw));
    if (!mapped.length) {
      return [];
    }
    const values = mapped.map((row) => row.raw);
    const max = Math.max(...mapped.map((row) => Math.abs(row.raw)), 0.000001);
    return mapped.map((row) => ({
      id: row.id,
      label: row.label,
      valueLabel: format(row.raw),
      pct: Math.max(4, (Math.abs(row.raw) / max) * 100),
      color: this.scaleTraffic(row.raw, values, higherIsWorse),
      hint: `${hint} (${row.label}: ${format(row.raw)}).`,
    }));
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
