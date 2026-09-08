import { Component, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-panel-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink],
  templateUrl: "./panel.view.html",
})
export class PanelViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly totals = this.lab.totals;
  protected readonly methods = this.lab.methodStats;
  protected readonly users = this.lab.userStats;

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
