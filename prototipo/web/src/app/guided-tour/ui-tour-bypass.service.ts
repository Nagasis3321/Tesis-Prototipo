import { Injectable, signal } from "@angular/core";

/**
 * TEMPORAL — acceso libre a pasos del participante para probar la guía
 * sin backend. Sacar cuando el sistema vuelva.
 */
const KEY = "elmisio.participant.uiBypass";

@Injectable({ providedIn: "root" })
export class UiTourBypassService {
  readonly enabled = signal(this.read());

  isEnabled(): boolean {
    return this.enabled();
  }

  enable(): void {
    this.enabled.set(true);
    try {
      sessionStorage.setItem(KEY, "1");
    } catch {
      /* ignore */
    }
  }

  disable(): void {
    this.enabled.set(false);
    try {
      sessionStorage.removeItem(KEY);
    } catch {
      /* ignore */
    }
  }

  toggle(): void {
    if (this.enabled()) {
      this.disable();
    } else {
      this.enable();
    }
  }

  private read(): boolean {
    try {
      if (sessionStorage.getItem(KEY) === "1") {
        return true;
      }
      // También por query: ?uiBypass=1
      if (typeof location !== "undefined") {
        const q = new URLSearchParams(location.search);
        if (q.get("uiBypass") === "1") {
          sessionStorage.setItem(KEY, "1");
          return true;
        }
      }
    } catch {
      /* ignore */
    }
    return false;
  }
}
