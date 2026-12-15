import { Component, inject } from "@angular/core";
import { UiStateService } from "../../ui-state.service";

@Component({
  selector: "app-theme-toggle",
  standalone: true,
  template: `
    <div class="theme-switch" role="group" aria-label="Tema de color">
      <button
        type="button"
        class="seg"
        [class.on]="ui.theme() === 'light'"
        [attr.aria-pressed]="ui.theme() === 'light'"
        aria-label="Tema claro"
        title="Tema claro"
        (click)="ui.setTheme('light')"
      >
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
        </svg>
      </button>
      <button
        type="button"
        class="seg"
        [class.on]="ui.theme() === 'dark'"
        [attr.aria-pressed]="ui.theme() === 'dark'"
        aria-label="Tema oscuro"
        title="Tema oscuro"
        (click)="ui.setTheme('dark')"
      >
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
        </svg>
      </button>
    </div>
  `,
  styles: `
    .theme-switch {
      display: inline-flex;
      align-items: center;
      gap: 0.15rem;
      padding: 0.18rem;
      background: var(--bg-card);
      border: 1px solid var(--line-strong);
      border-radius: 999px;
      flex-shrink: 0;
    }
    .seg {
      display: grid;
      place-items: center;
      width: 1.75rem;
      height: 1.55rem;
      padding: 0;
      border: 0;
      border-radius: 999px;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      transition: background-color 0.15s ease, color 0.15s ease;
    }
    .seg:hover:not(.on) {
      color: var(--text);
    }
    .seg.on {
      background: var(--accent);
      color: var(--accent-ink);
    }
    .seg:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
  `,
})
export class ThemeToggleComponent {
  protected readonly ui = inject(UiStateService);
}
