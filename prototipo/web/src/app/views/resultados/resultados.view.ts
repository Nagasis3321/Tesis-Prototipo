import { Component, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { LabStore } from "../../lab.store";
import { MethodStat } from "../../lab.types";
import { techniqueResultColumns } from "../../admin-columns";

@Component({
  selector: "app-resultados-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, DataTableComponent],
  templateUrl: "./resultados.view.html",
  styleUrl: "./resultados.view.css",
})
export class ResultadosViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly totals = this.lab.totals;
  protected readonly methods = computed(() =>
    this.lab.groupMethods().length ? this.lab.groupMethods() : this.lab.methodStats(),
  );
  protected readonly methodColumns = techniqueResultColumns();

  trackMethod = (m: MethodStat) => m.methodId;

  coverage(): string {
    const t = this.totals();
    return t.coveragePct == null ? "—" : `${t.coveragePct} %`;
  }
}
