import { Component, EventEmitter, HostListener, Input, Output } from "@angular/core";
import {
  modelsForTopic,
  PromptModel,
  promptAnswered,
  PromptTopic,
  PromptsCatalog,
} from "../../prompt-catalog";

@Component({
  selector: "app-topics-modal",
  standalone: true,
  templateUrl: "./topics-modal.component.html",
  styleUrl: "./topics-modal.component.css",
})
export class TopicsModalComponent {
  @Input() open = false;
  @Input() catalog: PromptsCatalog | null = null;
  @Input() asked: string[] = [];
  @Input() canAsk = false;
  @Input() selectedId = "";
  @Input() goldTotal = 10;
  @Output() closed = new EventEmitter<void>();
  @Output() picked = new EventEmitter<string>();
  @Output() ask = new EventEmitter<string>();
  @Output() guide = new EventEmitter<string>();

  @HostListener("document:keydown.escape")
  onEsc(): void {
    if (this.open) {
      this.close();
    }
  }

  close(): void {
    this.closed.emit();
  }

  topics(): PromptTopic[] {
    return this.catalog?.topics ?? [];
  }

  selected(): PromptTopic | null {
    return this.topics().find((item) => item.id === this.selectedId) ?? null;
  }

  questions(): PromptModel[] {
    const topic = this.selected();
    if (!topic || !this.catalog) {
      return [];
    }
    return modelsForTopic(this.catalog, topic.category);
  }

  guideText(): string {
    return this.selected()?.guide ?? "";
  }

  answeredCount(topic: PromptTopic): number {
    if (!this.catalog) {
      return 0;
    }
    return modelsForTopic(this.catalog, topic.category).filter((row) =>
      promptAnswered(row.prompt, this.asked),
    ).length;
  }

  answered(row: PromptModel): boolean {
    return promptAnswered(row.prompt, this.asked);
  }

  select(id: string): void {
    this.picked.emit(id);
  }

  pick(row: PromptModel): void {
    if (!this.canAsk || this.answered(row)) {
      return;
    }
    this.ask.emit(row.prompt);
  }

  guideNow(): void {
    const text = this.guideText();
    if (!this.canAsk || !text) {
      return;
    }
    this.guide.emit(text);
  }
}
