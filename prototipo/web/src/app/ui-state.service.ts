import { Injectable } from "@angular/core";

@Injectable({ providedIn: "root" })
export class UiStateService {
  private listeners: Array<() => void> = [];

  requestEval(): void {
    for (const fn of this.listeners) {
      fn();
    }
  }

  onEval(fn: () => void): () => void {
    this.listeners.push(fn);
    return () => {
      this.listeners = this.listeners.filter((item) => item !== fn);
    };
  }
}
