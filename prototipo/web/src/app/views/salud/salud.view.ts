import { Component, OnDestroy, OnInit, computed, inject, signal } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-salud-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink],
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

  host(): Record<string, unknown> {
    const p = this.payload();
    const hostWrap = (p?.["host"] || {}) as Record<string, unknown>;
    return (hostWrap["host"] || {}) as Record<string, unknown>;
  }

  containers(): Array<Record<string, unknown>> {
    const p = this.payload();
    const hostWrap = (p?.["host"] || {}) as Record<string, unknown>;
    return (hostWrap["containers"] || []) as Array<Record<string, unknown>>;
  }

  nearCeiling(): string[] {
    const p = this.payload();
    const hostWrap = (p?.["host"] || {}) as Record<string, unknown>;
    return (hostWrap["near_ceiling"] || []) as string[];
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
