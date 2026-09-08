import { Component, EventEmitter, Input, Output } from "@angular/core";
import { AnswerLabel, CompareAnswer } from "../../api.types";
import { AnswerRichTextComponent } from "../answer-rich-text/answer-rich-text.component";
import { LoadingSceneComponent } from "../loading-scene/loading-scene.component";

export interface TrialRating {
  choice: AnswerLabel;
  utilidad: number;
  completitud: number;
}

@Component({
  selector: "app-answer-options-modal",
  standalone: true,
  imports: [AnswerRichTextComponent, LoadingSceneComponent],
  templateUrl: "./answer-options-modal.component.html",
  styleUrl: "./answer-options-modal.component.css",
})
export class AnswerOptionsModalComponent {
  @Input() open = false;
  @Input() question = "";
  @Input() answers: CompareAnswer[] = [];
  @Input() loading = false;
  @Input() error = "";
  @Input() picked: AnswerLabel | "" = "";
  @Input() closable = false;

  @Output() closed = new EventEmitter<void>();
  @Output() generate = new EventEmitter<void>();
  @Output() choose = new EventEmitter<AnswerLabel>();
  @Output() confirm = new EventEmitter<TrialRating>();

  utilidad = 0;
  completitud = 0;

  close(): void {
    if (this.loading || !this.closable) {
      return;
    }
    this.closed.emit();
  }

  pick(label: AnswerLabel): void {
    if (this.loading) {
      return;
    }
    this.choose.emit(label);
  }

  setScore(key: "utilidad" | "completitud", n: number): void {
    this[key] = n;
  }

  canConfirm(): boolean {
    return !!this.picked && this.utilidad >= 1 && this.completitud >= 1 && !this.loading;
  }

  submit(): void {
    if (!this.canConfirm() || !this.picked) {
      return;
    }
    this.confirm.emit({
      choice: this.picked,
      utilidad: this.utilidad,
      completitud: this.completitud,
    });
    this.utilidad = 0;
    this.completitud = 0;
  }

  tone(label: string): string {
    if (label === "B") {
      return "amber";
    }
    if (label === "C") {
      return "sky";
    }
    return "teal";
  }
}
