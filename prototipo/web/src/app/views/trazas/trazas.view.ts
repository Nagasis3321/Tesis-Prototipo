import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import { AuditRow, BlockedIp, OpsLogRow } from "../../lab.types";

type TrazasTab = "runtime" | "audit" | "security";

@Component({
  selector: "app-trazas-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule, DataTableComponent],
  templateUrl: "./trazas.view.html",
  styleUrl: "./trazas.view.css",
})
export class TrazasViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly chips = computed(() => this.lab.tesistaChips());

  protected readonly tab = signal<TrazasTab>("runtime");
  protected readonly opsRows = signal<OpsLogRow[]>([]);
  protected readonly opsBusy = signal(false);
  protected readonly opsError = signal("");
  protected readonly opsCount = signal(0);

  blockIp = "";
  blockReason = "";
  opsHours = 1;
  opsService = "all";
  opsLevel = "";
  opsQuery = "";
  opsCorrId = "";

  ngOnInit(): void {
    this.data.enter("trazas");
    this.reloadOps();
  }

  setTab(next: TrazasTab): void {
    this.tab.set(next);
    if (next === "runtime" && !this.opsRows().length && !this.opsBusy()) {
      this.reloadOps();
    }
  }

  reloadOps(): void {
    this.opsBusy.set(true);
    this.opsError.set("");
    this.lab
      .fetchOpsLogs({
        hours: this.opsHours,
        service: this.opsService || "all",
        q: this.opsQuery.trim(),
        level: this.opsLevel,
        corr_id: this.opsCorrId.trim(),
        limit: 500,
      })
      .subscribe({
        next: (body) => {
          this.opsRows.set(body.rows || []);
          this.opsCount.set(body.count ?? (body.rows || []).length);
          this.opsBusy.set(false);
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
          this.opsError.set(msg);
          this.opsRows.set([]);
          this.opsCount.set(0);
          this.opsBusy.set(false);
        },
      });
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
    this.reloadOps();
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
    this.lab.downloadExport(windowFile, params);
  }

  protected readonly opsColumns: DataTableColumn<OpsLogRow>[] = [
    {
      id: "timestamp",
      label: "Cuando",
      hint: "Timestamp UTC del log en Loki.",
      get: (r) => r.timestamp,
    },
    {
      id: "service",
      label: "Servicio",
      hint: "compose_service del contenedor.",
      get: (r) => r.compose_service || "—",
    },
    {
      id: "level",
      label: "Level",
      hint: "Nivel parseado del JSON de la app (si aplica).",
      get: (r) => r.level || "—",
    },
    {
      id: "corr",
      label: "CorrId",
      hint: "Id de correlación entre api y workers. Clic en Ver conjunción.",
      get: (r) => r.corr_id || "—",
    },
    {
      id: "msg",
      label: "Mensaje",
      hint: "Mensaje corto del log.",
      get: (r) => r.msg || r.line || "—",
    },
  ];

  protected readonly opsActions: DataTableAction<OpsLogRow>[] = [
    {
      label: "Ver conjunción",
      run: (row) => this.filterCorrId(row.corr_id),
    },
  ];

  protected readonly auditColumns: DataTableColumn<AuditRow>[] = [
    {
      id: "at",
      label: "Cuando",
      hint: "Fecha y hora UTC del evento de bitácora.",
      get: (r) => r.at,
    },
    {
      id: "action",
      label: "Acción",
      hint: "Alta, baja, modificación u otra operación auditable.",
      get: (r) => r.action,
    },
    {
      id: "entity",
      label: "Entidad",
      hint: "Tabla o recurso afectado y su identificador.",
      get: (r) => `${r.entity} ${r.entityId}`,
    },
    {
      id: "actor",
      label: "Actor",
      hint: "Quién ejecutó la acción (admin, participante o sistema).",
      get: (r) => r.actor || r.actorKind || "—",
    },
    {
      id: "ip",
      label: "IP",
      hint: "Dirección de origen del pedido.",
      get: (r) => r.ip || "—",
    },
    {
      id: "ua",
      label: "User-agent",
      hint: "Navegador o cliente HTTP informado.",
      get: (r) => r.userAgent || "—",
      defaultVisible: false,
    },
    {
      id: "path",
      label: "Ruta",
      hint: "Método y path HTTP del pedido.",
      get: (r) => `${r.requestMethod || ""} ${r.requestPath || ""}`.trim() || "—",
      defaultVisible: false,
    },
    {
      id: "summary",
      label: "Resumen",
      hint: "Descripción corta de lo que cambió.",
      get: (r) => r.summary,
    },
  ];

  protected readonly blockedColumns: DataTableColumn<BlockedIp>[] = [
    { id: "ip", label: "IP", hint: "Dirección bloqueada. El API responde 403.", get: (r) => r.ip },
    { id: "reason", label: "Motivo", hint: "Nota de por qué se bloqueó.", get: (r) => r.reason || "—" },
    { id: "by", label: "Quién", hint: "Administrador que cargó el bloqueo.", get: (r) => r.createdBy || "—" },
    { id: "at", label: "Desde", hint: "Momento en que quedó activa la regla.", get: (r) => r.createdAt },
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
