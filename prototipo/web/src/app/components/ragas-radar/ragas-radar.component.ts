import { Component, Input, OnChanges } from "@angular/core";
import { DecimalPipe } from "@angular/common";
import { RagasScores } from "../../api.types";
import { methodLabel } from "../../method-label";

export interface RagasRadarSeries {
  label: string;
  methodId: string | null;
  ragas?: RagasScores | null;
  chosen?: boolean;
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
}

interface PreparedSeries {
  id: string;
  label: string;
  methodLabel: string;
  color: string;
  chosen: boolean;
  ready: boolean;
  status: string;
  values: number[];
  points: string;
  facts: Array<{ label: string; value: string }>;
}

const AXES: AxisDef[] = [
  { key: "faithfulness", title: "Fidelidad" },
  { key: "answer_relevancy", title: "Relevancia" },
  { key: "context_precision", title: "Precisión" },
  { key: "compression", title: "Compresión" },
  { key: "speed", title: "Velocidad" },
];

const COLORS = ["#10a37f", "#e3b341", "#6cb6ff"];

@Component({
  selector: "app-ragas-radar",
  standalone: true,
  imports: [DecimalPipe],
  templateUrl: "./ragas-radar.component.html",
  styleUrl: "./ragas-radar.component.css",
  host: { "[class.fill]": "fill" },
})
export class RagasRadarComponent implements OnChanges {
  @Input() series: RagasRadarSeries[] = [];
  @Input() title = "Comparación RAGAS";
  @Input() revealNames = true;
  @Input() fill = false;

  compareCount: 2 | 3 = 3;
  selectedIds = new Set<string>();

  readonly axes = AXES;
  readonly size = 320;
  readonly center = 160;
  readonly radius = 108;

  prepared: PreparedSeries[] = [];
  visible: PreparedSeries[] = [];
  rings: string[] = [];
  axisLines: { x2: number; y2: number }[] = [];
  axisLabels: { x: number; y: number; title: string }[] = [];
  anyReady = false;

  ngOnChanges(): void {
    this.rebuild();
  }

  setCompareCount(count: 2 | 3): void {
    if (this.compareCount === count) {
      return;
    }
    this.compareCount = count;
    this.syncSelection(true);
    this.refreshVisible();
  }

  toggleSeries(id: string): void {
    const next = new Set(this.selectedIds);
    if (next.has(id)) {
      if (next.size <= 2) {
        return;
      }
      next.delete(id);
    } else {
      if (next.size >= this.compareCount) {
        const drop = [...next].find((item) => item !== id);
        if (drop) {
          next.delete(drop);
        }
      }
      next.add(id);
    }
    this.selectedIds = next;
    this.refreshVisible();
  }

  isSelected(id: string): boolean {
    return this.selectedIds.has(id);
  }

  statusLabel(row: PreparedSeries): string {
    if (row.ready) {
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
      return "El evaluador no completó RAGAS; el eje de compresión y la técnica igual se muestran.";
    }
    return "RAGAS sigue calculándose. Compresión, técnica y tiempos ya entran en el gráfico.";
  }

  private rebuild(): void {
    const items = (this.series || []).slice(0, 3);
    const latencies = items.map((item) => this.totalMs(item)).filter((ms): ms is number => ms != null && ms > 0);
    const minT = latencies.length ? Math.min(...latencies) : 0;
    this.prepared = items.map((item, index) => {
      const compression = this.compression01(item);
      const total = this.totalMs(item);
      const speed = minT > 0 && total && total > 0 ? Math.max(0, Math.min(1, minT / total)) : null;
      const status = (item.ragas?.status || "pending").toLowerCase();
      const ragasReady = status === "ready";
      const values = AXES.map((axis) => {
        if (axis.key === "compression") {
          return compression ?? 0;
        }
        if (axis.key === "speed") {
          return speed ?? 0;
        }
        if (!ragasReady) {
          return 0;
        }
        return this.ragasMetric(item.ragas, axis.key) ?? 0;
      });
      const ready = ragasReady || compression != null || speed != null;
      return {
        id: `${item.label}-${item.methodId || index}`,
        label: item.label,
        methodLabel: methodLabel(item.methodId),
        color: COLORS[index % COLORS.length],
        chosen: !!item.chosen,
        ready,
        status,
        values,
        points: this.polygon(values),
        facts: this.factsFor(item, compression, total),
      };
    });
    this.anyReady = this.prepared.some((row) => row.ready);
    this.compareCount = this.prepared.length >= 3 ? this.compareCount : 2;
    if (this.prepared.length < 2) {
      this.compareCount = 2;
    }
    this.syncSelection(true);
    this.rings = [0.33, 0.66, 1].map((scale) => this.polygon(AXES.map(() => scale)));
    this.axisLines = AXES.map((_, i) => {
      const [x, y] = this.point(1, i);
      return { x2: x, y2: y };
    });
    this.axisLabels = AXES.map((axis, i) => {
      const [x, y] = this.point(1.28, i);
      return { x, y, title: axis.title };
    });
    this.refreshVisible();
  }

  private factsFor(
    item: RagasRadarSeries,
    compression: number | null,
    totalMs: number | null,
  ): Array<{ label: string; value: string }> {
    const pre = item.tokensReceived;
    const post = item.tokensReducedTo;
    const tokens =
      pre != null && post != null ? `${this.fmtInt(pre)} → ${this.fmtInt(post)} tok` : "—";
    return [
      { label: "Técnica", value: methodLabel(item.methodId) },
      {
        label: "Compresión",
        value: compression == null ? "—" : `${Math.round(compression * 100)} %`,
      },
      { label: "Contexto", value: tokens },
      { label: "T_comp", value: this.fmtMs(item.reduceMs) },
      { label: "T_inf", value: this.fmtMs(item.llmMs ?? item.latencyMs) },
      { label: "Total", value: this.fmtMs(totalMs) },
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

  private ragasMetric(
    ragas: RagasScores | null | undefined,
    key: "faithfulness" | "answer_relevancy" | "context_precision",
  ): number | null {
    if (!ragas || ragas.status !== "ready") {
      return null;
    }
    const raw = ragas[key];
    if (typeof raw !== "number" || Number.isNaN(raw)) {
      return null;
    }
    return Math.max(0, Math.min(1, raw));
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
    const preferred = [
      ...this.prepared.filter((row) => row.chosen).map((row) => row.id),
      ...ids,
    ];
    const unique: string[] = [];
    for (const id of preferred) {
      if (!unique.includes(id)) {
        unique.push(id);
      }
      if (unique.length >= max) {
        break;
      }
    }
    while (unique.length < Math.min(2, ids.length)) {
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

  private refreshVisible(): void {
    this.visible = this.prepared.filter((row) => this.selectedIds.has(row.id));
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
