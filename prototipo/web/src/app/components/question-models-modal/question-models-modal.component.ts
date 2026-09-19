import { Component, EventEmitter, HostListener, Input, Output } from "@angular/core";
import { PromptModel, promptAnswered, PromptTopic, PromptsCatalog } from "../../prompt-catalog";

interface PromptGroup {
  category: string;
  short: string;
  items: PromptModel[];
}

@Component({
  selector: "app-question-models-modal",
  standalone: true,
  templateUrl: "./question-models-modal.component.html",
  styleUrl: "./question-models-modal.component.css",
})
export class QuestionModelsModalComponent {
  @Input() open = false;
  @Input() catalog: PromptsCatalog | null = null;
  @Input() asked: string[] = [];
  @Input() assignedPrompts: string[] = [];
  @Input() canAsk = false;
  @Input() filter = "";
  @Input() goldTotal = 10;
  @Output() closed = new EventEmitter<void>();
  @Output() filterChange = new EventEmitter<string>();
  @Output() ask = new EventEmitter<string>();
  @Output() review = new EventEmitter<string>();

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

  models(): PromptModel[] {
    const rows = this.catalog?.questions ?? [];
    if (!this.filter) {
      return rows;
    }
    return rows.filter((row) => row.category === this.filter);
  }

  groups(): PromptGroup[] {
    const byCat = new Map<string, PromptModel[]>();
    for (const row of this.models()) {
      const list = byCat.get(row.category) ?? [];
      list.push(row);
      byCat.set(row.category, list);
    }
    const out: PromptGroup[] = [];
    for (const topic of this.topics()) {
      const items = byCat.get(topic.category);
      if (items?.length) {
        out.push({ category: topic.category, short: topic.short, items });
      }
    }
    for (const [category, items] of byCat) {
      if (out.some((group) => group.category === category)) {
        continue;
      }
      out.push({ category, short: category, items });
    }
    return out;
  }

  doneCount(): number {
    return (this.catalog?.questions ?? []).filter((row) => this.answered(row)).length;
  }

  totalCount(): number {
    return this.catalog?.questions.length ?? 0;
  }

  answered(row: PromptModel): boolean {
    return promptAnswered(row.prompt, this.asked);
  }

  assigned(row: PromptModel): boolean {
    return promptAnswered(row.prompt, this.assignedPrompts);
  }

  setFilter(category: string): void {
    this.filterChange.emit(this.filter === category ? "" : category);
  }

  pick(row: PromptModel): void {
    if (this.answered(row)) {
      this.review.emit(row.prompt);
      return;
    }
    if (!this.canAsk) {
      return;
    }
    this.ask.emit(row.prompt);
  }
}
