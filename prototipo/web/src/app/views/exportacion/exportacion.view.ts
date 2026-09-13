import { Component, computed, inject } from "@angular/core";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-exportacion-view",
  standalone: true,
  imports: [PageFrameComponent],
  templateUrl: "./exportacion.view.html",
})
export class ExportacionViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly snaps = computed(() => this.lab.state().snapshots);
  busy = false;

  downloadJson(): void {
    this.lab.downloadExport("dataset.json");
  }

  downloadTraces(): void {
    this.lab.downloadExport("trazas.csv");
  }

  downloadMethods(): void {
    this.lab.downloadExport("tecnicas.csv");
  }

  downloadCodebook(): void {
    this.lab.downloadExport("codebook.csv");
  }

  downloadLatex(): void {
    this.lab.downloadExport("tabla.tex");
  }

  downloadResearch(): void {
    this.lab.downloadExport("research.csv");
  }

  async freeze(): Promise<void> {
    this.busy = true;
    await this.lab.freezeSnapshot();
    this.busy = false;
  }
}
