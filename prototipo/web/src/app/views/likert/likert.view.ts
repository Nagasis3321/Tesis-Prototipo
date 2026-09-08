import { Component, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";
import { LikertScores } from "../../lab.types";
import { ChatService } from "../../chat.service";

const EMPTY: LikertScores = {
  utilidad: 0,
  claridad: 0,
  completitud: 0,
  confianza: 0,
  overall: 0,
};

@Component({
  selector: "app-likert-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink],
  templateUrl: "./likert.view.html",
})
export class LikertViewComponent {
  private chatApi = inject(ChatService);
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.protocolChips());
  protected readonly turn = computed(() => this.lab.state().lastTurn);
  scores: LikertScores = { ...EMPTY };
  saved = false;

  items(): { key: keyof LikertScores; label: string }[] {
    return [
      { key: "utilidad", label: "Utilidad" },
      { key: "claridad", label: "Claridad" },
      { key: "completitud", label: "Completitud" },
      { key: "confianza", label: "Confianza" },
      { key: "overall", label: "Global" },
    ];
  }

  setScore(key: keyof LikertScores, n: number): void {
    this.scores = { ...this.scores, [key]: n };
    this.saved = false;
  }

  complete(): boolean {
    return Object.values(this.scores).every((n) => n >= 1);
  }

  save(): void {
    if (!this.complete()) {
      return;
    }
    this.lab.saveLikert(this.scores);
    const conv = this.turn()?.conversationId ?? null;
    this.chatApi.rate(conv, this.scores.overall).subscribe();
    this.saved = true;
  }
}
