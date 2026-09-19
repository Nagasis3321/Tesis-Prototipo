import { Component, OnInit, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { LabStore } from "../../lab.store";
import { AuditRow, BlockedIp } from "../../lab.types";

@Component({
  selector: "app-trazas-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule, DataTableComponent],
  templateUrl: "./trazas.view.html",
  styleUrl: "./trazas.view.css",
})
export class TrazasViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  blockIp = "";
  blockReason = "";

  ngOnInit(): void {
    this.lab.refresh();
  }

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
