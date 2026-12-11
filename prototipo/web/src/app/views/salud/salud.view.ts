import { DecimalPipe } from "@angular/common";
import { Component, OnDestroy, OnInit, computed, inject, signal } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-salud-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, DecimalPipe],
  templateUrl: "./salud.view.html",
  styleUrl: "./salud.view.css",
})
export class SaludViewComponent implements OnInit, OnDestroy {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());

  protected readonly busy = signal(false);
  protected readonly error = signal("");
  protected readonly payload = signal<Record<string, unknown> | null>(null);
  protected readonly history = signal<Array<Record<string, unknown>>>([]);

  private timer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    this.reload();
    this.timer = setInterval(() => this.reload(true), 4000);
  }

  ngOnDestroy(): void {
    if (this.timer) {
      clearInterval(this.timer);
    }
  }

  reload(silent = false): void {
    if (!silent) {
      this.busy.set(true);
    }
    this.lab.fetchSalud().subscribe({
      next: (body) => {
        this.payload.set(body as Record<string, unknown>);
        this.error.set("");
        this.busy.set(false);
      },
      error: (err: unknown) => {
        const e = err as { message?: string };
        this.error.set(e?.message || "No se pudo cargar Salud del lab.");
        this.busy.set(false);
      },
    });
    this.lab.fetchHostMetricsHistory(60).subscribe({
      next: (body) => this.history.set((body.rows || []) as Array<Record<string, unknown>>),
      error: () => undefined,
    });
  }

  hostWrap(): Record<string, unknown> {
    const p = this.payload();
    return (p?.["host"] || {}) as Record<string, unknown>;
  }

  host(): Record<string, unknown> {
    return (this.hostWrap()["host"] || {}) as Record<string, unknown>;
  }

  ncpu(): number {
    return Math.max(1, Number(this.hostWrap()["ncpu"] || 1));
  }

  cpuPct(): number {
    const h = this.host();
    const approx = Number(h["cpu_approx_pct"]);
    if (!Number.isNaN(approx) && approx > 0) {
      return Math.min(100, approx);
    }
    const load1 = Number(h["load1"] || 0);
    return Math.min(100, (load1 / this.ncpu()) * 100);
  }

  num(value: unknown): number {
    const n = Number(value);
    return Number.isFinite(n) ? n : 0;
  }

  tone(pct: number): "ok" | "warn" | "crit" {
    if (pct >= 90) {
      return "crit";
    }
    if (pct >= 75) {
      return "warn";
    }
    return "ok";
  }

  barTone(pct: number): "ok" | "warn" | "crit" {
    return this.tone(pct);
  }

  cpuBudgetPct(c: Record<string, unknown>): number {
    const cpu = Number(c["cpu_pct"] || 0);
    const budget = Number(c["budget_cpus"] || 0);
    if (!budget || budget <= 0) {
      return Math.min(100, cpu);
    }
    // Docker cpu_pct: 100 = 1 core → % del presupuesto en cores.
    return Math.min(100, (cpu / (budget * 100)) * 100);
  }

  memBudgetPct(c: Record<string, unknown>): number {
    const memPct = Number(c["mem_pct"]);
    if (Number.isFinite(memPct) && memPct > 0) {
      return Math.min(100, memPct);
    }
    const usedMb = Number(c["mem_used_mb"] || 0);
    const budgetGb = Number(c["budget_mem_gb"] || 0);
    if (budgetGb > 0) {
      return Math.min(100, (usedMb / (budgetGb * 1024)) * 100);
    }
    return 0;
  }

  containers(): Array<Record<string, unknown>> {
    return (this.hostWrap()["containers"] || []) as Array<Record<string, unknown>>;
  }

  nearCeiling(): string[] {
    return (this.hostWrap()["near_ceiling"] || []) as string[];
  }

  opsSummary(): Record<string, unknown> | null {
    const p = this.payload();
    return (p?.["ops_summary"] as Record<string, unknown>) || null;
  }

  inflight(): Record<string, unknown> {
    const p = this.payload();
    return (p?.["compare_inflight"] || {}) as Record<string, unknown>;
  }

  queues(): Record<string, unknown> {
    const p = this.payload();
    return (p?.["worker_queues"] || {}) as Record<string, unknown>;
  }

  failedCorr(): Array<Record<string, unknown>> {
    const p = this.payload();
    return (p?.["failed_corr_ids"] || []) as Array<Record<string, unknown>>;
  }

  sparkPath(key: "host_mem" | "load"): string {
    const rows = this.history();
    if (!rows.length) {
      return "";
    }
    const vals = rows.map((r) => {
      const host = (r["host"] || {}) as Record<string, unknown>;
      if (key === "load") {
        return Number(host["load1"] || 0);
      }
      return Number(host["mem_pct"] || 0);
    });
    const max = Math.max(1, ...vals);
    const w = 220;
    const h = 48;
    return vals
      .map((v, i) => {
        const x = (i / Math.max(1, vals.length - 1)) * w;
        const y = h - (v / max) * (h - 4) - 2;
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }

  downloadPack(): void {
    this.lab.downloadExport("bitacora-pack.zip", { hours: 1, service: "all" });
  }

  downloadHostCsv(): void {
    this.lab.downloadExport("host-metrics-1h.csv");
  }
}
