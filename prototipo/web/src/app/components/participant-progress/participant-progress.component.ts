import { Component, Input, computed, inject } from "@angular/core";
import { Router } from "@angular/router";
import { ThemeToggleComponent } from "../theme-toggle/theme-toggle.component";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore } from "../../participant-session.store";
import { UiStateService } from "../../ui-state.service";

export type ParticipantStep = "ficha" | "chat" | "resumen" | "feedback";

const PATHS: Record<ParticipantStep, string> = {
  ficha: "/participante/ficha",
  chat: "/participante/chat",
  resumen: "/participante/resumen",
  feedback: "/participante/feedback",
};

@Component({
  selector: "app-participant-progress",
  standalone: true,
  imports: [ThemeToggleComponent],
  template: `
    <div class="chrome" [class.collapsed]="collapsed()">
      <div class="chrome-bar">
        <p class="chrome-label">
          @if (collapsed()) {
            Paso {{ indexOf(current) + 1 }} · {{ currentLabel() }}
          } @else {
            Progreso de la sesión
          }
        </p>
        <div class="chrome-actions">
          <app-theme-toggle />
          <button
            type="button"
            class="chrome-toggle"
            [attr.aria-expanded]="!collapsed()"
            [attr.aria-controls]="listId"
            (click)="toggle()"
          >
            {{ collapsed() ? "Expandir" : "Comprimir" }}
          </button>
          <button type="button" class="chrome-logout" (click)="logout()">
            Cerrar sesión
          </button>
        </div>
      </div>

      @if (!collapsed()) {
        <ol class="steps" [attr.id]="listId" aria-label="Progreso de la sesión">
          @for (step of steps; track step.id) {
            <li
              [class.on]="step.id === current"
              [class.done]="isDone(step.id)"
              [class.ready]="isReady(step.id)"
              [class.locked]="isLocked(step.id)"
            >
              @if (canGo(step.id)) {
                <button
                  type="button"
                  [attr.aria-current]="step.id === current ? 'step' : null"
                  [attr.title]="hint(step.id)"
                  (click)="go(step.id)"
                >
                  <span class="n">{{ $index + 1 }}</span>
                  {{ step.label }}
                </button>
              } @else {
                <span
                  class="idle"
                  [attr.aria-current]="step.id === current ? 'step' : null"
                  [attr.title]="hint(step.id)"
                >
                  <span class="n">{{ $index + 1 }}</span>
                  {{ step.label }}
                </span>
              }
            </li>
          }
        </ol>
      } @else {
        <ol class="steps compact" [attr.id]="listId" aria-label="Progreso de la sesión">
          @for (step of steps; track step.id) {
            <li
              [class.on]="step.id === current"
              [class.done]="isDone(step.id)"
              [class.ready]="isReady(step.id)"
              [class.locked]="isLocked(step.id)"
            >
              @if (canGo(step.id)) {
                <button
                  type="button"
                  [attr.aria-current]="step.id === current ? 'step' : null"
                  [attr.title]="hint(step.id)"
                  (click)="go(step.id)"
                >
                  <span class="n">{{ $index + 1 }}</span>
                </button>
              } @else {
                <span
                  class="idle"
                  [attr.aria-current]="step.id === current ? 'step' : null"
                  [attr.title]="hint(step.id)"
                >
                  <span class="n">{{ $index + 1 }}</span>
                </span>
              }
            </li>
          }
        </ol>
      }
    </div>
  `,
  styles: `
    .chrome {
      flex-shrink: 0;
      border-bottom: 1px solid var(--line);
      background: var(--bg);
    }
    .chrome-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      padding: 0.45rem 1.25rem 0.35rem;
    }
    .chrome-label {
      margin: 0;
      color: var(--muted);
      font-size: 0.72rem;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }
    .chrome.collapsed .chrome-label {
      text-transform: none;
      letter-spacing: 0;
      color: var(--text);
      font-size: 0.82rem;
      font-weight: 600;
    }
    .chrome-actions {
      display: flex;
      align-items: center;
      gap: 0.45rem;
      flex-shrink: 0;
    }
    .chrome-toggle,
    .chrome-logout {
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
    .chrome-toggle:hover,
    .chrome-toggle:focus-visible,
    .chrome-logout:hover,
    .chrome-logout:focus-visible {
      border-color: var(--accent);
      color: var(--accent);
      outline: none;
    }
    .chrome-logout {
      color: var(--muted);
    }
    .steps {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem 1rem;
      list-style: none;
      margin: 0;
      padding: 0.2rem 1.25rem 0.7rem;
      color: var(--muted);
      font-size: 0.78rem;
    }
    .steps.compact {
      gap: 0.35rem;
      padding-top: 0;
      padding-bottom: 0.45rem;
    }
    li button,
    li .idle {
      display: flex;
      align-items: center;
      gap: 0.4rem;
      font: inherit;
      color: inherit;
      background: none;
      border: 0;
      padding: 0.15rem 0.1rem;
      margin: 0;
    }
    li button {
      cursor: pointer;
      border-radius: 999px;
    }
    li button:hover {
      color: var(--text);
    }
    li button:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 3px;
    }
    .n {
      width: 1.25rem;
      height: 1.25rem;
      border-radius: 999px;
      border: 1px solid var(--line-strong);
      display: grid;
      place-items: center;
      font-size: 0.68rem;
      flex-shrink: 0;
    }
    li.on {
      color: var(--text);
      font-weight: 600;
    }
    li.on .n {
      background: var(--accent);
      color: var(--accent-ink);
      border-color: var(--accent);
    }
    li.done {
      color: var(--faint);
    }
    li.done .n {
      background: var(--bg-card);
      color: var(--accent);
      border-color: var(--accent);
    }
    li.ready:not(.on):not(.done) {
      color: var(--faint);
    }
    li.ready:not(.on):not(.done) .n {
      border-color: var(--accent);
      color: var(--accent);
    }
    li.locked {
      opacity: 0.45;
    }
    li.locked .idle {
      cursor: not-allowed;
    }
    @media (max-width: 720px) {
      .chrome-bar {
        flex-wrap: wrap;
        align-items: center;
        row-gap: 0.4rem;
        padding: 0.45rem 0.85rem 0.35rem;
      }
      .chrome-label {
        flex: 1 1 8rem;
        min-width: 0;
      }
      .chrome-actions {
        flex-wrap: wrap;
        justify-content: flex-end;
      }
      .chrome-toggle,
      .chrome-logout {
        min-height: 2.5rem;
        padding: 0.35rem 0.75rem;
      }
      .steps {
        padding-left: 0.85rem;
        padding-right: 0.85rem;
      }
    }
  `,
})
export class ParticipantProgressComponent {
  private router = inject(Router);
  private lab = inject(LabStore);
  private session = inject(ParticipantSessionStore);
  private ui = inject(UiStateService);

  @Input({ required: true }) current: ParticipantStep = "ficha";

  readonly listId = "participant-steps";
  readonly collapsed = this.ui.participantChromeCollapsed;

  readonly steps: { id: ParticipantStep; label: string }[] = [
    { id: "ficha", label: "Registro" },
    { id: "chat", label: "Chat" },
    { id: "resumen", label: "Resumen" },
    { id: "feedback", label: "Cierre" },
  ];

  private readonly unlocked = computed(() => {
    const person = this.lab.current();
    const hasProfile = !!person?.profile;
    const goldDone = (() => {
      const block = person?.assigned;
      if (!block?.goldQueryIds?.length) {
        return this.session.turns().length >= (this.lab.state().protocol.goldPerSession || 10);
      }
      return (
        block.currentQueryIndex >= block.goldQueryIds.length ||
        this.session.turns().length >= block.goldQueryIds.length
      );
    })();
    return {
      ficha: true,
      chat: hasProfile,
      resumen: goldDone,
      feedback: goldDone,
    } satisfies Record<ParticipantStep, boolean>;
  });

  currentLabel(): string {
    return this.steps.find((step) => step.id === this.current)?.label ?? this.current;
  }

  toggle(): void {
    this.ui.toggleParticipantChrome();
  }

  logout(): void {
    // Conserva remember (email/DNI) para matchmaking en "Ya estoy registrado".
    this.session.clearPersisted();
    this.lab.resetLocal();
    void this.router.navigateByUrl("/participante/ficha");
  }

  indexOf(id: ParticipantStep): number {
    return this.steps.findIndex((step) => step.id === id);
  }

  isDone(id: ParticipantStep): boolean {
    return this.indexOf(id) < this.indexOf(this.current);
  }

  isReady(id: ParticipantStep): boolean {
    return this.unlocked()[id];
  }

  isLocked(id: ParticipantStep): boolean {
    return !this.isDone(id) && id !== this.current && !this.unlocked()[id];
  }

  canGo(id: ParticipantStep): boolean {
    if (id === this.current) {
      return false;
    }
    if (this.isDone(id)) {
      return true;
    }
    return this.unlocked()[id];
  }

  hint(id: ParticipantStep): string {
    const label = this.steps.find((step) => step.id === id)?.label ?? id;
    if (id === this.current) {
      return `Estás en ${label}`;
    }
    if (this.canGo(id)) {
      return `Ir a ${label}`;
    }
    switch (id) {
      case "chat":
        return "Completá el registro para ir al chat";
      case "resumen":
        return "Completá las diez consultas asignadas para ver el resumen";
      case "feedback":
        return "Completá las diez consultas asignadas para ir al cierre";
      default:
        return label;
    }
  }

  go(id: ParticipantStep): void {
    if (!this.canGo(id)) {
      return;
    }
    void this.router.navigateByUrl(PATHS[id]);
  }
}
