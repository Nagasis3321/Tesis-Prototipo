import { Component, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";
import { ProtocolConfig } from "../../lab.types";

@Component({
  selector: "app-muestreo-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule],
  templateUrl: "./muestreo.view.html",
})
export class MuestreoViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  form: ProtocolConfig = { ...this.lab.state().protocol };

  save(): void {
    this.lab.saveProtocol({
      nTarget: Number(this.form.nTarget),
      quotaLikert: Number(this.form.quotaLikert),
      quotaCompare: Number(this.form.quotaCompare),
      goldPerSession: Number(this.form.goldPerSession || 10),
      inclusion: this.form.inclusion,
      exclusion: this.form.exclusion,
      seed: this.form.seed,
      version: this.form.version,
    });
    this.form = { ...this.lab.state().protocol };
  }

  freeze(): void {
    this.lab.freezeProtocol();
    this.form = { ...this.lab.state().protocol };
  }
}
