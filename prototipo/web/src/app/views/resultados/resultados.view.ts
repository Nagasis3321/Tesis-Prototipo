import { Component, OnInit, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { TipComponent } from "../../components/tip/tip.component";
import { LabStore } from "../../lab.store";
import { MethodStat } from "../../lab.types";
import { techniqueResultColumns } from "../../admin-columns";
import { TIPS } from "../../metric-tips";

@Component({
  selector: "app-resultados-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, DataTableComponent, TipComponent],
  templateUrl: "./resultados.view.html",
  styleUrl: "./resultados.view.css",
})
export class ResultadosViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  protected readonly tips = TIPS;
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly totals = this.lab.totals;
  protected readonly methods = computed(() => this.lab.groupMethods());
  protected readonly methodColumns = techniqueResultColumns();

  trackMethod = (m: MethodStat, index: number) => m.methodId || index;

  ngOnInit(): void {
    this.lab.refresh();
  }

  coverage(): string {
    const t = this.totals();
    return t.coveragePct == null ? "—" : `${t.coveragePct} %`;
  }
}
