import { Injectable, signal } from "@angular/core";

const CHROME_KEY = "elmisio.participant.chromeCollapsed";

@Injectable({ providedIn: "root" })
export class UiStateService {
  private listeners: Array<() => void> = [];
  readonly participantChromeCollapsed = signal(this.readChrome());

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

  setParticipantChromeCollapsed(collapsed: boolean): void {
    this.participantChromeCollapsed.set(collapsed);
    try {
      sessionStorage.setItem(CHROME_KEY, collapsed ? "1" : "0");
    } catch {
      /* ignore */
    }
  }

  toggleParticipantChrome(): void {
    this.setParticipantChromeCollapsed(!this.participantChromeCollapsed());
  }

  private readChrome(): boolean {
    try {
      return sessionStorage.getItem(CHROME_KEY) === "1";
    } catch {
      return false;
    }
  }
}
