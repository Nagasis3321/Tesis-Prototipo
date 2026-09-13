import { Component, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LoadingSceneComponent } from "../../components/loading-scene/loading-scene.component";
import { LabStore } from "../../lab.store";
import { ChatService } from "../../chat.service";
import { FALLBACK_CATALOG } from "../../data/fallback-catalog";
import { AnswerLabel, CatalogItem, CatalogResponse, ChatTurnIn, CompareAnswer, CompareChoiceResponse, CompareResponse } from "../../api.types";
import { campaignMethodsForTurn } from "../../campaign-methods";

@Component({
  selector: "app-comparacion-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, LoadingSceneComponent],
  templateUrl: "./comparacion.view.html",
  styles: `
    app-loading-scene {
      display: block;
      min-height: min(28rem, 70vh);
      height: min(28rem, 70vh);
    }
  `,
})
export class ComparacionViewComponent {
  private chatApi = inject(ChatService);
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.protocolChips());
  protected readonly turn = computed(() => this.lab.state().lastTurn);
  catalog: CatalogResponse = FALLBACK_CATALOG;
  selected: string[] = campaignMethodsForTurn(null, 0, "elm");
  answers: CompareAnswer[] = [];
  simpleReply = "";
  loading = false;
  error = "";
  picked: AnswerLabel | "" = "";
  revealedId: string | null = null;

  constructor() {
    this.chatApi.catalog().subscribe({
      next: (cat: unknown) => (this.catalog = cat as CatalogResponse),
      error: () => (this.catalog = FALLBACK_CATALOG),
    });
    const assigned = this.lab.current()?.assigned;
    if (assigned) {
      this.selected = campaignMethodsForTurn(
        assigned.methodIds,
        assigned.currentQueryIndex || 0,
        assigned.seed || "elm",
      );
    }
  }

  items(): CatalogItem[] {
    return [...this.catalog.techniques, ...this.catalog.sequences];
  }

  question(): string {
    return this.turn()?.question || this.lab.current()?.assigned?.goldQueryIds
      .map((id) => this.lab.goldById(id)?.prompt)
      .find(Boolean) || "";
  }

  isOn(id: string): boolean {
    return this.selected.includes(id);
  }

  toggle(id: string): void {
    if (this.answers.length) {
      return;
    }
    const next = this.selected.includes(id)
      ? this.selected.filter((x) => x !== id)
      : [...this.selected, id];
    if (next.length > this.catalog.max_parallel) {
      return;
    }
    this.selected = next;
  }

  generate(): void {
    const question = this.question();
    if (!question || this.selected.length < 2) {
      this.error = "Hace falta una consulta y al menos dos técnicas.";
      return;
    }
    this.loading = true;
    this.error = "";
    this.answers = [];
    this.simpleReply = "";
    this.picked = "";
    this.revealedId = null;
    const history: ChatTurnIn[] = [];
    this.chatApi
      .compare(question, this.selected, history, this.turn()?.conversationId ?? null, this.lab.current()?.id ?? null)
      .subscribe({
        next: (out: unknown) => {
          const data = out as CompareResponse;
          this.loading = false;
          if (data.mode === "simple" || !data.needs_rating || !data.answers?.length) {
            this.simpleReply = data.reply || "";
            this.answers = [];
            return;
          }
          this.answers = data.answers;
        },
        error: (err: unknown) => {
          this.loading = false;
          const detail = (err as { error?: { detail?: unknown } })?.error?.detail;
          this.error = detail
            ? JSON.stringify(detail)
            : "No se pudo generar la comparación. Podés elegir igual sobre el texto del chat.";
        },
      });
  }

  choose(label: AnswerLabel): void {
    this.picked = label;
    const conv = this.turn()?.conversationId ?? null;
    this.chatApi.choose(conv, label, this.lab.current()?.id ?? null).subscribe({
      next: (out: unknown) => {
        const data = out as CompareChoiceResponse;
        this.revealedId = data.technique_id;
        this.lab.refresh();
      },
      error: () => {
        const idx = label.charCodeAt(0) - 65;
        const winner = this.selected[idx] || this.selected[0];
        this.revealedId = winner;
        this.lab.saveCompare(label, winner, winner);
      },
    });
  }
}
