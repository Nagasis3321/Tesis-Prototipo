import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { LabStore } from "../../lab.store";
import { methodLabel } from "../../method-label";
import { AuditRow, BlockedIp, MethodStat, TraceRow } from "../../lab.types";

@Component({
  selector: "app-trazas-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule, DataTableComponent],
  templateUrl: "./trazas.view.html",
  styleUrl: "./trazas.view.css",
})
export class TrazasViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  protected readonly methodLabel = methodLabel;
  protected readonly chips = computed(() => this.lab.tesistaChips());
  methodFilter = signal("");
  userFilter = signal("");
  blockIp = "";
  blockReason = "";

  ngOnInit(): void {
    this.lab.refresh();
  }

  protected readonly techniques = computed((): MethodStat[] => this.lab.groupMethods());

  protected readonly rows = computed(() => {
    const method = this.methodFilter();
    const user = this.userFilter();
    return this.lab.validTraces().filter((t) => {
      if (method && t.methodId !== method) {
        return false;
      }
      if (user && t.participantId !== user) {
        return false;
      }
      return true;
    });
  });

  protected readonly techniqueColumns: DataTableColumn<MethodStat>[] = [
    {
      id: "method",
      label: "Técnica",
      get: (m) => `${methodLabel(m.methodId)} (${m.methodId})`,
    },
    { id: "n", label: "N", get: (m) => m.nResponses, align: "right" },
    {
      id: "reduceMs",
      label: "Reduce ms",
      get: (m) => m.reduceMsMean ?? null,
      align: "right",
      format: (v) => this.fmt(v as number | null),
    },
    {
      id: "received",
      label: "Tok. recibidos",
      get: (m) => m.tokensReceivedMean ?? null,
      align: "right",
      format: (v) => this.fmt(v as number | null),
    },
    {
      id: "cut",
      label: "Tok. recortados",
      get: (m) => m.tokensCutMean ?? null,
      align: "right",
      format: (v) => this.fmt(v as number | null),
    },
    {
      id: "speed",
      label: "Vel. tok/s",
      get: (m) => m.processingSpeedTokSMean ?? null,
      align: "right",
      format: (v) => this.fmt(v as number | null, 1),
    },
    {
      id: "usd",
      label: "USD Claude",
      get: (m) => m.costClaudeUsdMean ?? null,
      align: "right",
      format: (v) => this.fmt(v as number | null, 4),
    },
    { id: "latency", label: "Latencia", get: (m) => m.latencyMean, align: "right" },
  ];

  protected readonly traceColumns: DataTableColumn<TraceRow>[] = [
    { id: "id", label: "Id", get: (t) => t.id },
    { id: "user", label: "Usuario", get: (t) => this.code(t.participantId) },
    { id: "query", label: "Consulta", get: (t) => t.query },
    { id: "method", label: "Técnica", get: (t) => t.methodId },
    { id: "eval", label: "Eval", get: (t) => t.evalKind ?? "—" },
    { id: "pick", label: "Selección", get: (t) => t.compareWinnerId ?? "—" },
    { id: "tokensIn", label: "Tok. in", get: (t) => t.tokensIn, align: "right" },
    { id: "received", label: "Recibidos", get: (t) => t.tokensReceived ?? null, align: "right" },
    { id: "cut", label: "Recorte", get: (t) => t.tokensCut ?? null, align: "right" },
    { id: "reduce", label: "Reduce ms", get: (t) => t.reduceMs ?? null, align: "right" },
    { id: "ms", label: "ms", get: (t) => t.latencyMs, align: "right" },
    {
      id: "choice",
      label: "Opción",
      get: (t) => t.compareChoice ?? null,
      defaultVisible: false,
    },
    {
      id: "answer",
      label: "Respuesta",
      get: (t) => t.answer ?? null,
      defaultVisible: false,
    },
  ];

  protected readonly auditColumns: DataTableColumn<AuditRow>[] = [
    { id: "at", label: "Cuando", get: (r) => r.at },
    { id: "action", label: "Acción", get: (r) => r.action },
    { id: "entity", label: "Entidad", get: (r) => `${r.entity} ${r.entityId}` },
    { id: "actor", label: "Actor", get: (r) => r.actor || r.actorKind || "—" },
    { id: "ip", label: "IP", get: (r) => r.ip || "—" },
    { id: "summary", label: "Resumen", get: (r) => r.summary },
  ];

  protected readonly blockedColumns: DataTableColumn<BlockedIp>[] = [
    { id: "ip", label: "IP", get: (r) => r.ip },
    { id: "reason", label: "Motivo", get: (r) => r.reason || "—" },
    { id: "by", label: "Quién", get: (r) => r.createdBy || "—" },
    { id: "at", label: "Desde", get: (r) => r.createdAt },
  ];

  protected readonly blockedActions: DataTableAction<BlockedIp>[] = [
    { label: "Quitar", run: (row) => this.lab.unblockIp(row.ip), danger: true },
  ];

  trackMethod = (m: MethodStat) => m.methodId;
  trackTrace = (t: TraceRow) => t.id;
  trackAudit = (r: AuditRow) => r.id;
  trackBlocked = (r: BlockedIp) => r.ip;

  traceDetail = (t: TraceRow): string => {
    const answer = (t.answer || "").trim();
    return [
      `Consulta: ${t.query}`,
      `Técnica: ${t.methodId}`,
      `Opción: ${t.compareChoice || "—"} · ganadora: ${t.compareWinnerId || "—"}`,
      answer ? `Respuesta:\n${answer}` : "Sin texto de respuesta.",
    ].join("\n");
  };

  methods(): string[] {
    return [...new Set(this.lab.state().traces.map((t) => t.methodId))].sort();
  }

  code(id: string): string {
    return this.lab.state().participants.find((p) => p.id === id)?.code ?? id;
  }

  fmt(n: number | null | undefined, digits = 0): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return digits ? n.toFixed(digits) : String(Math.round(n));
  }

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
