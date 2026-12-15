import {
  Component,
  ElementRef,
  EventEmitter,
  Input,
  OnChanges,
  OnDestroy,
  OnInit,
  Output,
  ViewChild,
} from "@angular/core";
import { RagasScores } from "../../api.types";
import { methodLabel } from "../../method-label";
import { TIPS } from "../../metric-tips";
import { normalizeRagas, ragasMetric } from "../../ragas-normalize";
import { displayAnswer } from "../../text-display";
import { AnswerRichTextComponent } from "../answer-rich-text/answer-rich-text.component";
import { TipComponent } from "../tip/tip.component";

export interface RagasRadarSeries {
  label: string;
  methodId: string | null;
  ragas?: RagasScores | null;
  chosen?: boolean;
  answer?: string | null;
  tokensReceived?: number | null;
  tokensReducedTo?: number | null;
  tokensCut?: number | null;
  compressionRatio?: number | null;
  reduceMs?: number | null;
  llmMs?: number | null;
  latencyMs?: number | null;
  tokensIn?: number | null;
  tokensOut?: number | null;
}

interface AxisDef {
  key: "faithfulness" | "answer_relevancy" | "context_precision" | "compression" | "speed";
  title: string;
  tip: string;
}

interface FactRow {
  label: string;
  value: string;
  tip: string;
}

export type SeriesSlot = "a" | "b" | "c";

/** Color estable por letra: A verde, B ámbar, C azul. No depende del orden en la lista. */
export function seriesSlot(label: string, index = 0): SeriesSlot {
  const code = (label || "").trim().toUpperCase().charCodeAt(0);
  if (code >= 65 && code <= 67) {
    return String.fromCharCode(code + 32) as SeriesSlot;
  }
  return (["a", "b", "c"] as const)[Math.abs(index) % 3];
}

interface PreparedSeries {
  id: string;
  label: string;
  methodLabel: string;
  slot: SeriesSlot;
  chosen: boolean;
  ready: boolean;
  ragasReady: boolean;
  status: string;
  values: Array<number | null>;
  points: string;
  facts: FactRow[];
  answer: string;
}

const AXES: AxisDef[] = [
  { key: "faithfulness", title: "Fidelidad", tip: TIPS.faithfulness },
  { key: "answer_relevancy", title: "Relevancia", tip: TIPS.answerRelevancy },
  { key: "context_precision", title: "Precisión", tip: TIPS.contextPrecision },
  { key: "compression", title: "Compresión", tip: TIPS.compresionPct },
  { key: "speed", title: "Velocidad", tip: TIPS.velocidadRadar },
];

@Component({
  selector: "app-ragas-radar",
  standalone: true,
  imports: [AnswerRichTextComponent, TipComponent],
  templateUrl: "./ragas-radar.component.html",
  styleUrl: "./ragas-radar.component.css",
  host: { "[class.fill]": "fill" },
})
export class RagasRadarComponent implements OnInit, OnChanges, OnDestroy {
  @Input() series: RagasRadarSeries[] = [];
  @Input() title = "Comparación RAGAS";
  @Input() revealNames = true;
  @Input() fill = false;
  /** Índice 0-based controlado desde Resumen. */
  @Input() vistaIndex = 0;
  @Output() vistaIndexChange = new EventEmitter<number>();

  @ViewChild("answerSheet") private answerSheetRef?: ElementRef<HTMLElement>;

  readonly tips = TIPS;
  compareCount: 1 | 2 | 3 = 3;
  readonly compareOptions: Array<1 | 2 | 3> = [1, 2, 3];
  /** Índice 0-based de la opción en detalle (Vista 1/2/3). */
  focusIndex = 0;
  selectedIds = new Set<string>();
  sheetExpanded = false;
  answerModalOpen = false;
  private seriesKey = "";
  private scrollSheetPending = false;
  private rotateTimer: number | null = null;
  private hoverPaused = false;

  readonly axes = AXES;
  /** Margen extra para que Fidelidad / Relevancia / Velocidad no se recorten ni pisen el gráfico. */
  readonly size = 440;
  readonly center = 220;
  readonly radius = 114;

  prepared: PreparedSeries[] = [];
  visible: PreparedSeries[] = [];
  rings: string[] = [];
  axisLines: { x2: number; y2: number }[] = [];
  axisLabels: { x: number; y: number; title: string; anchor: "start" | "middle" | "end" }[] = [];
  anyRagasReady = false;

  ngOnInit(): void {
    this.startAutoRotate();
  }

  ngOnChanges(): void {
    this.rebuild();
  }

  ngOnDestroy(): void {
    this.stopAutoRotate();
  }

  setHoverPaused(paused: boolean): void {
    this.hoverPaused = paused;
  }

  setCompareCount(count: 1 | 2 | 3): void {
    if (count < 1 || count > 3 || this.prepared.length < count) {
      return;
    }
    if (this.compareCount === count) {
      return;
    }
    this.compareCount = count;
    this.syncSelection(true);
    this.refreshVisible();
  }

  selectVista(index: number): void {
    this.applyVista(index, true);
    this.resetAutoRotate();
  }

  selectSeries(row: PreparedSeries): void {
    const index = this.prepared.findIndex((item) => item.id === row.id);
    if (index < 0) {
      return;
    }
    this.applyVista(index, true);
    this.resetAutoRotate();
  }

  private startAutoRotate(): void {
    this.stopAutoRotate();
    this.rotateTimer = window.setInterval(() => {
      if (this.hoverPaused || this.answerModalOpen || this.prepared.length < 2) {
        return;
      }
      const next = (this.focusIndex + 1) % this.prepared.length;
      this.applyVista(next, true);
    }, 2000);
  }

  private stopAutoRotate(): void {
    if (this.rotateTimer !== null) {
      window.clearInterval(this.rotateTimer);
      this.rotateTimer = null;
    }
  }

  private resetAutoRotate(): void {
    if (this.rotateTimer !== null) {
      this.startAutoRotate();
    }
  }

  get visibleDimmed(): PreparedSeries[] {
    return this.visible.filter((row) => !this.isFocus(row.id));
  }

  get visibleFocus(): PreparedSeries[] {
    return this.visible.filter((row) => this.isFocus(row.id));
  }

  private applyVista(index: number, emit: boolean): void {
    if (index < 0 || index >= this.prepared.length) {
      return;
    }
    if (this.focusIndex === index) {
      this.ensureFocusSelected();
      this.refreshVisible();
      return;
    }
    this.focusIndex = index;
    this.sheetExpanded = false;
    this.ensureFocusSelected();
    this.refreshVisible();
    if (emit) {
      this.vistaIndexChange.emit(index);
    }
  }

  openAnswerModal(): void {
    this.answerModalOpen = true;
  }

  closeAnswerModal(): void {
    this.answerModalOpen = false;
  }

  toggleSheet(): void {
    const opening = !this.sheetExpanded;
    this.sheetExpanded = opening;
    if (opening) {
      this.queueScrollSheetIntoView();
    } else {
      this.scrollSheetPending = false;
    }
  }

  /** Tras expandir: el sheet ocupa alto en flujo y acerca la vista al contenido. */
  private queueScrollSheetIntoView(): void {
    this.scrollSheetPending = true;
    const run = () => {
      if (!this.scrollSheetPending) {
        return;
      }
      this.scrollSheetIntoView();
    };
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        run();
        // Re-alinea cuando termina la animación de max-height.
        window.setTimeout(() => {
          if (!this.scrollSheetPending) {
            return;
          }
          this.scrollSheetPending = false;
          this.scrollSheetIntoView();
        }, 240);
      });
    });
  }

  private scrollSheetIntoView(): void {
    const root = this.answerSheetRef?.nativeElement;
    if (!root) {
      return;
    }
    const scroller = this.nearestScrollParent(root);
    if (scroller) {
      const parentRect = scroller.getBoundingClientRect();
      const rootRect = root.getBoundingClientRect();
      const pad = 12;
      const delta = rootRect.top - parentRect.top - pad;
      if (Math.abs(delta) > 2) {
        scroller.scrollBy({ top: delta, behavior: "smooth" });
      }
      return;
    }
    root.scrollIntoView({ behavior: "smooth", block: "start", inline: "nearest" });
  }

  private nearestScrollParent(el: HTMLElement): HTMLElement | null {
    let parent: HTMLElement | null = el.parentElement;
    while (parent) {
      const style = getComputedStyle(parent);
      const oy = style.overflowY;
      if (
        (oy === "auto" || oy === "scroll" || oy === "overlay") &&
        parent.scrollHeight > parent.clientHeight + 1
      ) {
        return parent;
      }
      parent = parent.parentElement;
    }
    return null;
  }

  focused(): PreparedSeries | null {
    return this.prepared[this.focusIndex] ?? this.prepared[0] ?? null;
  }

  isFocus(id: string): boolean {
    return this.focused()?.id === id;
  }

  isSelected(id: string): boolean {
    return this.selectedIds.has(id);
  }

  factValue(row: PreparedSeries, index: number): string {
    return row.facts[index]?.value ?? "—";
  }

  axisDisplay(row: PreparedSeries, index: number): string {
    const axis = this.axes[index];
    if (
      axis.key === "faithfulness" ||
      axis.key === "answer_relevancy" ||
      axis.key === "context_precision"
    ) {
      if (!row.ragasReady || row.values[index] == null) {
        return "—";
      }
    }
    const value = row.values[index];
    if (value == null) {
      return "—";
    }
    return `${Math.round(value * 100)}%`;
  }

  axisPending(row: PreparedSeries, index: number): boolean {
    const axis = this.axes[index];
    return (
      (!row.ragasReady || row.values[index] == null) &&
      (axis.key === "faithfulness" ||
        axis.key === "answer_relevancy" ||
        axis.key === "context_precision")
    );
  }

  statusLabel(row: PreparedSeries): string {
    if (row.ragasReady) {
      return "";
    }
    if (row.status === "skipped") {
      return "RAGAS omitido";
    }
    if (row.status === "error") {
      return "RAGAS con error";
    }
    return "RAGAS pendiente";
  }

  pendingCopy(): string {
    const skipped = this.prepared.some((row) => row.status === "skipped" || row.status === "error");
    if (skipped) {
      return "El evaluador no completó RAGAS; fidelidad, relevancia y precisión no son notas 0. Compresión y velocidad sí se muestran.";
    }
    return "RAGAS sigue calculándose. El 0 del gráfico no es una nota: fidelidad, relevancia y precisión aparecen como — hasta que el juez termine.";
  }

  answerPeek(row: PreparedSeries): string {
    const text = (row.answer || "").replace(/\s+/g, " ").trim();
    if (!text) {
      return "Sin texto de respuesta para esta opción.";
    }
    if (text.length <= 96) {
      return text;
    }
    return `${text.slice(0, 96).trim()}…`;
  }

  private rebuild(): void {
    const items = (this.series || []).slice(0, 3);
    const latencies = items
      .map((item) => this.totalMs(item))
      .filter((ms): ms is number => ms != null && ms > 0);
    const minT = latencies.length ? Math.min(...latencies) : 0;
    this.prepared = items.map((item, index) => {
      const compression = this.compression01(item);
      const total = this.totalMs(item);
      const speed = minT > 0 && total && total > 0 ? Math.max(0, Math.min(1, minT / total)) : null;
      const status = (normalizeRagas(item.ragas)?.status || item.ragas?.status || "pending").toLowerCase();
      const ragasReady = status === "ready";
      const values = AXES.map((axis): number | null => {
        if (axis.key === "compression") {
          return compression;
        }
        if (axis.key === "speed") {
          return speed;
        }
        if (!ragasReady) {
          return null;
        }
        return ragasMetric(item.ragas, axis.key);
      });
      const ready = ragasReady || compression != null || speed != null;
      const plotValues = values.map((value) => value ?? 0);
      return {
        id: `${item.label}-${item.methodId || index}`,
        label: item.label,
        methodLabel: methodLabel(item.methodId),
        slot: seriesSlot(item.label, index),
        chosen: !!item.chosen,
        ready,
        ragasReady,
        status,
        values,
        points: this.polygon(plotValues),
        facts: this.factsFor(item, total),
        answer: displayAnswer(item.answer || ""),
      };
    });
    this.anyRagasReady = this.prepared.some((row) => row.ragasReady);
    if (this.compareCount > this.prepared.length) {
      this.compareCount = Math.max(1, this.prepared.length) as 1 | 2 | 3;
    }
    const nextKey = this.prepared.map((row) => row.id).join("|");
    const seriesChanged = nextKey !== this.seriesKey;
    this.seriesKey = nextKey;
    if (seriesChanged) {
      this.sheetExpanded = false;
    }
    const max = Math.max(0, this.prepared.length - 1);
    const nextFocus = Math.max(0, Math.min(Number(this.vistaIndex) || 0, max));
    if (nextFocus !== this.focusIndex) {
      this.focusIndex = nextFocus;
      this.sheetExpanded = false;
    } else if (this.focusIndex > max) {
      this.focusIndex = max;
    }
    this.syncSelection(true);
    this.rings = [0.33, 0.66, 1].map((scale) => this.polygon(AXES.map(() => scale)));
    this.axisLines = AXES.map((_, i) => {
      const [x, y] = this.point(1, i);
      return { x2: x, y2: y };
    });
    this.axisLabels = AXES.map((axis, i) => {
      const [x, y] = this.point(1.22, i);
      const angle = -Math.PI / 2 + (i * (2 * Math.PI)) / AXES.length;
      const cos = Math.cos(angle);
      const anchor = cos > 0.25 ? "start" : cos < -0.25 ? "end" : "middle";
      return { x, y, title: axis.title, anchor };
    });
    this.refreshVisible();
  }

  private factsFor(item: RagasRadarSeries, totalMs: number | null): FactRow[] {
    const pre = item.tokensReceived;
    const post = item.tokensReducedTo;
    const tokens =
      pre != null && post != null ? `${this.fmtInt(pre)} → ${this.fmtInt(post)} tok` : "—";
    return [
      { label: "Contexto", value: tokens, tip: TIPS.contextoTokens },
      { label: "T_comp", value: this.fmtMs(item.reduceMs), tip: TIPS.tComp },
      { label: "T_inf", value: this.fmtMs(item.llmMs ?? item.latencyMs), tip: TIPS.tInf },
      { label: "Total", value: this.fmtMs(totalMs), tip: TIPS.tTotal },
    ];
  }

  private compression01(item: RagasRadarSeries): number | null {
    const pre = item.tokensReceived;
    const post = item.tokensReducedTo;
    if (pre != null && pre > 0 && post != null) {
      return Math.max(0, Math.min(1, 1 - post / pre));
    }
    if (item.compressionRatio != null && !Number.isNaN(item.compressionRatio)) {
      return Math.max(0, Math.min(1, 1 - item.compressionRatio));
    }
    return null;
  }

  private totalMs(item: RagasRadarSeries): number | null {
    const parts = [item.reduceMs, item.llmMs].filter((n): n is number => n != null);
    if (parts.length) {
      return parts.reduce((sum, n) => sum + n, 0);
    }
    return item.latencyMs ?? null;
  }

  private fmtInt(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return String(Math.round(value));
  }

  private fmtMs(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    if (value >= 1000) {
      return `${(value / 1000).toFixed(2)} s`;
    }
    return `${Math.round(value)} ms`;
  }

  private syncSelection(force = false): void {
    const ids = this.prepared.map((row) => row.id);
    if (!ids.length) {
      this.selectedIds = new Set();
      return;
    }
    const max = Math.min(this.compareCount, ids.length);
    const focusId = this.prepared[this.focusIndex]?.id ?? ids[0];
    const preferred = [
      focusId,
      ...this.prepared.filter((row) => row.chosen).map((row) => row.id),
      ...ids,
    ];
    const unique: string[] = [];
    for (const id of preferred) {
      if (!id || !ids.includes(id) || unique.includes(id)) {
        continue;
      }
      unique.push(id);
      if (unique.length >= max) {
        break;
      }
    }
    while (unique.length < max) {
      const extra = ids.find((id) => !unique.includes(id));
      if (!extra) {
        break;
      }
      unique.push(extra);
    }
    if (force || this.selectedIds.size === 0) {
      this.selectedIds = new Set(unique.slice(0, max));
      return;
    }
    const kept = [...this.selectedIds].filter((id) => ids.includes(id));
    if (!kept.includes(focusId)) {
      kept.unshift(focusId);
    }
    for (const id of unique) {
      if (kept.length >= max) {
        break;
      }
      if (!kept.includes(id)) {
        kept.push(id);
      }
    }
    this.selectedIds = new Set(kept.slice(0, max));
  }

  private ensureFocusSelected(): void {
    const focusId = this.prepared[this.focusIndex]?.id;
    if (!focusId) {
      return;
    }
    const next = new Set(this.selectedIds);
    if (next.has(focusId)) {
      return;
    }
    if (next.size >= this.compareCount) {
      const drop = [...next].find((id) => id !== focusId);
      if (drop) {
        next.delete(drop);
      }
    }
    next.add(focusId);
    this.selectedIds = next;
  }

  private refreshVisible(): void {
    this.visible = [...this.prepared];
  }

  private polygon(values: number[]): string {
    return values
      .map((value, index) => {
        const [x, y] = this.point(value, index);
        return `${x},${y}`;
      })
      .join(" ");
  }

  private point(value: number, index: number): [number, number] {
    const angle = -Math.PI / 2 + (index * (2 * Math.PI)) / AXES.length;
    const r = this.radius * Math.max(0, Math.min(1, value));
    return [this.center + r * Math.cos(angle), this.center + r * Math.sin(angle)];
  }
}
