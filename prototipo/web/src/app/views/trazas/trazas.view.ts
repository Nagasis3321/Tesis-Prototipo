import { Component, OnDestroy, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { ActivatedRoute, Router } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import {
  AuditRow,
  BlockedIp,
  OpsLogRow,
  OpsLogSummary,
  OpsSparkline,
  OpsTimeline,
} from "../../lab.types";

type TrazasTab = "runtime" | "audit" | "security";

@Component({
  selector: "app-trazas-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule, DataTableComponent],
  templateUrl: "./trazas.view.html",
  styleUrl: "./trazas.view.css",
})
export class TrazasViewComponent implements OnInit, OnDestroy {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly chips = computed(() => this.lab.tesistaChips());

  protected readonly tab = signal<TrazasTab>("runtime");
  protected readonly opsRows = signal<OpsLogRow[]>([]);
  protected readonly opsSummary = signal<OpsLogSummary | null>(null);
  protected readonly sparkline = signal<OpsSparkline | null>(null);
  protected readonly timeline = signal<OpsTimeline | null>(null);
  protected readonly opsBusy = signal(false);
  protected readonly opsError = signal("");
  protected readonly opsCount = signal(0);
  protected readonly liveOn = signal(false);
  protected readonly drawerRow = signal<OpsLogRow | null>(null);

  blockIp = "";
  blockReason = "";
  opsHours = 1;
  opsService = "all";
  opsLevel = "";
  opsQuery = "";
  opsCorrId = "";
  opsErrorsOnly = false;

  private liveTimer: ReturnType<typeof setInterval> | null = null;

  protected readonly topServices = computed(() => {
    const by = this.opsSummary()?.by_service || {};
    return Object.entries(by)
      .slice(0, 6)
      .map(([name, count]) => ({ name, count }));
  });

  protected readonly sparkPathError = computed(() => this.pathFrom(this.sparkline()?.error || []));
  protected readonly sparkPathWarn = computed(() => this.pathFrom(this.sparkline()?.warn || []));

  ngOnInit(): void {
    this.data.enter("trazas");
    const qp = this.route.snapshot.queryParamMap;
    if (qp.get("corr_id")) {
      this.opsCorrId = qp.get("corr_id") || "";
    }
    if (qp.get("service")) {
      this.opsService = qp.get("service") || "all";
    }
    if (qp.get("hours")) {
      const h = Number(qp.get("hours"));
      if (!Number.isNaN(h) && h > 0) {
        this.opsHours = h;
      }
    }
    if (qp.get("level")) {
      this.opsLevel = qp.get("level") || "";
    }
    if (qp.get("errors_only") === "1") {
      this.opsErrorsOnly = true;
    }
    this.reloadOps();
  }

  ngOnDestroy(): void {
    this.stopLive();
  }

  setTab(next: TrazasTab): void {
    this.tab.set(next);
    if (next === "runtime" && !this.opsRows().length && !this.opsBusy()) {
      this.reloadOps();
    }
  }

  syncQuery(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        corr_id: this.opsCorrId.trim() || null,
        service: this.opsService !== "all" ? this.opsService : null,
        hours: this.opsHours !== 1 ? this.opsHours : null,
        level: this.opsLevel || null,
        errors_only: this.opsErrorsOnly ? "1" : null,
      },
      queryParamsHandling: "merge",
      replaceUrl: true,
    });
  }

  reloadOps(): void {
    this.opsBusy.set(true);
    this.opsError.set("");
    this.syncQuery();
    this.lab
      .fetchOpsLogs({
        hours: this.opsHours,
        service: this.opsService || "all",
        q: this.opsQuery.trim(),
        level: this.opsLevel,
        corr_id: this.opsCorrId.trim(),
        limit: 500,
        errors_only: this.opsErrorsOnly ? true : false,
      })
      .subscribe({
        next: (body) => {
          const rows = (body.rows || []).map((r) => this.enrichRow(r));
          this.opsRows.set(rows);
          this.opsCount.set(body.count ?? rows.length);
          this.opsSummary.set(body.summary || null);
          this.sparkline.set(body.sparkline || null);
          this.timeline.set(body.timeline || null);
          this.opsBusy.set(false);
          if (this.opsCorrId.trim() && !body.timeline) {
            this.lab.fetchOpsTimeline(this.opsCorrId.trim(), this.opsHours).subscribe({
              next: (tl) => this.timeline.set(tl),
              error: () => undefined,
            });
          }
        },
        error: (err: unknown) => {
          const e = err as { error?: { detail?: unknown }; message?: string };
          const detail = e?.error?.detail;
          let msg = "No se pudieron cargar los logs de infraestructura.";
          if (typeof detail === "object" && detail && "message" in detail) {
            msg = String((detail as { message?: string }).message || msg);
          } else if (typeof detail === "string" && detail) {
            msg = detail;
          } else if (e?.message) {
            msg = e.message;
          }
          if (/UNAVAILABLE|LOKI|503|fetch|Network/i.test(msg)) {
            msg =
              "Loki no responde. ¿Overlay observability arriba? (TESIS_COMPOSE_OBS=1 · Alloy→Loki).";
          }
          this.opsError.set(msg);
          this.opsRows.set([]);
          this.opsCount.set(0);
          this.opsSummary.set(null);
          this.sparkline.set(null);
          this.timeline.set(null);
          this.opsBusy.set(false);
        },
      });
  }

  toggleLive(): void {
    if (this.liveOn()) {
      this.stopLive();
      return;
    }
    // Poll JWT vía HttpClient (EventSource no lleva Authorization).
    this.liveOn.set(true);
    const tick = () => {
      if (!this.liveOn()) {
        return;
      }
      this.lab
        .fetchOpsLogs({
          hours: Math.min(this.opsHours, 0.35),
          service: this.opsService || "all",
          level: this.opsLevel,
          corr_id: this.opsCorrId.trim(),
          limit: 120,
          errors_only: this.opsErrorsOnly,
        })
        .subscribe({
          next: (body) => {
            const rows = (body.rows || []).map((r) => this.enrichRow(r));
            this.opsRows.set(rows);
            this.opsCount.set(body.count ?? rows.length);
            this.opsSummary.set(body.summary || null);
            this.sparkline.set(body.sparkline || null);
          },
          error: () => undefined,
        });
    };
    tick();
    this.liveTimer = setInterval(tick, 3000);
  }

  stopLive(): void {
    this.liveOn.set(false);
    if (this.liveTimer) {
      clearInterval(this.liveTimer);
    }
    this.liveTimer = null;
  }

  filterCorrId(corrId: string): void {
    const value = (corrId || "").trim();
    if (!value) {
      return;
    }
    this.opsCorrId = value;
    this.opsQuery = "";
    this.reloadOps();
  }

  clearCorrFilter(): void {
    this.opsCorrId = "";
    this.timeline.set(null);
    this.reloadOps();
  }

  filterService(service: string): void {
    this.opsService = service || "all";
    this.reloadOps();
  }

  openDrawer(row: OpsLogRow): void {
    this.drawerRow.set(row);
  }

  closeDrawer(): void {
    this.drawerRow.set(null);
  }

  prettyLine(row: OpsLogRow | null): string {
    if (!row) {
      return "";
    }
    const raw = row.line || row.msg || "";
    try {
      return JSON.stringify(JSON.parse(raw), null, 2);
    } catch {
      return raw;
    }
  }

  displayMsg(row: OpsLogRow | null): string {
    if (!row) {
      return "";
    }
    return (row.msg || row.line || "(sin mensaje)").trim();
  }

  detailFields(row: OpsLogRow): Array<{ key: string; value: string }> {
    const pairs: Array<[string, unknown]> = [
      ["timestamp", row.timestamp],
      ["compose_service", row.compose_service],
      ["container", row.container],
      ["role", row.role],
      ["family", row.family],
      ["level", this.levelLabel(row.level || "")],
      ["corr_id", row.corr_id],
      ["job_id", row.job_id],
      ["phase", row.phase],
      ["method", row.method],
      ["duration_ms", row.duration_ms],
      ["queue_wait_ms", row.queue_wait_ms],
      ["ttft_ms", row.ttft_ms],
      ["technique", row.technique],
      ["logger", row.logger],
      ["participant_id", row.participant_id],
      ["compare_id", row.compare_id],
    ];
    return pairs
      .filter(([, v]) => v !== undefined && v !== null && String(v).trim() !== "")
      .map(([key, v]) => ({ key, value: String(v) }));
  }

  opsDetail = (row: OpsLogRow): string => {
    const fields = this.detailFields(row)
      .map((f) => `${f.key}: ${f.value}`)
      .join("\n");
    return `${fields}\n\nmsg: ${this.displayMsg(row)}\n\n--- raw ---\n${this.prettyLine(row)}`;
  };

  /** Completa level/msg en cliente si Loki/API devolvieron vacío (uvicorn, access, etc.). */
  private enrichRow(row: OpsLogRow): OpsLogRow {
    const line = (row.line || row.msg || "").trim();
    let level = (row.level || "").trim();
    let msg = (row.msg || "").trim();
    let duration = row.duration_ms;
    let corr = (row.corr_id || "").trim();

    if ((!level || !msg) && line) {
      const uv = line.match(/^(CRITICAL|ERROR|WARNING|WARN|INFO|DEBUG):\s*(.+)$/i);
      if (uv) {
        level = level || uv[1].toUpperCase();
        msg = msg || uv[2].trim();
      } else {
        const py = line.match(
          /^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\s+(CRITICAL|ERROR|WARNING|WARN|INFO|DEBUG)\s+(?:\[([^\]]+)\]\s+)?(.+)$/i,
        );
        if (py) {
          level = level || py[1].toUpperCase();
          msg = msg || py[3].trim();
        } else {
          const access = line.match(/((?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+\S+\s+HTTP\/\d(?:\.\d)?["']?\s+\d{3})/i);
          if (access) {
            msg = msg || access[1];
            const status = access[1].match(/(\d{3})\s*$/);
            if (!level && status) {
              const code = Number(status[1]);
              level = code >= 500 ? "ERROR" : code >= 400 ? "WARNING" : "INFO";
            }
          }
        }
      }
      if (!level) {
        const low = line.toLowerCase();
        if (low.includes("traceback") || /\berror\b/.test(low)) {
          level = "ERROR";
        } else if (/\bwarn/.test(low)) {
          level = "WARNING";
        } else {
          level = "INFO";
        }
      }
      if (!msg) {
        msg = line.slice(0, 500);
      }
    }

    if ((duration === undefined || duration === null || duration === "") && line) {
      const dm = line.match(/\b(?:duration_ms|took_ms|elapsed_ms|latency_ms)=(\d+(?:\.\d+)?)\b/i);
      if (dm) {
        duration = String(Math.round(Number(dm[1])));
      }
    }
    if (!corr && line) {
      const cm = line.match(/\bcorr_id[=: ]+([A-Za-z0-9_-]{8,64})\b/);
      if (cm) {
        corr = cm[1];
      }
    }

    if (level.toUpperCase() === "WARN") {
      level = "WARNING";
    }

    return {
      ...row,
      level: level || row.level || "",
      msg: msg || row.msg || "",
      duration_ms: duration ?? row.duration_ms,
      corr_id: corr || row.corr_id || "",
    };
  }

  grafanaExploreUrl(row: OpsLogRow | null): string {
    if (!row?.corr_id) {
      return "http://127.0.0.1:3000/d/tesis-explore/tesis-explore";
    }
    return `http://127.0.0.1:3000/d/tesis-explore/tesis-explore?var-corr_id=${encodeURIComponent(row.corr_id)}`;
  }

  downloadOps(): void {
    const windowFile =
      this.opsHours <= 1 / 3
        ? "ops-logs-20m.csv"
        : this.opsHours <= 1
          ? "ops-logs-1h.csv"
          : this.opsHours <= 4
            ? "ops-logs-4h.csv"
            : "ops-logs-1h.csv";
    const params: Record<string, string> = {
      service: this.opsService || "all",
      format: "full",
    };
    if (this.opsCorrId.trim()) {
      params["corr_id"] = this.opsCorrId.trim();
    }
    if (this.opsErrorsOnly) {
      params["errors_only"] = "true";
    }
    if (this.opsLevel) {
      params["level"] = this.opsLevel;
    }
    this.lab.downloadExport(windowFile, params);
  }

  downloadIncidente(): void {
    this.lab.downloadExport("incidente.md", {
      hours: this.opsHours,
      service: this.opsService || "all",
      corr_id: this.opsCorrId.trim(),
    });
  }

  formatTs(value: string): string {
    const raw = (value || "").trim();
    if (!raw) {
      return "—";
    }
    const m = raw.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/);
    if (!m) {
      return raw.length > 22 ? raw.slice(0, 22) : raw;
    }
    return `${m[2]}-${m[3]} ${m[4]}:${m[5]}:${m[6]}Z`;
  }

  levelLabel(level: string): string {
    const lvl = (level || "").trim().toUpperCase();
    if (!lvl) {
      return "—";
    }
    if (lvl === "WARNING") {
      return "WARN";
    }
    return lvl;
  }

  levelClass(level: string): string {
    const lvl = (level || "").trim().toUpperCase();
    if (lvl === "ERROR" || lvl === "CRITICAL") {
      return "lvl-badge lvl-err";
    }
    if (lvl === "WARNING" || lvl === "WARN") {
      return "lvl-badge lvl-warn";
    }
    if (lvl === "INFO") {
      return "lvl-badge lvl-info";
    }
    return "lvl-badge";
  }

  private pathFrom(vals: number[]): string {
    if (!vals.length) {
      return "";
    }
    const max = Math.max(1, ...vals);
    const w = 240;
    const h = 36;
    return vals
      .map((v, i) => {
        const x = (i / Math.max(1, vals.length - 1)) * w;
        const y = h - (v / max) * (h - 4) - 2;
        return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }

  protected readonly opsColumns: DataTableColumn<OpsLogRow>[] = [
    {
      id: "timestamp",
      label: "Cuando",
      hint: "Timestamp UTC del log en Loki.",
      get: (r) => r.timestamp,
      format: (v) => this.formatTs(String(v || "")),
    },
    {
      id: "service",
      label: "Servicio",
      hint: "compose_service del contenedor.",
      get: (r) => r.compose_service || "—",
    },
    {
      id: "level",
      label: "Nivel",
      hint: "Nivel JSON, label Loki o inferido del texto (uvicorn/nginx).",
      get: (r) => this.levelLabel(r.level || ""),
    },
    {
      id: "dur",
      label: "ms",
      hint: "duration_ms del hop (worker/API).",
      get: (r) => r.duration_ms ?? "—",
    },
    {
      id: "corr",
      label: "CorrId",
      hint: "Id de correlación entre api y workers.",
      get: (r) => r.corr_id || "—",
    },
    {
      id: "phase",
      label: "Fase",
      hint: "S4/S5 u otra fase del pipeline.",
      get: (r) => r.phase || "—",
      defaultVisible: false,
    },
    {
      id: "family",
      label: "Family",
      hint: "Familia del worker (s4/pruning/…).",
      get: (r) => r.family || "—",
      defaultVisible: false,
    },
    {
      id: "logger",
      label: "Logger",
      hint: "Logger Python de origen.",
      get: (r) => r.logger || "—",
      defaultVisible: false,
    },
    {
      id: "msg",
      label: "Mensaje",
      hint: "Mensaje corto; expandí (+) o Detalle para el payload completo.",
      get: (r) => {
        const text = (r.msg || r.line || "—").trim();
        return text.length > 140 ? `${text.slice(0, 140)}…` : text;
      },
    },
  ];

  protected readonly opsActions: DataTableAction<OpsLogRow>[] = [
    {
      label: "Ver conjunción",
      run: (row) => {
        if (!row.corr_id?.trim()) {
          this.openDrawer(row);
          return;
        }
        this.filterCorrId(row.corr_id);
      },
    },
    { label: "Detalle", run: (row) => this.openDrawer(row) },
  ];

  protected readonly auditColumns: DataTableColumn<AuditRow>[] = [
    { id: "at", label: "Cuando", hint: "Fecha y hora UTC del evento de bitácora.", get: (r) => r.at },
    { id: "action", label: "Acción", hint: "Operación auditable.", get: (r) => r.action },
    {
      id: "entity",
      label: "Entidad",
      hint: "Tabla o recurso afectado.",
      get: (r) => `${r.entity} ${r.entityId}`,
    },
    {
      id: "actor",
      label: "Actor",
      hint: "Quién ejecutó la acción.",
      get: (r) => r.actor || r.actorKind || "—",
    },
    { id: "ip", label: "IP", hint: "Dirección de origen.", get: (r) => r.ip || "—" },
    {
      id: "ua",
      label: "User-agent",
      hint: "Cliente HTTP.",
      get: (r) => r.userAgent || "—",
      defaultVisible: false,
    },
    {
      id: "path",
      label: "Ruta",
      hint: "Método y path HTTP.",
      get: (r) => `${r.requestMethod || ""} ${r.requestPath || ""}`.trim() || "—",
      defaultVisible: false,
    },
    { id: "summary", label: "Resumen", hint: "Descripción corta.", get: (r) => r.summary },
  ];

  protected readonly blockedColumns: DataTableColumn<BlockedIp>[] = [
    { id: "ip", label: "IP", hint: "Dirección bloqueada.", get: (r) => r.ip },
    { id: "reason", label: "Motivo", hint: "Nota del bloqueo.", get: (r) => r.reason || "—" },
    { id: "by", label: "Quién", hint: "Admin que bloqueó.", get: (r) => r.createdBy || "—" },
    { id: "at", label: "Desde", hint: "Alta de la regla.", get: (r) => r.createdAt },
  ];

  protected readonly blockedActions: DataTableAction<BlockedIp>[] = [
    { label: "Quitar", run: (row) => this.lab.unblockIp(row.ip), danger: true },
  ];

  trackAudit = (r: AuditRow) => r.id;
  trackBlocked = (r: BlockedIp) => r.ip;
  trackOps = (r: OpsLogRow, index: number) =>
    `${r.timestamp}|${r.compose_service}|${r.corr_id}|${index}`;

  block(): void {
    const ip = this.blockIp.trim();
    if (!ip) {
      return;
    }
    this.lab.blockIp(ip, this.blockReason.trim());
    this.blockIp = "";
    this.blockReason = "";
  }
}
