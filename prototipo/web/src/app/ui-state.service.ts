import { Injectable, signal } from "@angular/core";

const CHROME_KEY = "elmisio.participant.chromeCollapsed";
const ADMIN_NAV_KEY = "elmisio.admin.navCollapsed";
const THEME_KEY = "elmisio.theme";

export type UiTheme = "dark" | "light";

@Injectable({ providedIn: "root" })
export class UiStateService {
  private listeners: Array<() => void> = [];
  readonly participantChromeCollapsed = signal(this.readChrome());
  readonly adminNavCollapsed = signal(this.readAdminNav());
  readonly theme = signal<UiTheme>(this.readTheme());

  constructor() {
    this.applyTheme(this.theme());
  }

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

  setAdminNavCollapsed(collapsed: boolean): void {
    this.adminNavCollapsed.set(collapsed);
    try {
      localStorage.setItem(ADMIN_NAV_KEY, collapsed ? "1" : "0");
    } catch {
      /* ignore */
    }
  }

  toggleAdminNav(): void {
    this.setAdminNavCollapsed(!this.adminNavCollapsed());
  }

  setTheme(theme: UiTheme): void {
    this.theme.set(theme);
    this.applyTheme(theme);
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      /* ignore */
    }
  }

  toggleTheme(): void {
    this.setTheme(this.theme() === "dark" ? "light" : "dark");
  }

  private readChrome(): boolean {
    try {
      return sessionStorage.getItem(CHROME_KEY) === "1";
    } catch {
      return false;
    }
  }

  private readAdminNav(): boolean {
    try {
      return localStorage.getItem(ADMIN_NAV_KEY) === "1";
    } catch {
      return false;
    }
  }

  private readTheme(): UiTheme {
    try {
      const stored = localStorage.getItem(THEME_KEY);
      if (stored === "light" || stored === "dark") {
        return stored;
      }
    } catch {
      /* ignore */
    }
    return "dark";
  }

  private applyTheme(theme: UiTheme): void {
    const root = document.documentElement;
    root.dataset["theme"] = theme;
    root.style.colorScheme = theme;
  }
}
