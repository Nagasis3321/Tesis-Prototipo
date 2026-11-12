import { Component, inject } from "@angular/core";
import { UiStateService } from "../../ui-state.service";

@Component({
  selector: "app-theme-toggle",
  standalone: true,
  template: `
    <button
      type="button"
      class="theme-toggle"
      [attr.aria-pressed]="ui.theme() === 'light'"
      [attr.aria-label]="ui.theme() === 'light' ? 'Cambiar a tema oscuro' : 'Cambiar a tema claro'"
      [title]="ui.theme() === 'light' ? 'Tema oscuro' : 'Tema claro'"
      (click)="ui.toggleTheme()"
    >
      {{ ui.theme() === "light" ? "Oscuro" : "Claro" }}
    </button>
  `,
  styles: `
    .theme-toggle {
      font: inherit;
      font-size: 0.72rem;
      letter-spacing: 0.02em;
      color: var(--text);
      background: var(--bg-card);
      border: 1px solid var(--line-strong);
      border-radius: 999px;
      padding: 0.25rem 0.7rem;
      cursor: pointer;
      flex-shrink: 0;
    }
    .theme-toggle:hover,
    .theme-toggle:focus-visible {
      border-color: var(--accent);
      color: var(--accent);
      outline: none;
    }
  `,
})
export class ThemeToggleComponent {
  protected readonly ui = inject(UiStateService);
}
