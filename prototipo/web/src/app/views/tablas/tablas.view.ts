import { Component, computed, inject } from "@angular/core";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableColumn } from "../../components/data-table/data-table.types";
import { LabStore } from "../../lab.store";
import { MethodStat } from "../../lab.types";

@Component({
  selector: "app-tablas-view",
  standalone: true,
  imports: [PageFrameComponent, DataTableComponent],
  templateUrl: "./tablas.view.html",
})
export class TablasViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly methods = this.lab.methodStats;
  protected readonly latex = computed(() => this.lab.latexTable());
  protected readonly totals = this.lab.totals;

  protected readonly columns: DataTableColumn<MethodStat>[] = [
    { id: "methodId", label: "Técnica", get: (m) => m.methodId },
    { id: "nResponses", label: "Respuestas", get: (m) => m.nResponses, align: "right" },
    { id: "nSelections", label: "Selecciones", get: (m) => m.nSelections, align: "right" },
    {
      id: "likertMean",
      label: "Likert",
      get: (m) => m.likertMean,
      format: (v) => (v == null ? "—" : String(v)),
      align: "right",
    },
    {
      id: "utilidad",
      label: "Utilidad",
      get: (m) => m.likertUtilidadMean,
      format: (v) => (v == null ? "—" : String(v)),
      align: "right",
    },
    {
      id: "completitud",
      label: "Completitud",
      get: (m) => m.likertCompletitudMean,
      format: (v) => (v == null ? "—" : String(v)),
      align: "right",
    },
    {
      id: "winRate",
      label: "Win-rate",
      get: (m) => m.winRate,
      format: (v) => (v == null ? "—" : `${Math.round(Number(v) * 100)} %`),
      align: "right",
    },
    { id: "tokensIn", label: "Tokens in", get: (m) => m.tokensInTotal, align: "right" },
    { id: "tokensOut", label: "Tokens out", get: (m) => m.tokensOutTotal, align: "right" },
    { id: "latency", label: "Latencia", get: (m) => m.latencyMean, align: "right" },
    {
      id: "reduceMs",
      label: "Reduce ms",
      get: (m) => m.reduceMsMean ?? null,
      defaultVisible: false,
      align: "right",
      format: (v) => (v == null ? "—" : String(Math.round(Number(v)))),
    },
    {
      id: "tokensCut",
      label: "Tok. recorte",
      get: (m) => m.tokensCutMean ?? null,
      defaultVisible: false,
      align: "right",
      format: (v) => (v == null ? "—" : String(Math.round(Number(v)))),
    },
    {
      id: "cost",
      label: "USD Claude",
      get: (m) => m.costClaudeUsdMean ?? null,
      defaultVisible: false,
      align: "right",
      format: (v) => (v == null ? "—" : Number(v).toFixed(4)),
    },
  ];

  trackMethod = (m: MethodStat) => m.methodId;
}
