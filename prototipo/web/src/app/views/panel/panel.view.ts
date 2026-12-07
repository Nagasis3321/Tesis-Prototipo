import { Component, OnInit, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { TipComponent } from "../../components/tip/tip.component";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import { techniquePanelColumns } from "../../admin-columns";
import { MethodStat } from "../../lab.types";
import { TIPS } from "../../metric-tips";

@Component({
  selector: "app-panel-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, DataTableComponent, TipComponent],
  templateUrl: "./panel.view.html",
  styleUrl: "./panel.view.css",
})
export class PanelViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly tips = TIPS;
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly totals = this.lab.totals;
  protected readonly methods = computed((): MethodStat[] => this.lab.groupMethods());
  protected readonly columns = techniquePanelColumns();

  trackMethod = (m: MethodStat, index: number) => m.methodId || index;

  ngOnInit(): void {
    this.data.enter("panel");
  }

  alerts(): string[] {
    const out: string[] = [];
    const t = this.totals();
    const p = this.lab.state().protocol;
    if (t.nComplete < p.nTarget) {
      out.push(`Muestra incompleta: ${t.nComplete} / ${p.nTarget} sesiones cerradas.`);
    }
    for (const m of this.methods()) {
      if (m.nResponses < 3) {
        out.push(`${m.methodId}: solo ${m.nResponses} respuesta(s).`);
      }
    }
    const fps = new Set(this.lab.validTraces().map((r) => r.kbFingerprint));
    if (fps.size > 1) {
      out.push("Hay más de un fingerprint de KB en las trazas.");
    }
    return out;
  }
}
