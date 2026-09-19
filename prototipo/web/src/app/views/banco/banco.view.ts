import { Component, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-banco-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule],
  templateUrl: "./banco.view.html",
})
export class BancoViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly gold = computed(() => this.lab.state().gold);
  prompt = "";

  add(): void {
    if (!this.prompt.trim()) {
      return;
    }
    this.lab.addGold({
      category: "General",
      difficulty: "media",
      prompt: this.prompt.trim(),
      expectedHint: "",
    });
    this.prompt = "";
  }
}
