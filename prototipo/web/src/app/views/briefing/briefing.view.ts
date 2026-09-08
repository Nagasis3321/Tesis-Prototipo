import { Component, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-briefing-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink],
  templateUrl: "./briefing.view.html",
})
export class BriefingViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.protocolChips());
  protected readonly current = this.lab.current;
  protected readonly queries = computed(() => {
    const assigned = this.current()?.assigned;
    if (!assigned) {
      return [];
    }
    return assigned.goldQueryIds
      .map((id) => this.lab.goldById(id))
      .filter((g): g is NonNullable<typeof g> => !!g);
  });

  assign(): void {
    this.lab.assignBlock();
  }
}
