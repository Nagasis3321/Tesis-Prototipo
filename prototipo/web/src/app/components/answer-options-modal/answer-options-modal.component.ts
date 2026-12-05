import {
  Component,
  EventEmitter,
  Input,
  OnChanges,
  Output,
  SimpleChanges,
} from "@angular/core";
import { AnswerLabel, CompareAnswer } from "../../api.types";
import { AnswerRichTextComponent } from "../answer-rich-text/answer-rich-text.component";
import { CubeLoaderComponent } from "../loading-scene/cube-loader.component";
import { LoadingSceneComponent } from "../loading-scene/loading-scene.component";

export interface TrialRating {
  choice: AnswerLabel;
  utilidad: number;
  completitud: number;
}

@Component({
  selector: "app-answer-options-modal",
  standalone: true,
  imports: [AnswerRichTextComponent, CubeLoaderComponent, LoadingSceneComponent],
  templateUrl: "./answer-options-modal.component.html",
  styleUrl: "./answer-options-modal.component.css",
})
export class AnswerOptionsModalComponent implements OnChanges {
  @Input() open = false;
  @Input() question = "";
  @Input() answers: CompareAnswer[] = [];
  @Input() loading = false;
  @Input() error = "";
  /** Cola de compare llena (COMPARE_BUSY): mensaje de reintentar en unos minutos. */
  @Input() busyQueue = false;
  @Input() picked: AnswerLabel | "" = "";
  @Input() closable = false;
  @Input() reviewing = false;
  @Input() seedUtilidad = 0;
  @Input() seedCompletitud = 0;

  @Output() closed = new EventEmitter<void>();
  @Output() generate = new EventEmitter<void>();
  @Output() choose = new EventEmitter<AnswerLabel>();
  @Output() confirm = new EventEmitter<TrialRating>();

  utilidad = 0;
  completitud = 0;
  submitting = false;
  /** Panel de ayuda: cómo elegir y qué significan las notas 1–5. */
  guideOpen = false;
  /** Opción visible en el carrusel móvil (un solo recuadro). */
  viewingLabel: AnswerLabel | "" = "";

  ngOnChanges(changes: SimpleChanges): void {
    if (changes["answers"] || changes["open"]) {
      this.syncViewingLabel();
    }
    if (changes["picked"] && this.picked) {
      this.viewingLabel = this.picked;
    }
    if (changes["open"]) {
      this.submitting = false;
      this.guideOpen = false;
      if (this.open) {
        this.utilidad = this.seedUtilidad || 0;
        this.completitud = this.seedCompletitud || 0;
      }
    }
  }

  close(): void {
    if (!this.closable) {
      return;
    }
    this.guideOpen = false;
    this.closed.emit();
  }

  toggleGuide(): void {
    this.guideOpen = !this.guideOpen;
  }

  closeGuide(): void {
    this.guideOpen = false;
  }

  view(label: AnswerLabel): void {
    this.viewingLabel = label;
  }

  viewRelative(delta: number): void {
    if (!this.answers.length) {
      return;
    }
    const labels = this.answers.map((item) => item.label);
    const current = this.viewingLabel || labels[0];
    const idx = Math.max(0, labels.indexOf(current as AnswerLabel));
    const next = (idx + delta + labels.length) % labels.length;
    this.viewingLabel = labels[next];
  }

  pick(label: AnswerLabel): void {
    if (this.loading || this.submitting) {
      return;
    }
    this.viewingLabel = label;
    this.choose.emit(label);
  }

  setScore(key: "utilidad" | "completitud", n: number): void {
    this[key] = n;
  }

  canConfirm(): boolean {
    return (
      !!this.picked &&
      this.utilidad >= 1 &&
      this.completitud >= 1 &&
      !this.loading &&
      !this.submitting
    );
  }

  submit(): void {
    if (!this.canConfirm() || !this.picked) {
      return;
    }
    this.submitting = true;
    this.confirm.emit({
      choice: this.picked,
      utilidad: this.utilidad,
      completitud: this.completitud,
    });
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

  private syncViewingLabel(): void {
    if (!this.answers.length) {
      this.viewingLabel = "";
      return;
    }
    const labels = this.answers.map((item) => item.label);
    if (this.picked && labels.includes(this.picked)) {
      this.viewingLabel = this.picked;
      return;
    }
    if (this.viewingLabel && labels.includes(this.viewingLabel as AnswerLabel)) {
      return;
    }
    this.viewingLabel = labels[0];
  }
}
