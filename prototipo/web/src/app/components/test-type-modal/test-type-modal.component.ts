import { Component, EventEmitter, Input, Output } from "@angular/core";
import { EvalType } from "../../api.types";

@Component({
  selector: "app-test-type-modal",
  standalone: true,
  templateUrl: "./test-type-modal.component.html",
  styleUrl: "./test-type-modal.component.css",
})
export class TestTypeModalComponent {
  @Input() open = false;
  @Input() types: EvalType[] = [];
  @Output() closed = new EventEmitter<void>();
  @Output() picked = new EventEmitter<"likert" | "compare">();

  select(id: EvalType["id"]): void {
    this.picked.emit(id);
  }

  close(): void {
    this.closed.emit();
  }
}
