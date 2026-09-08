import { Component, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";
import { Difficulty } from "../../lab.types";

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
  category = "";
  difficulty: Difficulty = "media";
  prompt = "";
  expectedHint = "";

  add(): void {
    if (!this.prompt.trim()) {
      return;
    }
    this.lab.addGold({
      category: this.category.trim() || "General",
      difficulty: this.difficulty,
      prompt: this.prompt.trim(),
      expectedHint: this.expectedHint.trim(),
    });
    this.category = "";
    this.prompt = "";
    this.expectedHint = "";
  }
}
