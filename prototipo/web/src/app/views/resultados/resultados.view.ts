import { Component, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableColumn } from "../../components/data-table/data-table.types";
import { LabStore } from "../../lab.store";
import { MethodStat, UserStat } from "../../lab.types";
import { downloadCsv, downloadJson, downloadSimplePdf } from "../../utils/table-export";

@Component({
  selector: "app-resultados-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, FormsModule, DataTableComponent],
  templateUrl: "./resultados.view.html",
  styleUrl: "./resultados.view.css",
})
export class ResultadosViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly totals = this.lab.totals;
  protected readonly methods = this.lab.methodStats;
  protected readonly users = this.lab.userStats;

  protected readonly methodColumns: DataTableColumn<MethodStat>[] = [
    { id: "methodId", label: "Técnica", get: (m) => m.methodId },
    { id: "nResponses", label: "Respuestas", get: (m) => m.nResponses, align: "right" },
    { id: "nLikert", label: "Likert", get: (m) => m.nLikert, align: "right" },
    { id: "nCompare", label: "Compare", get: (m) => m.nCompare, align: "right" },
    { id: "nSelections", label: "Selecciones", get: (m) => m.nSelections, align: "right" },
    {
      id: "winRate",
      label: "Win-rate",
      get: (m) => m.winRate,
      align: "right",
      format: (v) => this.pct(v as number | null),
    },
    {
      id: "likertMean",
      label: "Likert media",
      get: (m) => m.likertMean,
      align: "right",
      format: (v) => (v == null ? "—" : String(v)),
    },
    {
      id: "utilidad",
      label: "Utilidad",
      get: (m) => m.likertUtilidadMean,
      align: "right",
      format: (v) => (v == null ? "—" : String(v)),
    },
    {
      id: "completitud",
      label: "Completitud",
      get: (m) => m.likertCompletitudMean,
      align: "right",
      format: (v) => (v == null ? "—" : String(v)),
    },
    { id: "tokensIn", label: "Tokens in", get: (m) => m.tokensInTotal, align: "right" },
    { id: "tokensOut", label: "Tokens out", get: (m) => m.tokensOutTotal, align: "right" },
    {
      id: "tokensInMean",
      label: "Tok. in media",
      get: (m) => m.tokensInMean,
      align: "right",
      defaultVisible: false,
      format: (v) => (v == null ? "—" : String(v)),
    },
    {
      id: "tokensOutMean",
      label: "Tok. out media",
      get: (m) => m.tokensOutMean,
      align: "right",
      defaultVisible: false,
      format: (v) => (v == null ? "—" : String(v)),
    },
    {
      id: "latency",
      label: "Latencia",
      get: (m) => m.latencyMean,
      align: "right",
      format: (v) => `${v} ms`,
    },
  ];

  protected readonly userColumns: DataTableColumn<UserStat>[] = [
    { id: "code", label: "Usuario", get: (u) => u.code },
    {
      id: "name",
      label: "Nombre",
      get: (u) => `${u.firstName} ${u.lastName}`.trim(),
    },
    { id: "email", label: "Correo", get: (u) => u.email || "—" },
    { id: "dni", label: "DNI", get: (u) => u.dni || "—" },
    { id: "role", label: "Rol", get: (u) => u.role },
    {
      id: "status",
      label: "Estado",
      get: (u) => this.lab.statusLabel(u.status),
    },
    { id: "nResponses", label: "Respuestas", get: (u) => u.nResponses, align: "right" },
    { id: "nSelections", label: "Selecciones", get: (u) => u.nSelections, align: "right" },
    { id: "tokensIn", label: "Tokens in", get: (u) => u.tokensInTotal, align: "right" },
    { id: "tokensOut", label: "Tokens out", get: (u) => u.tokensOutTotal, align: "right" },
  ];

  trackMethod = (m: MethodStat) => m.methodId;
  trackUser = (u: UserStat) => u.id;

  pct(n: number | null): string {
    return n == null ? "—" : `${Math.round(n * 100)} %`;
  }

  coverage(): string {
    const t = this.totals();
    return t.coveragePct == null ? "—" : `${t.coveragePct} %`;
  }

  exportMuestra(): void {
    const t = this.totals();
    downloadCsv(
      "resultados-muestra.csv",
      ["indicador", "valor"],
      [
        ["usuarios", t.nUsers],
        ["registrados", t.nRegistered],
        ["completos", t.nComplete],
        ["objetivo", t.nTarget],
        ["cobertura_pct", t.coveragePct ?? ""],
        ["respuestas", t.nResponses],
        ["likert", t.nLikert],
        ["comparaciones", t.nCompare],
        ["tokens_in", t.tokensInTotal],
        ["tokens_out", t.tokensOutTotal],
      ],
    );
  }

  exportMuestraJson(): void {
    downloadJson("resultados-muestra.json", {
      exportedAt: new Date().toISOString(),
      totals: this.totals(),
    });
  }

  exportMuestraPdf(): void {
    const t = this.totals();
    downloadSimplePdf("resultados-muestra.pdf", "Resultados · muestra", [
      `Completos: ${t.nComplete}/${t.nTarget}`,
      `Cobertura: ${this.coverage()}`,
      `Respuestas: ${t.nResponses}`,
      `Comparaciones: ${t.nCompare}`,
      `Tokens in/out: ${t.tokensInTotal}/${t.tokensOutTotal}`,
    ]);
  }

  downloadPack(name: string): void {
    this.lab.downloadExport(name);
  }
}
