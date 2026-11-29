import { Component, Input, OnChanges, computed, inject } from "@angular/core";
import { Router } from "@angular/router";
import { GuidedTourService } from "../../guided-tour/guided-tour.service";
import { TourViewId } from "../../guided-tour/guided-tour.steps";
import { UiTourBypassService } from "../../guided-tour/ui-tour-bypass.service";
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
  imports: [],
  template: `
    <div class="chrome" [class.collapsed]="collapsed()" data-tour="progress">
      <div class="chrome-bar">
        <p class="chrome-label">
          @if (collapsed()) {
            Paso {{ indexOf(current) + 1 }} · {{ currentLabel() }}
          } @else {
            Progreso de la sesión
          }
        </p>

        <div class="chrome-actions">
          <button
            type="button"
            class="chrome-guide"
            [class.suggest]="tour.suggest()"
            [attr.aria-label]="guideAria()"
            [title]="guideTitle()"
            (click)="startGuide()"
          >
            <span class="guide-mark" aria-hidden="true">?</span>
            <span class="guide-text">Guía</span>
            @if (tour.suggest()) {
              <span class="guide-hint">recomendada</span>
            }
          </button>
          <button
            type="button"
            class="chrome-bypass"
            [class.on]="bypass.enabled()"
            title="TEMPORAL: desbloquea Chat/Resumen/Cierre sin login (sacar después)"
            (click)="toggleBypass()"
          >
            {{ bypass.enabled() ? "Prueba ON" : "Acceso prueba" }}
          </button>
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
      padding: 0.4rem 1.25rem 0.35rem;
      min-height: 2.5rem;
    }
    .chrome-label {
      margin: 0;
      color: var(--muted);
      font-size: 0.72rem;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      min-width: 0;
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
      gap: 0.4rem;
      flex-shrink: 0;
    }
    .chrome-toggle,
    .chrome-logout,
    .chrome-bypass {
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
    .chrome-bypass {
      color: var(--series-b);
      border-color: color-mix(in srgb, var(--series-b) 45%, var(--line-strong));
    }
    .chrome-bypass.on {
      background: color-mix(in srgb, var(--series-b) 22%, var(--bg-card));
      font-weight: 700;
    }
    .chrome-guide {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      font: inherit;
      font-size: 0.8rem;
      font-weight: 650;
      color: var(--accent-text);
      background: var(--accent-wash);
      border: 1px solid var(--accent-line);
      border-radius: 999px;
      padding: 0.28rem 0.65rem 0.28rem 0.35rem;
      cursor: pointer;
      flex-shrink: 0;
      line-height: 1;
    }
    .guide-mark {
      display: grid;
      place-items: center;
      width: 1.35rem;
      height: 1.35rem;
      border-radius: 999px;
      background: var(--accent);
      color: var(--accent-ink);
      font-size: 0.78rem;
      font-weight: 800;
    }
    .guide-text {
      padding-right: 0.15rem;
    }
    .guide-hint {
      font-size: 0.68rem;
      font-weight: 600;
      letter-spacing: 0.02em;
      text-transform: lowercase;
      color: var(--accent-ink);
      background: var(--accent);
      border-radius: 999px;
      padding: 0.18rem 0.45rem;
    }
    .chrome-guide.suggest {
      border-color: var(--accent);
      background: color-mix(in srgb, var(--accent) 22%, var(--bg-card));
      animation: guide-nudge 2.2s ease-in-out 2;
    }
    .chrome-guide:hover,
    .chrome-guide:focus-visible {
      border-color: var(--accent);
      outline: none;
    }
    .chrome-guide:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    .chrome-toggle:hover,
    .chrome-toggle:focus-visible,
    .chrome-logout:hover,
    .chrome-logout:focus-visible,
    .chrome-bypass:hover,
    .chrome-bypass:focus-visible {
      border-color: var(--accent);
      color: var(--accent);
      outline: none;
    }
    .chrome-logout {
      color: var(--muted);
    }
    @keyframes guide-nudge {
      0%,
      100% {
        transform: translateY(0);
      }
      40% {
        transform: translateY(-2px);
      }
      70% {
        transform: translateY(0);
      }
    }
    .steps {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem 1rem;
      list-style: none;
      margin: 0;
      padding: 0.15rem 1.25rem 0.55rem;
      color: var(--muted);
      font-size: 0.78rem;
    }
    .steps.compact {
      gap: 0.35rem;
      padding-top: 0;
      padding-bottom: 0.4rem;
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
        row-gap: 0.35rem;
        padding: 0.4rem 0.85rem 0.3rem;
      }
      .chrome-label {
        flex: 1 1 7rem;
        min-width: 0;
      }
      .chrome-actions {
        flex-wrap: wrap;
        justify-content: flex-end;
      }
      .chrome-toggle,
      .chrome-logout,
      .chrome-bypass {
        min-height: 2.35rem;
        padding: 0.35rem 0.7rem;
      }
      .chrome-guide {
        min-height: 2.35rem;
      }
      .steps {
        padding-left: 0.85rem;
        padding-right: 0.85rem;
      }
    }
  `,
})
export class ParticipantProgressComponent implements OnChanges {
  private router = inject(Router);
  private lab = inject(LabStore);
  private session = inject(ParticipantSessionStore);
  private ui = inject(UiStateService);
  protected readonly tour = inject(GuidedTourService);
  protected readonly bypass = inject(UiTourBypassService);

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
    // TEMPORAL: bypass para probar guías sin backend.
    if (this.bypass.enabled()) {
      return {
        ficha: true,
        chat: true,
        resumen: true,
        feedback: true,
      } satisfies Record<ParticipantStep, boolean>;
    }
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

  ngOnChanges(): void {
    this.tour.considerSuggest(this.current as TourViewId);
  }

  currentLabel(): string {
    return this.steps.find((step) => step.id === this.current)?.label ?? this.current;
  }

  guideTitle(): string {
    if (this.tour.suggest()) {
      return "Guía recomendada para el primer uso. Siempre disponible acá arriba.";
    }
    return "Abrir la guía de esta pantalla. Si necesitás ayuda, siempre podés consultarla.";
  }

  guideAria(): string {
    return this.tour.suggest()
      ? "Guía recomendada para usuarios nuevos"
      : "Abrir guía de ayuda";
  }

  toggle(): void {
    this.ui.toggleParticipantChrome();
  }

  startGuide(): void {
    // Chat + modal abierto → prioriza guía del comparador; si no, tour adaptativo de la vista.
    if (
      this.current === "chat" &&
      document.querySelector('[data-tour="options"]')
    ) {
      this.tour.start("modal");
      return;
    }
    this.tour.start(this.current as TourViewId);
  }

  toggleBypass(): void {
    this.bypass.toggle();
    if (this.bypass.enabled()) {
      this.tour.markNewUser();
    }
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
